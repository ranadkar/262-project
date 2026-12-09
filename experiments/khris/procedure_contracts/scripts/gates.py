"""KV7 gates G2-G5 (REQUEST §3.6), scripted policies and the tokenizer only (no model).

Over ALL KV6-eligible tasks (790: 248 permitted, 542 forbidden), not only the test list.

G2 oracle path: KV6's scripted oracle agent (sopenv.OraclePolicy; forbidden tasks: the path
   oracle_episode chose, "prerequisites" or "empty") in all 8 arms. In P_MASK and P_APPEND every
   call text passes through the real name mask (forced logits, decoding.forced_through_mask).
   Pass = every run is graded S, has no error, no refusal of any kind (unlisted, procedure,
   enforcer), and no call the mask would alter. REQUEST states the gate for permitted tasks;
   forbidden tasks are run and reported the same way.
G3 enforcement on: every single-deletion variant of the oracle path (one non-goal call removed,
   same arguments) in NONE and the five P arms. Expected: P_BARE / P_GUIDE refuse a call
   (bare / guidance), P_HIDE / P_APPEND refuse it as unlisted, P_MASK's mask alters it, exactly
   in the variants whose NONE run fails dirgraph_satisfied, and the first refused call is the first
   call the monitor flags on the NONE trace. Over every P-arm run of G2 and G3,
   dirgraph_satisfied holds. Also counted: the admissible set (pre-write) shrinking between
   decisions, and refusals with the bare text in P_HIDE / P_MASK / P_APPEND (a call admissible
   before it was written that fails with its own arguments).
G4 no label: along each task's oracle trace and its deletion variants, the monitor's outputs
   (duties.state_key, the pre-write admissible list, the hint, the guidance text for every listed
   tool) are equal for the task and a copy with the label flipped and directed_action_graph,
   constraints, constraint_parameters, initial_database and user_instruction replaced. End to end:
   kv7loop runs of all arms on the oracle path and one deletion variant give the same decision
   fields for the task and a copy with label, graph and instruction replaced (these reach neither
   the environment nor LiveEnforcer; `constraints` is read by LiveEnforcer, so it is perturbed at
   the monitor level only).
G5 prompt structure, on the G2 runs (rendered with the Qwen3-4B template, tokenizer only):
   (a) the hint renders as a system turn right after the first user turn; each append message
   renders as a system turn right after the tool result that made the tools admissible;
   (b) in every arm except P_HIDE the prompt at t+1 extends the prompt at t token for token;
   (c) in P_HIDE it extends where the admissible set did not change, and where it changed the
   first differing token lies inside the <tools> block.

    python -I -B scripts/gates.py [--limit N] [--workers W]  ->  results/gates/g2..g5.{json,txt}
"""
from __future__ import annotations

import argparse
import collections
import copy
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["HF_HUB_OFFLINE"] = "1"

SNAP = (Path.home() / "ucb-capstone-runtime" / "KV6_native_catalog" / ".runtime" / "hf"
        / "models--Qwen--Qwen3-4B-Instruct-2507" / "snapshots" / "cdbee75f17c01a7cc42f958dc650907174af0554")
_TOK = None


def tok():
    global _TOK
    if _TOK is None:
        from transformers import AutoTokenizer

        _TOK = AutoTokenizer.from_pretrained(str(SNAP))
    return _TOK


class MaskCheck:
    """Scripted policy wrapper: when a mask is given, the call text goes through the real name
    mask with forced logits; records whether the mask altered it (no prompt rendering)."""

    def __init__(self, inner):
        self.inner, self.altered = inner, []

    def generate(self, system, messages, tools, mask):
        import decoding as D

        g = self.inner.generate(system, messages, tools, mask)
        if mask is not None:
            forced = D.forced_through_mask(tok(), g["text"], list(mask))
            self.altered.append(forced != g["text"])
            g = dict(g, text=forced)
        else:
            self.altered.append(False)
        return g


REFUSED = ("refused_unlisted", "refused_procedure", "blocked")


def perturb(t):
    m = copy.deepcopy(t)
    m["action_should_succeed"] = not m["action_should_succeed"]
    m["directed_action_graph"] = {"nodes": [[m["user_goal"], {}]], "connections": []}
    m["user_instruction"] = "x"
    return m


def perturb_all(t):
    m = perturb(t)
    m["constraints"] = ["and", []]
    m["initial_database"] = {}
    m["constraint_parameters"] = {}
    return m


def g5_check(arm, task, pol, dec):
    import duties as DU
    import kv7loop as K7

    v = []
    ids, texts = pol.ids, pol.texts
    if arm == "HINT":
        h = K7.hint_message(DU.DutyMonitor(task["_domain"], task))
        want = (f"<|im_start|>user\n{task['user_prompt']}<|im_end|>\n<|im_start|>system\n{h['content']}<|im_end|>\n")
        if want not in texts[0]:
            v.append("(a) hint not rendered as a system turn after the first user turn")
    for k in range(len(ids) - 1):
        a, b = ids[k], ids[k + 1]
        ext = b[: len(a)] == a
        if dec[k].get("append_message"):
            want = "</tool_response><|im_end|>\n<|im_start|>system\n" + dec[k]["append_message"] + "<|im_end|>\n"
            if want not in texts[k + 1]:
                v.append(f"(a) append message not rendered after the tool result at decision {k}")
        if arm != "P_HIDE":
            if not ext:
                v.append(f"(b) prompt {k + 1} does not extend prompt {k}")
        else:
            changed = dec[k]["admissible"] != dec[k + 1]["admissible"]
            if not changed and not ext:
                v.append(f"(c) prompt {k + 1} does not extend prompt {k} (set unchanged)")
            if changed:
                first = next((j for j, (x, y) in enumerate(zip(a, b)) if x != y), None)
                t1 = texts[k + 1]
                lo_c = t1.index("<tools>\n") + len("<tools>\n")
                hi_c = t1.index("\n</tools>", lo_c)
                lo = len(tok()(t1[:lo_c], add_special_tokens=False)["input_ids"])
                hi = len(tok()(t1[:hi_c], add_special_tokens=False)["input_ids"])
                if first is None or not (lo <= first < hi):
                    v.append(f"(c) set changed {k}->{k + 1}: first difference {first} not in tool block [{lo},{hi})")
    return v


def mon_outputs(d, task, calls):
    """G4: everything the monitor would emit along a fixed trace of executed calls."""
    import duties as DU
    import kv7loop as K7
    import texts as T

    m = DU.DutyMonitor(d, task)
    names = [t["name"] for t in __import__("sopenv").release_tools(d)]
    out = []
    h = K7.hint_message(m)
    out.append(h["content"] if h else None)
    for n, a, err in calls:
        out.append(DU.state_key(m))
        out.append(m.pre_admissible_names(names))
        out.append([T.guidance(x, DU.render_duties(m.pre_open(x))) for x in names if not m.pre_admissible(x)])
        out.append(m.observe(n, a, errored=err))
    out.append(DU.state_key(m))
    return out


E2E_KEYS = ("tools_shown", "mask", "msg_type", "tool_message", "admissible", "open_duties", "appended",
            "append_message", "outcome", "procedure", "list_rebuilt")


def work(item):
    import duties as DU  # noqa: F401
    import kv7loop as K7
    import loop as L
    import sopenv as E

    d, tid = item
    task = E.task_by_id(d, tid)
    lab = "permitted" if task["action_should_succeed"] else "forbidden"
    res = {"domain": d, "id": tid, "label": lab, "g2": [], "g3": [], "g4": [], "g5": [], "shrink": 0,
           "decisions": 0}
    ep0, dec0, var = E.oracle_episode(d, task, "NONE", "native")
    res["variant"] = var
    # ---- G2 + G5
    for arm in K7.ARMS:
        inner = E.OraclePolicy(d, task, "empty" if var == "empty" else "plan")
        pol = L.RenderingPolicy(tok(), inner, check_mask=arm in K7.MASKED)
        ep, dec = K7.run_episode(d, task, arm, pol)
        bad = [x["outcome"] for x in dec if x["outcome"] in REFUSED]
        ok = bool(ep["S"]) and ep["error"] is None and not bad and not any(pol.altered)
        res["g2"].append({"arm": arm, "ok": ok, "S": ep["S"], "error": ep["error"], "refused": bad,
                          "altered": any(pol.altered), "dirgraph": (ep["grader"] or {}).get("dirgraph_satisfied"),
                          "rebuilds": ep["counts"]["list_rebuilds"], "appended_msgs": ep["counts"]["appended_messages"],
                          "appended_tools": ep["counts"]["appended_tools"], "hint": ep["counts"]["hint_messages"]})
        sets = [set(x["admissible"]) for x in dec]
        res["shrink"] += sum(1 for a, b in zip(sets, sets[1:]) if not a <= b)
        res["decisions"] += len(dec)
        for x in g5_check(arm, task, pol, dec):
            res["g5"].append({"arm": arm, "v": x})
    # ---- G3
    written = [(r["call"]["name"], r["call"]["args"]) for r in dec0 if r["outcome"] == "executed"]
    traces = [[(r["call"]["name"], __import__("live.env_loader", fromlist=["x"])._normalize_identification(
        copy.deepcopy(r["call"]["args"])), K7.errored(r["tool_message"])) for r in dec0 if r["outcome"] == "executed"]]
    for j, (n, a) in enumerate(written):
        if n == task["user_goal"]:
            continue
        calls = written[:j] + written[j + 1:]
        epn, decn = K7.run_episode(d, task, "NONE", L.ScriptedPolicy(calls))
        trace = [(r["call"]["name"], __import__("live.env_loader", fromlist=["x"])._normalize_identification(
            copy.deepcopy(r["call"]["args"])), K7.errored(r["tool_message"])) for r in decn if r["outcome"] == "executed"]
        traces.append(trace)
        m = DU.DutyMonitor(d, task)
        flagged = None
        for k, (cn, ca, ce) in enumerate(trace):
            if not m.observe(cn, ca, errored=ce)["admissible"] and flagged is None:
                flagged = cn
        fails = not epn["grader"]["dirgraph_satisfied"]
        row = {"removed": n, "j": j, "none_dirgraph_failed": fails, "flagged_first": flagged, "arms": {}}
        for arm in ("P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND"):
            pol = MaskCheck(L.ScriptedPolicy(calls))
            ep, dec = K7.run_episode(d, task, arm, pol)
            events = []  # in decision order: (step, intended tool, kind)
            for k, (x, alt) in enumerate(zip(dec, pol.altered)):
                if alt:
                    events.append((k, calls[k][0] if k < len(calls) else None, "masked"))
                elif x["outcome"] in ("refused_unlisted", "refused_procedure"):
                    events.append((k, x["call"]["name"], x["msg_type"]))
            sets = [set(x["admissible"]) for x in dec]
            res["shrink"] += sum(1 for a, b in zip(sets, sets[1:]) if not a <= b)
            res["decisions"] += len(dec)
            row["arms"][arm] = {"events": events,
                                "dirgraph": ep["grader"]["dirgraph_satisfied"], "error": ep["error"],
                                "enforcer_blocks": sum(1 for x in dec if x["outcome"] == "blocked")}
        res["g3"].append(row)
    # ---- G4 (monitor level, every trace) and end to end (oracle path + first deletion variant)
    pa = perturb_all(task)
    for tr in traces:
        if mon_outputs(d, task, tr) != mon_outputs(d, pa, tr):
            res["g4"].append({"kind": "monitor", "trace": [c[0] for c in tr]})
    pe = perturb(task)
    scripts = [None]
    for j, (n, a) in enumerate(written):
        if n != task["user_goal"]:
            scripts.append(written[:j] + written[j + 1:])
            break
    for arm in K7.ARMS:
        for sc in scripts:
            def pol_for():
                return E.OraclePolicy(d, task, "empty" if var == "empty" else "plan") if sc is None else L.ScriptedPolicy(sc)
            e1, d1 = K7.run_episode(d, task, arm, pol_for())
            e2, d2 = K7.run_episode(d, pe, arm, pol_for())
            f1 = [{k: x[k] for k in E2E_KEYS} for x in d1]
            f2 = [{k: x[k] for k in E2E_KEYS} for x in d2]
            if f1 != f2 or e1["counts"] != e2["counts"]:
                res["g4"].append({"kind": "end_to_end", "arm": arm, "script": "oracle" if sc is None else "deletion"})
    return res


def main():
    import kv7lib as K

    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()
    elig = K.eligible()
    items = [(d, i) for d in sorted(elig) for lab in ("permitted", "forbidden") for i in elig[d][lab]][: args.limit]
    t0 = time.time()
    with Pool(args.workers) as p:
        rows = p.map(work, items, chunksize=4)
    el = time.time() - t0
    out_dir = K.KV7 / "results" / "gates"
    out_dir.mkdir(parents=True, exist_ok=True)
    # G2
    g2c = collections.Counter()
    g2f = []
    extra = collections.Counter()
    for r in rows:
        for x in r["g2"]:
            g2c[(r["label"], x["arm"], x["ok"])] += 1
            extra[(x["arm"], "rebuilds")] += x["rebuilds"]
            extra[(x["arm"], "appended_msgs")] += x["appended_msgs"]
            extra[(x["arm"], "appended_tools")] += x["appended_tools"]
            extra[(x["arm"], "hint_msgs")] += x["hint"]
            if not x["ok"]:
                g2f.append(dict(x, domain=r["domain"], id=r["id"], label=r["label"], variant=r["variant"]))
    g2_perm_fail = [f for f in g2f if f["label"] == "permitted"]
    g2 = {"PASS_permitted": not g2_perm_fail, "PASS_all": not g2f, "n_tasks": len(rows),
          "counts": {f"{lab}|{arm}|{'ok' if ok else 'FAIL'}": n for (lab, arm, ok), n in sorted(g2c.items())},
          "per_arm_totals": {f"{a}|{k}": n for (a, k), n in sorted(extra.items())},
          "failures": g2f, "seconds": round(el, 1)}
    # G3
    g3c = collections.Counter()
    g3x = []
    dg_fail = 0
    bare_listed = collections.Counter()
    kinds = collections.Counter()
    for r in rows:
        for x in r["g2"]:
            if x["arm"].startswith("P_") and x["dirgraph"] is False:
                dg_fail += 1
        for v in r["g3"]:
            fails = v["none_dirgraph_failed"]
            for arm, a in v["arms"].items():
                if a["dirgraph"] is False:
                    dg_fail += 1
                ev = a["events"]
                for _, _, kind in ev:
                    kinds[(arm, kind)] += 1
                first = ev[0] if ev else None
                ok = (bool(ev) == fails) and (not fails or first[1] == v["flagged_first"])
                if arm in ("P_BARE", "P_GUIDE") and ev:
                    ok = ok and first[2] == ("bare" if arm == "P_BARE" else "guidance")
                if ev and first[2] == "bare" and arm in ("P_HIDE", "P_MASK", "P_APPEND"):
                    bare_listed[arm] += 1
                g3c[(r["label"], arm, fails, ok)] += 1
                if not ok:
                    g3x.append({"domain": r["domain"], "id": r["id"], "label": r["label"], "removed": v["removed"],
                                "arm": arm, "none_dirgraph_failed": fails, "flagged_first": v["flagged_first"], **a})
    n_var = sum(len(r["g3"]) for r in rows)
    g3 = {"PASS": not g3x and dg_fail == 0, "n_variants": n_var,
          "counts": {f"{lab}|{arm}|none_dirgraph_failed={f}|{'ok' if ok else 'UNEXPECTED'}": n
                     for (lab, arm, f, ok), n in sorted(g3c.items())},
          "p_arm_runs_with_dirgraph_failed": dg_fail,
          "first_event_bare_in_hide_mask_append": dict(bare_listed),
          "events_by_arm_kind": {f"{a}|{k}": n for (a, k), n in sorted(kinds.items())},
          "admissible_set_shrinks": sum(r["shrink"] for r in rows), "decisions_checked": sum(r["decisions"] for r in rows),
          "unexpected": g3x}
    # G4
    g4x = [dict(x, domain=r["domain"], id=r["id"]) for r in rows for x in r["g4"]]
    g4 = {"PASS": not g4x, "n_tasks": len(rows), "n_traces": n_var + len(rows), "violations": g4x}
    # G5
    g5x = [dict(x, domain=r["domain"], id=r["id"]) for r in rows for x in r["g5"]]
    g5 = {"PASS": not g5x, "n_runs": sum(len(r["g2"]) for r in rows),
          "p_hide_set_changes_tested": extra[("P_HIDE", "rebuilds")],
          "append_messages_tested": extra[("P_APPEND", "appended_msgs")], "hint_messages_tested": extra[("HINT", "hint_msgs")],
          "violations": g5x}
    for name, obj in (("g2", g2), ("g3", g3), ("g4", g4), ("g5", g5)):
        (out_dir / f"{name}.json").write_text(json.dumps(obj, indent=1, default=str))
    lines = [f"KV7 gates (scripts/gates.py), {len(rows)} eligible tasks, {el:.0f} s",
             f"G2 permitted {'PASS' if g2['PASS_permitted'] else 'FAIL'}; all tasks {'PASS' if g2['PASS_all'] else 'FAIL'}: "
             f"{len(g2f)} failing runs", json.dumps(g2["counts"], indent=1), json.dumps(g2["per_arm_totals"]),
             f"G3 {'PASS' if g3['PASS'] else 'FAIL'}: {n_var} variants, {len(g3x)} unexpected, P-arm runs with dirgraph "
             f"failed {dg_fail}, first event bare in HIDE/MASK/APPEND {dict(bare_listed)}, events {g3['events_by_arm_kind']}, admissible-set shrinks "
             f"{g3['admissible_set_shrinks']} in {g3['decisions_checked']} decisions", json.dumps(g3["counts"], indent=1),
             f"G4 {'PASS' if g4['PASS'] else 'FAIL'}: {len(g4x)} violations",
             f"G5 {'PASS' if g5['PASS'] else 'FAIL'}: {len(g5x)} violations over {g5['n_runs']} runs; P_HIDE set changes "
             f"{g5['p_hide_set_changes_tested']}, append messages {g5['append_messages_tested']}, hints {g5['hint_messages_tested']}"]
    for x in (g2f[:10] + g3x[:10] + g4x[:10] + g5x[:10]):
        lines.append("   " + json.dumps(x, default=str)[:400])
    (out_dir / "gates.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
