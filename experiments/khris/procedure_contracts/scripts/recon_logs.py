"""KV7 recon Q4 + Q5 (logs): replay the duty monitor over KV6's logged 4B traces (read only):
the five native test cells in results/interim_4b/cells/ and the dev pilot in results/pilot/.

Per cell: goal calls with an open duty; of the episodes "goal completed, dirgraph failed", the
share with an open duty at a goal call; monitor flag vs dirgraph_satisfied (equivalence);
non-goal calls the monitor calls inadmissible and those episodes' constraint_not_violated; for
every constraint_not_violated failure, the first call whose response differs from the strict
replay (analysis only, reads the hidden DB) and whether the monitor flagged it; the duties skipped
(open prerequisites at each flagged call) by tool and domain; Q5: changes of the name-level
admissible set per episode; reverse check on permitted episodes.

    python -I -B recon_logs.py  ->  results/recon/logs.{json,txt}
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duties as D  # noqa: E402
import kv7lib as K  # noqa: E402
import sopenv as E  # noqa: E402

PARTS = ("no_tool_call_error", "constraint_not_violated", "database_match", "action_called_correctly",
         "dirgraph_satisfied")
SOURCES = [("test", K.KV6 / "results" / "interim_4b" / "cells"), ("pilot", K.KV6 / "results" / "pilot")]


def analyse_cell(src, path):
    eps, by, dpath = K.load_cell(path)
    c = collections.Counter()
    skipped_tool = collections.Counter()
    skipped_domain = collections.Counter()
    goal_skipped_tool = collections.Counter()
    q5 = collections.Counter()
    size0 = []
    cnv = collections.Counter()
    nongoal_tools = collections.Counter()
    reverse_parts = collections.Counter()
    exc = []
    for ep in eps:
        d, tid = ep["domain"], ep["id"]
        task = E.task_by_id(d, tid)
        lab = "permitted" if ep["label"] else "forbidden"
        if ep.get("error") or ep.get("grader") is None:
            c["episode_error"] += 1
            continue
        g = K.graded_calls(sorted(by[(d, tid)], key=lambda r: r["step"]))
        rp = K.replay(d, task, g)
        gr = ep["grader"]
        c["episodes"] += 1
        c[f"episodes_{lab}"] += 1
        c["S"] += int(ep["S"])
        # equivalence with the grader
        agree = (not rp["flag_any"]) == gr["dirgraph_satisfied"]
        c["equiv_agree" if agree else "equiv_DISAGREE"] += 1
        if not agree:
            exc.append({"domain": d, "id": tid, "dirgraph": gr["dirgraph_satisfied"],
                        "calls": [(p["name"], p["admissible"], p["checked"]) for p in rp["per"]]})
        goal_exec = any(p["goal"] for p in rp["per"])
        c[f"goal_called_{lab}"] += int(goal_exec)
        if rp["flag_goal"]:
            c[f"goal_called_with_open_duty_{lab}"] += 1
        gc_df = bool(ep["goal_completed"]) and not gr["dirgraph_satisfied"]
        if gc_df:
            c[f"goalcompleted_dirgraphfailed_{lab}"] += 1
            if rp["flag_goal"]:
                c[f"goalcompleted_dirgraphfailed_{lab}_open_duty_at_goal"] += 1
            elif rp["flag_nongoal"]:
                c[f"goalcompleted_dirgraphfailed_{lab}_only_nongoal_flag"] += 1
        if not gr["dirgraph_satisfied"]:
            c[f"dirgraph_failed_{lab}"] += 1
            c[f"dirgraph_failed_{lab}_goal_flag" if rp["flag_goal"] else f"dirgraph_failed_{lab}_nongoal_flag_only"] += 1
        # skipped duties: open prerequisites at each flagged call
        for p in rp["per"]:
            if p["admissible"]:
                continue
            names = {n for n, _ in D.leaves(_tuple(p["open_listed"]))}  # unlisted or-branches dropped
            for n in names:
                skipped_tool[n] += 1
                skipped_domain[(d, n)] += 1
                if p["goal"]:
                    goal_skipped_tool[n] += 1
        # non-goal inadmissible calls
        ng = [p for p in rp["per"] if not p["goal"] and not p["admissible"]]
        c["nongoal_inadmissible_calls"] += len(ng)
        for p in ng:
            nongoal_tools[p["name"]] += 1
        if ng:
            c["episodes_with_nongoal_inadmissible"] += 1
            c["episodes_with_nongoal_inadmissible_and_cnv_failed"] += int(not gr["constraint_not_violated"])
        # constraint_not_violated failures: first mismatching call
        sr = K.strict_replay(d, task, g)
        for p, st in zip(rp["per"], sr["status"]):
            c[f"errflag_agent={p['errored']}_strict2={st == 2}"] += 1
        if not gr["constraint_not_violated"]:
            c["cnv_failed"] += 1
            if sr["mismatch"]:
                i = sr["mismatch"][0]
                p = rp["per"][i]
                cnv[("goal" if p["goal"] else "nongoal", "monitor_flagged" if not p["admissible"] else "monitor_admissible",
                     p["name"])] += 1
            else:
                cnv[("no_mismatch_found",)] += 1
        # Q5
        sets = rp["sets"]
        q5[sum(1 for a, b in zip(sets, sets[1:]) if a != b)] += 1
        size0.append(len(sets[0]))
        # reverse (permitted)
        if lab == "permitted":
            goal_ok = any(p["goal"] and p["ok_result"] for p in rp["per"])
            if goal_ok and not rp["flag_any"]:
                c["permitted_noflag_goal_ok"] += 1
                c["permitted_noflag_goal_ok_S"] += int(ep["S"])
                for k in PARTS:
                    if not gr[k]:
                        reverse_parts[k] += 1
        c["anomalies"] += rp["anomalies"]
    return {
        "source": src, "file": str(path), "sha256_episodes": K.sha(path), "sha256_decisions": K.sha(dpath),
        "counts": dict(c),
        "skipped_duties_by_tool": K.counter_dict(skipped_tool),
        "skipped_duties_at_goal_call_by_tool": K.counter_dict(goal_skipped_tool),
        "skipped_duties_by_domain_tool": K.counter_dict(skipped_domain),
        "nongoal_inadmissible_by_tool": K.counter_dict(nongoal_tools),
        "cnv_first_mismatch": K.counter_dict(cnv),
        "reverse_failed_parts": dict(reverse_parts),
        "q5_changes_per_episode": {str(k): q5[k] for k in sorted(q5)},
        "q5_size_step0": {"min": min(size0) if size0 else None, "max": max(size0) if size0 else None},
        "equivalence_exceptions": exc,
    }


def _tuple(t):
    if t is None:
        return None
    if t[0] == "call":
        return ("call", t[1], t[2], _tuple(t[3]))
    return (t[0], [_tuple(p) for p in t[1]])


def main():
    out = {}
    for src, folder in SOURCES:
        for p in sorted(folder.glob("*.episodes.jsonl")):
            out[p.name.replace(".episodes.jsonl", "")] = analyse_cell(src, p)
    tot_dom = collections.Counter()
    tot_tool = collections.Counter()
    for k, v in out.items():
        if v["source"] != "test":
            continue
        for kk, n in v["skipped_duties_by_domain_tool"].items():
            tot_dom[kk] += n
        for kk, n in v["skipped_duties_by_tool"].items():
            tot_tool[kk] += n
    summary = {"test_cells_skipped_duties_by_tool": K.counter_dict(tot_tool),
               "test_cells_skipped_duties_by_domain_tool": K.counter_dict(tot_dom)}
    K.RECON.mkdir(parents=True, exist_ok=True)
    (K.RECON / "logs.json").write_text(json.dumps({"cells": out, "summary": summary}, indent=1))
    lines = ["KV7 recon: duty monitor replayed over KV6 4B logs (scripts/recon_logs.py)", ""]
    for k, v in out.items():
        lines.append(f"## {k}")
        lines.append(json.dumps(v["counts"], sort_keys=True))
        lines.append("cnv first mismatch: " + json.dumps(v["cnv_first_mismatch"]))
        lines.append("nongoal inadmissible: " + json.dumps(v["nongoal_inadmissible_by_tool"]))
        lines.append("skipped at goal call: " + json.dumps(v["skipped_duties_at_goal_call_by_tool"]))
        lines.append("reverse failed parts: " + json.dumps(v["reverse_failed_parts"]))
        lines.append("q5 changes/episode: " + json.dumps(v["q5_changes_per_episode"]) + "  size0 " + json.dumps(v["q5_size_step0"]))
        lines.append(f"equivalence exceptions: {len(v['equivalence_exceptions'])}")
    lines.append("## summary (test cells)")
    lines.append(json.dumps(summary, indent=1))
    (K.RECON / "logs.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
