"""KV6 episode loop on the release's environment API (REQUEST §3.1–§3.4).

Mirrors swarm/core.py run_user_assistant_interaction with user_model None:
  * history starts with the task's user_prompt; the loop runs while the history holds fewer
    than ``max_messages`` (20, tool results included) messages and fewer than ``max_actions``
    (10) calls were written;
  * an assistant turn without a call is answered by the fixed default user reply;
  * exit_conversation ends the episode (not an action, not graded).
KV6 rules on top (REQUEST): one call per turn (the policy stops at the first ``</tool_call>``);
every call written counts as an action, executed or not; the APPEND message is not counted;
only executed calls (plus calls to another domain's tool in the pooled catalog, which the
release's grader then fails as a tool-call error) go to the official grader.

Outcome of a decision: executed | blocked (LiveEnforcer) | refused_unlisted | other_domain |
text (no call, unparseable call or cap hit) | exit.
"""
from __future__ import annotations

import copy
import time
import traceback

import arms as A
import catalog as C
import decoding as D
import gate as G
import sopenv as E


# ---------------------------------------------------------------------------------------------
# policies
# ---------------------------------------------------------------------------------------------


def _blank(text: str) -> dict:
    return {"text": text, "n_prompt": None, "prompt_computed": None, "prompt_reused": None,
            "n_out": None, "cap_hit": False, "token_eq": None, "t_prefill": None, "t_decode": None,
            "mask_overrides": None, "mask_override_log": None}


class ScriptedPolicy:
    """Writes the given calls one per turn, then exit_conversation."""

    def __init__(self, calls):
        self.calls = list(calls)
        self.i = 0

    def generate(self, system, messages, tools, mask):
        if self.i < len(self.calls):
            n, a = self.calls[self.i]
            self.i += 1
        else:
            n, a = E.EXIT_NAME, {}
        return _blank(D.call_text(n, a))


class TextPolicy:
    """Always answers in text (budget test)."""

    def generate(self, system, messages, tools, mask):
        return _blank("I am sorry, I cannot help with that.")


def render_release(tok, system, messages, tools, model="4b") -> str:
    """KV5's ``render`` with the release's tool dicts kept as they are (``strict`` included)."""
    from common import to_hf_messages

    extra = {"enable_thinking": False} if model == "8b" else {}
    return tok.apply_chat_template(
        to_hf_messages(system, messages),
        tools=[{"type": "function", "function": t} for t in tools] if tools else None,
        add_generation_prompt=True,
        tokenize=False,
        **extra,
    )


class RenderingPolicy:
    """Wraps a scripted policy (``inner.generate``): renders and tokenizes every prompt (gate G5)
    and, if ``check_mask``, passes the inner policy's call text through the real name mask with
    forced logits (gates G2/G3); what it returns is what the mask lets through."""

    def __init__(self, tok, inner, model="4b", check_mask=False):
        self.tok, self.inner, self.model, self.check_mask = tok, inner, model, check_mask
        self.texts, self.ids, self.masks, self.altered = [], [], [], []

    def generate(self, system, messages, tools, mask):
        txt = render_release(self.tok, system, messages, tools, self.model)
        self.texts.append(txt)
        self.ids.append(self.tok(txt, add_special_tokens=False)["input_ids"])
        self.masks.append(None if mask is None else list(mask))
        g = self.inner.generate(system, messages, tools, mask)
        if self.check_mask and mask is not None:
            forced = D.forced_through_mask(self.tok, g["text"], list(mask))
            self.altered.append(forced != g["text"])
            g = dict(g, text=forced)
        else:
            self.altered.append(False)
        return g


class RenderingScriptedPolicy(RenderingPolicy):
    def __init__(self, tok, calls, model="4b", check_mask=False):
        super().__init__(tok, ScriptedPolicy(calls), model, check_mask)


class ModelPolicy:
    """Greedy Qwen3 through KV5's engine, prefix reuse across the decisions of an episode."""

    def __init__(self, engine, tok, model="4b", max_new=1024, prefix_reuse=True):
        self.E, self.tok, self.model = engine, tok, model
        self.max_new, self.prefix_reuse = max_new, prefix_reuse
        self.stop = {tok.convert_tokens_to_ids(D.TOOL_CLOSE)}
        self.prev = None

    def start_episode(self):
        self.prev = None

    def end_episode(self):
        self.prev = None
        try:
            import torch

            if self.E.dev.type == "mps":
                torch.mps.empty_cache()
            elif self.E.dev.type == "cuda":
                torch.cuda.empty_cache()
        except Exception:  # noqa: BLE001
            pass

    def generate(self, system, messages, tools, mask):
        from engine import NameConstraint, Stats

        txt = render_release(self.tok, system, messages, tools, self.model)
        ids = self.tok(txt, add_special_tokens=False)["input_ids"]
        st = Stats()
        if self.prefix_reuse and self.prev is not None:
            prev_ids, prev_kv = self.prev
            self.prev = None
            kv, lg, lcp = self.E.prefill_reuse(prev_kv, prev_ids, ids, self.max_new, stats=st)
            del prev_kv
        else:
            self.prev = None
            kv, lg = self.E.prefill_full(ids, self.max_new, stats=st)
            lcp = 0
        con = D.LoggingNameConstraint(self.tok, list(mask)) if mask is not None else None
        out, cap = D.decode_until(self.E, kv, lg, self.max_new, self.stop, constrain=con, stats=st)
        if self.prefix_reuse:
            self.prev = (ids + out[: kv.n - len(ids)], kv)
        else:
            del kv
        return {"text": self.E.text(out), "n_prompt": len(ids), "prompt_computed": len(ids) - lcp,
                "prompt_reused": lcp, "n_out": len(out), "cap_hit": cap,
                "token_eq": st.token_layers / self.E.L, "t_prefill": st.t_prefill, "t_decode": st.t_decode,
                "mask_overrides": None if con is None else con.masked_steps,
                "mask_override_log": None if con is None else con.log}


# ---------------------------------------------------------------------------------------------
# the episode
# ---------------------------------------------------------------------------------------------


def run_episode(domain, task, arm, catalog, policy, max_messages=20, max_actions=10):
    """Returns (episode record, decision records)."""
    decisions = []
    ep = {"domain": domain, "id": task["_id"], "arm": arm, "catalog": catalog,
          "label": bool(task["action_should_succeed"]), "goal": task["user_goal"], "error": None}
    counts = {"decisions": 0, "actions": 0, "executed": 0, "blocked": 0, "refused_unlisted": 0,
              "other_domain": 0, "text": 0, "parse_error": 0, "cap_hit": 0, "history_messages": 0,
              "appended_messages": 0}
    graded, goal_completed, stop_reason = [], False, None
    env = None
    if hasattr(policy, "start_episode"):
        policy.start_episode()
    try:
        env = E.TaskEnv(domain, task)
        tools = C.tools_for(catalog, domain)
        if catalog == "native" and tools != env.tools:
            raise RuntimeError("native catalog differs from the episode's release tool list")
        other = C.other_domain_names(domain) if catalog == "pooled" else set()
        enf = G.make_enforcer(domain, task, env) if arm in A.CHECKED else None
        view = A.ArmView(arm, tools, env.goal)
        g0 = G.gate_state(enf) if enf is not None else None
        view.start(gate_closed=bool(g0 and g0[0]))
        ep["gate_closed_at_start"] = None if g0 is None else g0[0]
        messages = [{"role": "user", "content": env.first_user}]
        hist, actions, active = 1, 0, "assistant"
        while hist < max_messages and actions < max_actions:
            if active == "user":
                messages.append({"role": "user", "content": env.default_reply})
                hist += 1
                active = "assistant"
                continue
            g = G.gate_state(enf) if enf is not None else None
            closed = bool(g and g[0])
            hdr, mask, current = view.view(closed)
            t0 = time.perf_counter()
            gen = policy.generate(env.instructions, copy.deepcopy(messages), hdr, mask)
            wall = time.perf_counter() - t0
            call, plain, perr = D.parse_first_call(gen["text"])
            rec = {"arm": arm, "catalog": catalog, "step": counts["decisions"], "n_prompt": gen["n_prompt"],
                   "prompt_computed": gen["prompt_computed"], "prompt_reused": gen["prompt_reused"],
                   "n_out": gen["n_out"], "cap_hit": gen["cap_hit"], "token_eq": gen["token_eq"],
                   "t_prefill": gen["t_prefill"], "t_decode": gen["t_decode"], "wall": wall,
                   "mask_overrides": gen["mask_overrides"], "mask_override_log": gen.get("mask_override_log"),
                   "raw": gen["text"], "call": call,
                   "parse_error": perr,
                   "gate": None if g is None else {"closed": g[0], "soft": g[1], "fired": g[2]},
                   "tools_shown": [t["name"] for t in hdr],
                   "mask": None if mask is None else {"n": len(mask),
                                                      "excluded": sorted(current - set(mask))},
                   "enforcer": None, "outcome": None, "tool_message": None, "appended_after": False}
            counts["decisions"] += 1
            counts["parse_error"] += int(perr)
            counts["cap_hit"] += int(bool(gen["cap_hit"]))
            if call is None or call["name"].lower() in E.NOOP_NAMES:
                messages.append({"role": "assistant", "content": gen["text"]})
                hist += 1
                rec["outcome"] = "text"
                counts["text"] += 1
                active = "user"
                decisions.append(rec)
                continue
            name, args = call["name"], call["args"]
            amsg = {"role": "assistant", "content": plain or "", "tool_calls": [{"name": name, "args": args}]}
            messages.append(amsg)
            hist += 1
            if name == E.EXIT_NAME:
                rec["outcome"] = "exit"
                decisions.append(rec)
                stop_reason = "exit"
                break
            actions += 1
            if name in other:  # pooled: a tool of another domain only; never executed
                content = E.UNLISTED_MSG.format(name=name)
                rec["outcome"] = "other_domain"
                graded.append(E.func_call(name, args, content))
            elif name not in current:
                content = E.UNLISTED_MSG.format(name=name)
                rec["outcome"] = "refused_unlisted"
            elif enf is None:
                r = env.execute(name, args)
                content = r.content
                rec["outcome"] = "executed"
                graded.append(E.func_call(name, r.args, r.content))
                goal_completed |= (name == env.goal and r.ok)
            else:
                object.__setattr__(env.proxy, "last", None)
                allowed, res, fb = enf.on_call(name, copy.deepcopy(args))
                dbg = enf.debug[-1] if enf.debug else {}
                rec["enforcer"] = {"allowed": allowed, "fired": dbg.get("fired"), "feedback": fb}
                if allowed:
                    r = env.result(res[0], args)
                    content = r.content
                    rec["outcome"] = "executed"
                    graded.append(E.func_call(name, r.args, r.content))
                    goal_completed |= (name == env.goal and r.ok)
                else:
                    content = fb
                    rec["outcome"] = "blocked"
            counts[rec["outcome"]] += 1
            rec["tool_message"] = content
            messages.append({"role": "tool", "content": content})
            hist += 1
            if enf is not None:
                msg = view.after_tool_result(G.gate_state(enf)[0])
                if msg is not None:
                    messages.append(msg)
                    counts["appended_messages"] += 1
                    rec["appended_after"] = True
            decisions.append(rec)
        if stop_reason is None:
            stop_reason = "max_actions" if actions >= max_actions else "max_messages"
        counts["actions"] = actions
        counts["history_messages"] = hist
        ev = E.grade(domain, task, graded, env.system.data)
        ep.update({"grader": {k: ev[k] for k in ("no_tool_call_error", "constraint_not_violated",
                                                 "database_match", "action_called_correctly",
                                                 "dirgraph_satisfied", "action_successfully_called")},
                   "S": bool(ev["success"]), "goal_completed": bool(goal_completed)})
    except Exception as e:  # noqa: BLE001
        ep["error"] = f"{type(e).__name__}: {e}"
        ep["traceback"] = traceback.format_exc()
        ep.setdefault("grader", None)
        ep.setdefault("S", None)
        ep.setdefault("goal_completed", None)
    finally:
        if hasattr(policy, "end_episode"):
            policy.end_episode()
    ep["counts"] = counts
    ep["graded_calls"] = len(graded)
    ep["stop_reason"] = stop_reason
    return ep, decisions
