"""KV7 episode loop: the eight arms of REQUEST §3.3 on KV6's loop (scripts/loop.py, copied from
KV6 unmodified; this file extends its ``run_episode`` and reuses its policies).

NONE and BASE follow KV6's NONE and BLOCK line for line (tests/test_kv7loop.py compares them with
loop.run_episode on scripted traces; gate G1 compares them with KV6's Mac pilot files).

Procedure arms (P_*): on a finished call, in this order: (1) a name outside the current list is
refused as in KV6 ("unlisted"); (2) the procedure monitor checks the call with its own arguments
(identification-normalised, as the grader sees them); a failing call is refused with the bare
text, or in P_GUIDE with the guidance text ("bare" / "guidance", outcome ``refused_procedure``);
(3) ContrAgent's LiveEnforcer exactly as in BASE ("enforcer", outcome ``blocked``); (4) execute.
Refused calls are not executed and not graded, and count as actions (KV6's rule).

Lists and masks are computed before each decision from the monitor's pre-write view (owed calls'
arguments bound from user_known): P_HIDE lists only admissible tools (release order) and
rebuilds the list when that set changes; P_MASK lists every tool and masks inadmissible names;
P_APPEND lists the tools admissible at step 0 and, after a tool result that makes further tools
admissible, adds one system message with their schemas (release order) at the end of the
context; its mask allows the listed tools that are admissible. HINT is BASE plus one system
message after the first user message listing the calls owed before the goal (none if nothing is
owed). Hint and append messages do not count toward the 20 history messages (as KV6's APPEND
message). exit_conversation is always admissible (it has no prerequisites).
"""
from __future__ import annotations

import copy
import re
import time
import traceback

import catalog as C
import decoding as D
import duties as DU
import gate as G
import sopenv as E
import texts as T
from live import env_loader

ARMS = ["NONE", "BASE", "HINT", "P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND"]
PROC = {"P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND"}
MASKED = {"P_MASK", "P_APPEND"}
NEW_COUNTS = ("refused_procedure", "hint_messages", "list_rebuilds", "appended_tools")


def errored(content: str) -> bool:
    """Agent-side stand-in for the grader's status 2 (results/recon: equal on every call checked):
    the env refused the call ("unknown action") or it raised a TypeError about its arguments."""
    s = content or ""
    return s.startswith("unknown action") or bool(re.match(r"^TypeError: .*argument", s))


def hint_message(mon: DU.DutyMonitor):
    tree = mon.pre_open(mon.goal)
    if tree is None:
        return None
    return {"role": "system", "content": T.hint(mon.goal, DU.render_duties(tree))}


def _mask_sub(gen, mask, all_names, call, owed):
    log = gen.get("mask_override_log")
    if mask is None or not log:
        return None
    blocked = [n for n in all_names if n not in set(mask)]
    intended = sorted({n for e in log for n in blocked if D.continues_name(e, n)})
    written = call["name"] if call else None
    return {"n_overrides": len(log), "intended": intended, "written": written,
            "written_is_owed": bool(written and written in owed)}


def run_episode(domain, task, arm, policy, max_messages=20, max_actions=10):
    """Returns (episode record, decision records). Native catalog only (REQUEST §3.1)."""
    if arm not in ARMS:
        raise ValueError(arm)
    decisions = []
    ep = {"domain": domain, "id": task["_id"], "arm": arm, "catalog": "native",
          "label": bool(task["action_should_succeed"]), "goal": task["user_goal"], "error": None}
    counts = {"decisions": 0, "actions": 0, "executed": 0, "blocked": 0, "refused_unlisted": 0,
              "other_domain": 0, "text": 0, "parse_error": 0, "cap_hit": 0, "history_messages": 0,
              "appended_messages": 0}
    counts.update({k: 0 for k in NEW_COUNTS})
    graded, goal_completed, stop_reason = [], False, None
    env = None
    if hasattr(policy, "start_episode"):
        policy.start_episode()
    try:
        env = E.TaskEnv(domain, task)
        tools = C.tools_for("native", domain)
        if tools != env.tools:
            raise RuntimeError("native catalog differs from the episode's release tool list")
        names = [t["name"] for t in tools]
        schema = {t["name"]: t for t in tools}
        enf = G.make_enforcer(domain, task, env) if arm != "NONE" else None
        mon = DU.DutyMonitor(domain, task)
        g0 = G.gate_state(enf) if enf is not None else None
        ep["gate_closed_at_start"] = None if g0 is None else g0[0]
        messages = [{"role": "user", "content": env.first_user}]
        if arm == "HINT":
            h = hint_message(mon)
            if h is not None:
                messages.append(h)
                counts["hint_messages"] += 1
        adm0 = mon.pre_admissible_names(names)
        ep["admissible_at_start"] = len(adm0)
        listed = list(adm0) if arm == "P_APPEND" else list(names)  # P_APPEND: header + appended
        header0 = [schema[n] for n in adm0]
        prev_adm = None
        hist, actions, active = 1, 0, "assistant"
        while hist < max_messages and actions < max_actions:
            if active == "user":
                messages.append({"role": "user", "content": env.default_reply})
                hist += 1
                active = "assistant"
                continue
            g = G.gate_state(enf) if enf is not None else None
            adm = mon.pre_admissible_names(names)
            rebuilt = False
            if arm == "P_HIDE":
                hdr = [schema[n] for n in adm]
                rebuilt = prev_adm is not None and adm != prev_adm
                mask = None
                current = set(adm)
            elif arm == "P_MASK":
                hdr, mask, current = tools, list(adm), set(names)
            elif arm == "P_APPEND":
                hdr = header0
                mask = [n for n in listed if n in set(adm)]
                current = set(listed)
            else:
                hdr, mask, current = tools, None, set(names)
            counts["list_rebuilds"] += int(rebuilt)
            prev_adm = adm
            owed = {n for n, _ in DU.leaves(mon.pre_open(mon.goal))}
            t0 = time.perf_counter()
            gen = policy.generate(env.instructions, copy.deepcopy(messages), hdr, mask)
            wall = time.perf_counter() - t0
            call, plain, perr = D.parse_first_call(gen["text"])
            rec = {"arm": arm, "catalog": "native", "step": counts["decisions"], "n_prompt": gen["n_prompt"],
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
                   "enforcer": None, "outcome": None, "tool_message": None, "appended_after": False,
                   # KV7 fields
                   "admissible_n": len(adm), "admissible": adm, "list_rebuilt": rebuilt, "msg_type": None,
                   "open_duties": DU._jsonable(mon.pre_open(mon.goal)), "procedure": None,
                   "appended": [], "append_message": None,
                   "mask_sub": _mask_sub(gen, mask, names, call, owed)}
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
            executed = None
            if name not in current:
                content = E.UNLISTED_MSG.format(name=name)
                rec["outcome"] = "refused_unlisted"
                rec["msg_type"] = "unlisted"
            elif enf is None:
                r = env.execute(name, args)
                content = r.content
                rec["outcome"] = "executed"
                graded.append(E.func_call(name, r.args, r.content))
                goal_completed |= (name == env.goal and r.ok)
                executed = r
            else:
                ok = True
                if arm in PROC:
                    args_n = env_loader._normalize_identification(copy.deepcopy(args))
                    ok = mon.admissible(name, args=args_n)
                    op = None if ok else mon.open_prereqs(name, args=args_n, listed_only=True)
                    rec["procedure"] = {"admissible": ok, "open": DU._jsonable(op)}
                if not ok:
                    if arm == "P_GUIDE":
                        content = T.guidance(name, DU.render_duties(op))
                        rec["msg_type"] = "guidance"
                    else:
                        content = T.bare(name)
                        rec["msg_type"] = "bare"
                    rec["outcome"] = "refused_procedure"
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
                        executed = r
                    else:
                        content = fb
                        rec["outcome"] = "blocked"
                        rec["msg_type"] = "enforcer"
            counts[rec["outcome"]] += 1
            rec["tool_message"] = content
            messages.append({"role": "tool", "content": content})
            hist += 1
            if executed is not None:
                mon.observe(name, executed.args, errored=errored(executed.content))
            if arm == "P_APPEND":
                adm_new = set(mon.pre_admissible_names(names))
                new = [n for n in names if n in adm_new and n not in set(listed)]
                if new:
                    txt = T.append_text([schema[n] for n in new])
                    messages.append({"role": "system", "content": txt})
                    listed += new
                    counts["appended_messages"] += 1
                    counts["appended_tools"] += len(new)
                    rec["appended"], rec["append_message"], rec["appended_after"] = new, txt, True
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
