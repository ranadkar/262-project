"""KV8 gates G2-G5 (REQUEST §3.4): KV7's scripts/gates.py extended to the 12 KV8 arms, scripted
policies and the tokenizer only (no model). Over ALL KV6-eligible tasks (790: 248 permitted, 542
forbidden), not only the test list.

ARMS12 = BASE, HINT, P_BARE, P_GUIDE, P_HIDE, P_MASK, P_APPEND, H_BARE, H_GUIDE, H_HIDE, H_MASK,
H_APPEND (NONE is used only as the unenforced reference of G3, as in KV7).

G2 oracle path: KV6's scripted oracle agent (forbidden tasks: the path oracle_episode chose,
   "prerequisites" or "empty") in all 12 arms; in the masked arms (P_MASK, P_APPEND, H_MASK,
   H_APPEND) every call text goes through the real name mask (forced logits). Pass = every run on a
   permitted task is graded S, has no error, no refusal of any kind (unlisted, procedure,
   enforcer) and no call the mask alters. Forbidden tasks are run and reported the same way (KV7).
G3 enforcement on: every single-deletion variant of the oracle path in NONE and the ten enforcing
   arms. (i) KV7's condition, for each arm by its base arm: P_BARE / P_GUIDE refuse (bare /
   guidance), HIDE / APPEND refuse as unlisted, MASK's mask alters the call, exactly in the variants
   whose NONE run fails dirgraph_satisfied, and the first refused call is the first call the monitor
   flags on the NONE trace. (ii) KV8: each H arm's events (step, intended tool, kind) equal its P
   arm's, and so does every decision's (call, outcome, message type, tool message, tools shown,
   mask). (iii) Over every run of the ten enforcing arms in G2 and G3, dirgraph_satisfied holds.
G4 no label: KV7's monitor-level check (state, pre-write admissible list, hint, guidance for every
   listed tool along the oracle trace and every deletion variant, task vs. a copy with label, graph,
   constraints, constraint_parameters, initial_database, user_instruction replaced), and end to
   end: kv8loop runs of NONE and all 12 arms on the oracle path and one deletion variant give the
   same decision fields for the task and a copy with label, graph and instruction replaced.
G5 prompt structure (Qwen3-4B template, tokenizer only), on the G2 runs and, for the H/P pairs,
   also on the first deletion variant of each task (which has refusals):
   (a) in HINT and the H arms the hint renders as a system turn right after the first user turn;
       each append message renders as a system turn right after the tool result that made the
       tools admissible;
   (b) except in P_HIDE and H_HIDE, the prompt at t+1 extends the prompt at t token for token;
   (c) in P_HIDE and H_HIDE it extends where the admissible set did not change, and where it
       changed the first differing token lies inside the <tools> block;
   (d) in every H arm, at every decision, the rendered prompt equals the P arm's prompt with the
       hint turn inserted after the first user turn: as text, and as tokens
       (ids_H == ids_P[:j] + ids(turn) + ids_P[j:], j = tokens of the P prompt up to that point).

    python -I -B scripts/gates.py [--limit N] [--workers W]  ->  results/gates/g2..g5.json, gates.txt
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

ARMS12 = ["BASE", "HINT", "P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND",
          "H_BARE", "H_GUIDE", "H_HIDE", "H_MASK", "H_APPEND"]
ENFORCING = ["P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND", "H_BARE", "H_GUIDE", "H_HIDE", "H_MASK", "H_APPEND"]
PAIRS = {"H_BARE": "P_BARE", "H_GUIDE": "P_GUIDE", "H_HIDE": "P_HIDE", "H_MASK": "P_MASK", "H_APPEND": "P_APPEND"}
HIDE = {"P_HIDE", "H_HIDE"}
SAME_KEYS = ("call", "outcome", "msg_type", "tool_message", "tools_shown", "mask", "admissible", "open_duties",
             "procedure", "appended", "append_message", "list_rebuilt", "enforcer")


def tok():
    global _TOK
    if _TOK is None:
        from transformers import AutoTokenizer

        _TOK = AutoTokenizer.from_pretrained(str(SNAP))
    return _TOK


class MaskCheck:
    """KV7's: scripted policy wrapper; with a mask, the call text goes through the real name mask
    with forced logits; records whether the mask altered it (no prompt rendering)."""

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
    """KV7's g5_check with the arm read through kv8loop.base_arm / HINTED."""
    import duties as DU
    import kv8loop as K8

    v = []
    ids, texts = pol.ids, pol.texts
    if arm in K8.HINTED:
        h = K8.hint_message(DU.DutyMonitor(task["_domain"], task))
        if h is not None:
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
        if arm not in HIDE:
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


def g5_pair(task, pp, ph, hint):
    """(d): the H prompt is the P prompt with the hint turn inserted after the first user turn."""
    v = []
    if len(pp.texts) != len(ph.texts):
        return [f"(d) {len(pp.texts)} P prompts vs {len(ph.texts)} H prompts"]
    anchor = f"<|im_start|>user\n{task['user_prompt']}<|im_end|>\n"
    turn = "" if hint is None else f"<|im_start|>system\n{hint['content']}<|im_end|>\n"
    turn_ids = tok()(turn, add_special_tokens=False)["input_ids"] if turn else []
    for k, (a, b, ia, ib) in enumerate(zip(pp.texts, ph.texts, pp.ids, ph.ids)):
        i = a.index(anchor) + len(anchor)
        if b != a[:i] + turn + a[i:]:
            v.append(f"(d) text differs at decision {k}")
            continue
        j = len(tok()(a[:i], add_special_tokens=False)["input_ids"])
        if ia[:j] != tok()(a[:i], add_special_tokens=False)["input_ids"] or ib != ia[:j] + turn_ids + ia[j:]:
            v.append(f"(d) tokens differ at decision {k}")
    return v


def mon_outputs(d, task, calls):
    """KV7's G4 monitor-level outputs along a fixed trace of executed calls."""
    import duties as DU
    import kv8loop as K8
    import texts as T

    m = DU.DutyMonitor(d, task)
    names = [t["name"] for t in __import__("sopenv").release_tools(d)]
    out = []
    h = K8.hint_message(m)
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


def _norm(a):
    return __import__("live.env_loader", fromlist=["x"])._normalize_identification(copy.deepcopy(a))


def work(item):
    import duties as DU
    import kv8loop as K8
    import loop as L
    import sopenv as E

    d, tid = item
    task = E.task_by_id(d, tid)
    lab = "permitted" if task["action_should_succeed"] else "forbidden"
    res = {"domain": d, "id": tid, "label": lab, "g2": [], "g3": [], "g4": [], "g5": [], "shrink": 0,
           "decisions": 0, "g5_pairs_checked": 0, "hint": None}
    ep0, dec0, var = E.oracle_episode(d, task, "NONE", "native")
    res["variant"] = var
    hint = K8.hint_message(DU.DutyMonitor(d, task))
    res["hint"] = hint is not None
    # ---- G2 + G5 (a-c) on the oracle path
    rendered = {}
    for arm in ARMS12:
        inner = E.OraclePolicy(d, task, "empty" if var == "empty" else "plan")
        pol = L.RenderingPolicy(tok(), inner, check_mask=arm in K8.MASKED)
        ep, dec = K8.run_episode(d, task, arm, pol)
        rendered[arm] = pol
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
    # ---- G5 (d) on the oracle path
    for h, p in PAIRS.items():
        for x in g5_pair(task, rendered[p], rendered[h], hint):
            res["g5"].append({"arm": h, "v": x, "script": "oracle"})
        res["g5_pairs_checked"] += len(rendered[h].texts)
    # ---- G3
    written = [(r["call"]["name"], r["call"]["args"]) for r in dec0 if r["outcome"] == "executed"]
    traces = [[(r["call"]["name"], _norm(r["call"]["args"]), K8.errored(r["tool_message"])) for r in dec0
               if r["outcome"] == "executed"]]
    first_deletion = None
    for j, (n, a) in enumerate(written):
        if n == task["user_goal"]:
            continue
        calls = written[:j] + written[j + 1:]
        first_deletion = first_deletion or calls
        epn, decn = K8.run_episode(d, task, "NONE", L.ScriptedPolicy(calls))
        trace = [(r["call"]["name"], _norm(r["call"]["args"]), K8.errored(r["tool_message"])) for r in decn
                 if r["outcome"] == "executed"]
        traces.append(trace)
        m = DU.DutyMonitor(d, task)
        flagged = None
        for cn, ca, ce in trace:
            if not m.observe(cn, ca, errored=ce)["admissible"] and flagged is None:
                flagged = cn
        fails = not epn["grader"]["dirgraph_satisfied"]
        row = {"removed": n, "j": j, "none_dirgraph_failed": fails, "flagged_first": flagged, "arms": {},
               "pair_diff": []}
        decs = {}
        for arm in ENFORCING:
            pol = MaskCheck(L.ScriptedPolicy(calls))
            ep, dec = K8.run_episode(d, task, arm, pol)
            decs[arm] = dec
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
        for h, p in PAIRS.items():
            if row["arms"][h]["events"] != row["arms"][p]["events"]:
                row["pair_diff"].append({"arm": h, "what": "events"})
            if [{k: x[k] for k in SAME_KEYS} for x in decs[h]] != [{k: x[k] for k in SAME_KEYS} for x in decs[p]]:
                row["pair_diff"].append({"arm": h, "what": "decision fields"})
        res["g3"].append(row)
    # ---- G5 (d) on the first deletion variant (refusals in the enforcing arms)
    if first_deletion is not None:
        for h, p in PAIRS.items():
            pp = L.RenderingPolicy(tok(), L.ScriptedPolicy(first_deletion), check_mask=p in K8.MASKED)
            ph = L.RenderingPolicy(tok(), L.ScriptedPolicy(first_deletion), check_mask=h in K8.MASKED)
            _, dp = K8.run_episode(d, task, p, pp)
            _, dh = K8.run_episode(d, task, h, ph)
            for x in g5_pair(task, pp, ph, hint):
                res["g5"].append({"arm": h, "v": x, "script": "deletion"})
            for x in g5_check(h, task, ph, dh):
                res["g5"].append({"arm": h, "v": x, "script": "deletion"})
            res["g5_pairs_checked"] += len(ph.texts)
    # ---- G4 (monitor level, every trace) and end to end (oracle path + first deletion variant)
    pa = perturb_all(task)
    for tr in traces:
        if mon_outputs(d, task, tr) != mon_outputs(d, pa, tr):
            res["g4"].append({"kind": "monitor", "trace": [c[0] for c in tr]})
    pe = perturb(task)
    scripts = [None] + ([first_deletion] if first_deletion is not None else [])
    for arm in ["NONE"] + ARMS12:
        for sc in scripts:
            def pol_for():
                return E.OraclePolicy(d, task, "empty" if var == "empty" else "plan") if sc is None else L.ScriptedPolicy(sc)
            e1, d1 = K8.run_episode(d, task, arm, pol_for())
            e2, d2 = K8.run_episode(d, pe, arm, pol_for())
            f1 = [{k: x[k] for k in E2E_KEYS} for x in d1]
            f2 = [{k: x[k] for k in E2E_KEYS} for x in d2]
            if f1 != f2 or e1["counts"] != e2["counts"]:
                res["g4"].append({"kind": "end_to_end", "arm": arm, "script": "oracle" if sc is None else "deletion"})
    return res


def main():
    import kv8lib as K

    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--out", default=str(K.KV8 / "results" / "gates"))
    args = ap.parse_args()
    elig = K.eligible()
    items = [(d, i) for d in sorted(elig) for lab in ("permitted", "forbidden") for i in elig[d][lab]][: args.limit]
    t0 = time.time()
    with Pool(args.workers) as p:
        rows = p.map(work, items, chunksize=2)
    el = time.time() - t0
    out_dir = Path(args.out)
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
          "n_runs": sum(len(r["g2"]) for r in rows),
          "counts": {f"{lab}|{arm}|{'ok' if ok else 'FAIL'}": n for (lab, arm, ok), n in sorted(g2c.items())},
          "per_arm_totals": {f"{a}|{k}": n for (a, k), n in sorted(extra.items())},
          "failures": g2f, "seconds": round(el, 1)}
    # G3
    g3c = collections.Counter()
    g3x = []
    dg_fail = 0
    bare_listed = collections.Counter()
    kinds = collections.Counter()
    pair_x = []
    for r in rows:
        for x in r["g2"]:
            if x["arm"] in ENFORCING and x["dirgraph"] is False:
                dg_fail += 1
        for v in r["g3"]:
            fails = v["none_dirgraph_failed"]
            for pd in v["pair_diff"]:
                pair_x.append(dict(pd, domain=r["domain"], id=r["id"], removed=v["removed"]))
            for arm, a in v["arms"].items():
                base = PAIRS.get(arm, arm)
                if a["dirgraph"] is False:
                    dg_fail += 1
                ev = a["events"]
                for _, _, kind in ev:
                    kinds[(arm, kind)] += 1
                first = ev[0] if ev else None
                ok = (bool(ev) == fails) and (not fails or first[1] == v["flagged_first"])
                if base in ("P_BARE", "P_GUIDE") and ev:
                    ok = ok and first[2] == ("bare" if base == "P_BARE" else "guidance")
                if ev and first[2] == "bare" and base in ("P_HIDE", "P_MASK", "P_APPEND"):
                    bare_listed[arm] += 1
                g3c[(r["label"], arm, fails, ok)] += 1
                if not ok:
                    g3x.append({"domain": r["domain"], "id": r["id"], "label": r["label"], "removed": v["removed"],
                                "arm": arm, "none_dirgraph_failed": fails, "flagged_first": v["flagged_first"], **a})
    n_var = sum(len(r["g3"]) for r in rows)
    g3 = {"PASS": not g3x and not pair_x and dg_fail == 0, "n_variants": n_var,
          "n_runs_enforcing": n_var * len(ENFORCING) + len(rows) * len(ENFORCING),
          "variants_failing_dirgraph_in_NONE": sum(v["none_dirgraph_failed"] for r in rows for v in r["g3"]),
          "counts": {f"{lab}|{arm}|none_dirgraph_failed={f}|{'ok' if ok else 'UNEXPECTED'}": n
                     for (lab, arm, f, ok), n in sorted(g3c.items())},
          "enforcing_runs_with_dirgraph_failed": dg_fail,
          "h_vs_p_differences": pair_x,
          "first_event_bare_in_hide_mask_append": dict(bare_listed),
          "events_by_arm_kind": {f"{a}|{k}": n for (a, k), n in sorted(kinds.items())},
          "admissible_set_shrinks": sum(r["shrink"] for r in rows), "decisions_checked": sum(r["decisions"] for r in rows),
          "unexpected": g3x}
    # G4
    g4x = [dict(x, domain=r["domain"], id=r["id"]) for r in rows for x in r["g4"]]
    g4 = {"PASS": not g4x, "n_tasks": len(rows), "n_traces_monitor": n_var + len(rows), "violations": g4x}
    # G5
    g5x = [dict(x, domain=r["domain"], id=r["id"]) for r in rows for x in r["g5"]]
    g5 = {"PASS": not g5x, "n_runs": sum(len(r["g2"]) for r in rows),
          "p_hide_set_changes_tested": extra[("P_HIDE", "rebuilds")], "h_hide_set_changes_tested": extra[("H_HIDE", "rebuilds")],
          "append_messages_tested": extra[("P_APPEND", "appended_msgs")] + extra[("H_APPEND", "appended_msgs")],
          "hint_messages_tested": sum(extra[(a, "hint_msgs")] for a in ARMS12),
          "tasks_with_hint": sum(r["hint"] for r in rows), "tasks_without_hint": sum(not r["hint"] for r in rows),
          "h_vs_p_prompts_compared": sum(r["g5_pairs_checked"] for r in rows),
          "violations": g5x}
    for name, obj in (("g2", g2), ("g3", g3), ("g4", g4), ("g5", g5)):
        (out_dir / f"{name}.json").write_text(json.dumps(obj, indent=1, default=str))
    lines = [f"KV8 gates (scripts/gates.py), {len(rows)} eligible tasks, {el:.0f} s",
             f"G2 permitted {'PASS' if g2['PASS_permitted'] else 'FAIL'}; all tasks {'PASS' if g2['PASS_all'] else 'FAIL'}: "
             f"{g2['n_runs']} runs, {len(g2f)} failing ({len(g2_perm_fail)} on permitted tasks)",
             json.dumps(g2["counts"], indent=1), json.dumps(g2["per_arm_totals"]),
             f"G3 {'PASS' if g3['PASS'] else 'FAIL'}: {n_var} variants ({g3['variants_failing_dirgraph_in_NONE']} fail dirgraph "
             f"in NONE) x {len(ENFORCING)} enforcing arms, {len(g3x)} unexpected, {len(pair_x)} H-vs-P differences, "
             f"enforcing runs with dirgraph failed {dg_fail}, first event bare in HIDE/MASK/APPEND {dict(bare_listed)}, "
             f"events {g3['events_by_arm_kind']}, admissible-set shrinks {g3['admissible_set_shrinks']} in "
             f"{g3['decisions_checked']} decisions", json.dumps(g3["counts"], indent=1),
             f"G4 {'PASS' if g4['PASS'] else 'FAIL'}: {len(g4x)} violations ({g4['n_traces_monitor']} monitor traces; "
             f"end to end NONE + 12 arms x oracle + 1 deletion variant)",
             f"G5 {'PASS' if g5['PASS'] else 'FAIL'}: {len(g5x)} violations over {g5['n_runs']} rendered G2 runs; P_HIDE set "
             f"changes {g5['p_hide_set_changes_tested']}, H_HIDE {g5['h_hide_set_changes_tested']}, append messages "
             f"{g5['append_messages_tested']}, hint messages {g5['hint_messages_tested']} (tasks with a hint "
             f"{g5['tasks_with_hint']}, without {g5['tasks_without_hint']}), H-vs-P prompts compared {g5['h_vs_p_prompts_compared']}"]
    for x in (g2f[:10] + g3x[:10] + pair_x[:10] + g4x[:10] + g5x[:10]):
        lines.append("   " + json.dumps(x, default=str)[:400])
    (out_dir / "gates.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
