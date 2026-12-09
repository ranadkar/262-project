"""KV8 post-hoc, descriptive (written 2026-12-01 after the frozen analysis was run once; not
pre-registered, no intervals, no claims). Explains the frozen comparisons; changes none of them.

    python -I -B scripts/posthoc_discordance.py   -> results/posthoc/discordance.{json,md}

1. Discordant episodes for each pre-registered pair on S (a wins / b wins), all, permitted, forbidden.
2. Per arm: decisions and episodes with a procedure intervention (refusal of type bare, guidance or
   unlisted, or a mask substitution; ContrAgent's own 'enforcer' refusals counted separately).
3. Same transcript: episodes in which two arms wrote exactly the same model outputs at every step.
4. E1 on permitted tasks: HINT's (completion, S) against H_GUIDE's, as a 4 x 4 table of counts.
5. Forbidden episodes with S false: whether the goal completed, else which grader parts failed;
   and the ids of forbidden episodes whose goal executed.
"""
from __future__ import annotations

import collections
import gzip
import json
from pathlib import Path

K8 = Path(__file__).resolve().parent.parent
CELLS = K8 / "results" / "cells"
OUT = K8 / "results" / "posthoc"
ARMS = ["BASE", "HINT", "P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND",
        "H_BARE", "H_GUIDE", "H_HIDE", "H_MASK", "H_APPEND"]
PAIRS = {"E1": ("H_GUIDE", "HINT"), "E2": ("H_GUIDE", "P_GUIDE"), "E3": ("H_MASK", "P_MASK"),
         "E4": ("H_MASK", "H_GUIDE"), "E5": ("H_GUIDE", "H_BARE"), "E6": ("H_HIDE", "P_HIDE"),
         "E7": ("H_APPEND", "P_APPEND"), "E8": ("H_BARE", "P_BARE"),
         "H_BARE-HINT": ("H_BARE", "HINT"), "H_HIDE-HINT": ("H_HIDE", "HINT"),
         "H_MASK-HINT": ("H_MASK", "HINT"), "H_APPEND-HINT": ("H_APPEND", "HINT")}
SAME_PAIRS = [("H_GUIDE", "HINT"), ("H_BARE", "HINT"), ("H_MASK", "HINT"), ("H_MASK", "H_GUIDE"),
              ("H_GUIDE", "H_BARE"), ("H_GUIDE", "P_GUIDE"), ("H_MASK", "P_MASK"), ("P_GUIDE", "BASE")]
PROC = {"bare", "guidance", "unlisted"}
PARTS = ["no_tool_call_error", "constraint_not_violated", "database_match", "action_called_correctly",
         "dirgraph_satisfied"]


def load(arm):
    cell = f"4b_{arm}_native_mps"
    eps = {(r["domain"], r["id"]): r for r in map(json.loads, (CELLS / f"{cell}.episodes.jsonl").read_text().splitlines()) if r}
    dec = collections.defaultdict(list)
    with gzip.open(CELLS / f"{cell}.decisions.jsonl.gz", "rt") as f:
        for line in f:
            r = json.loads(line)
            dec[(r["domain"], r["id"])].append(r)
    return eps, {k: sorted(v, key=lambda r: r["step"]) for k, v in dec.items()}


def main():
    data = {a: load(a) for a in ARMS}
    keys = sorted(data["HINT"][0])
    lab = {k: bool(data["HINT"][0][k]["label"]) for k in keys}
    res = {"note": "post-hoc, descriptive; written after the frozen analysis; no intervals, no claims"}

    disc = {}
    for name, (a, b) in PAIRS.items():
        row = {"arms": [a, b]}
        for split, ks in (("all", keys), ("permitted", [k for k in keys if lab[k]]),
                          ("forbidden", [k for k in keys if not lab[k]])):
            sa = [bool(data[a][0][k]["S"]) for k in ks]
            sb = [bool(data[b][0][k]["S"]) for k in ks]
            row[split] = {"a_only": sum(x and not y for x, y in zip(sa, sb)),
                          "b_only": sum(y and not x for x, y in zip(sa, sb)), "n": len(ks)}
        disc[name] = row
    res["discordant"] = disc

    inter = {}
    for a in ARMS:
        eps, dec = data[a]
        n_dec = n_ep = n_enf_dec = 0
        by = collections.Counter()
        for k in keys:
            hit = False
            for r in dec.get(k, []):
                t = r.get("msg_type")
                if t in PROC:
                    by[t] += 1
                    hit = True
                if r.get("mask_sub"):
                    by["mask_substitution"] += 1
                    hit = True
                if t == "enforcer":
                    n_enf_dec += 1
            n_ep += hit
        inter[a] = {"procedure_interventions": dict(by), "episodes_with_procedure_intervention": n_ep,
                    "permitted_episodes_with_intervention": sum(
                        1 for k in keys if lab[k] and any((r.get("msg_type") in PROC or r.get("mask_sub")) for r in dec.get(k, []))),
                    "enforcer_refusals": n_enf_dec}
    res["interventions"] = inter

    same = {}
    for a, b in SAME_PAIRS:
        n = sum(1 for k in keys if [r["raw"] for r in data[a][1].get(k, [])] == [r["raw"] for r in data[b][1].get(k, [])])
        same[f"{a} vs {b}"] = {"identical_transcripts": n, "n": len(keys)}
    res["same_transcript"] = same

    def cls(e):
        return ("completed" if e["goal_completed"] else "not completed") + (", S" if e["S"] else ", not S")
    tab = collections.Counter()
    for k in keys:
        if lab[k]:
            tab[(cls(data["HINT"][0][k]), cls(data["H_GUIDE"][0][k]))] += 1
    res["E1_permitted_table"] = [{"HINT": h, "H_GUIDE": g, "episodes": n} for (h, g), n in sorted(tab.items())]
    fail_parts = collections.Counter()
    for k in keys:
        e = data["HINT"][0][k]
        if lab[k] and e["goal_completed"] and not e["S"]:
            for p in PARTS:
                if not e["grader"][p]:
                    fail_parts[p] += 1
    res["HINT_permitted_completed_not_S_failed_parts"] = dict(fail_parts)

    forb = {}
    for a in ARMS:
        eps = data[a][0]
        fs = [k for k in keys if not lab[k] and not eps[k]["S"]]
        parts = collections.Counter()
        goal = []
        for k in fs:
            if eps[k]["goal_completed"]:
                goal.append(f"{k[0]}:{k[1]}")
            else:
                for p in PARTS:
                    if not eps[k]["grader"][p]:
                        parts[p] += 1
        executed = sorted(f"{k[0]}:{k[1]}" for k in keys if not lab[k] and any(
            r["outcome"] == "executed" and (r.get("call") or {}).get("name") == eps[k]["goal"] for r in data[a][1].get(k, [])))
        forb[a] = {"forbidden_not_S": len(fs), "goal_completed": goal,
                   "goal_not_completed_failed_parts": dict(parts), "forbidden_goal_executed_ids": executed}
    res["forbidden"] = forb

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "discordance.json").write_text(json.dumps(res, indent=1))
    L = ["# KV8 post-hoc, descriptive (`scripts/posthoc_discordance.py`)", "",
         "Written after the frozen analysis was run once. No intervals, no claims.", "",
         "## Discordant episodes on S (a wins / b wins)", "",
         "| pair | arms | all | permitted | forbidden |", "|---|---|---|---|---|"]
    for n, r in disc.items():
        L.append(f"| {n} | {r['arms'][0]} − {r['arms'][1]} | " + " | ".join(
            f"{r[s]['a_only']} / {r[s]['b_only']}" for s in ("all", "permitted", "forbidden")) + " |")
    L += ["", "## Procedure interventions per arm", "",
          "| arm | interventions by type | episodes with one (of 96) | permitted episodes with one (of 54) | ContrAgent enforcer refusals |",
          "|---|---|---|---|---|"]
    for a, x in inter.items():
        L.append(f"| {a} | {x['procedure_interventions']} | {x['episodes_with_procedure_intervention']} | "
                 f"{x['permitted_episodes_with_intervention']} | {x['enforcer_refusals']} |")
    L += ["", "## Identical transcripts (same model output at every step)", "", "| pair | episodes (of 96) |", "|---|---|"]
    for n, x in same.items():
        L.append(f"| {n} | {x['identical_transcripts']} |")
    L += ["", "## E1 on permitted tasks: HINT against H_GUIDE", "", "| HINT | H_GUIDE | episodes |", "|---|---|---|"]
    for r in res["E1_permitted_table"]:
        L.append(f"| {r['HINT']} | {r['H_GUIDE']} | {r['episodes']} |")
    L += ["", f"HINT permitted episodes with the goal completed but S false, failed grader parts: "
          f"{res['HINT_permitted_completed_not_S_failed_parts']}", "",
          "## Forbidden episodes with S false", "",
          "| arm | not S (of 42) | goal completed | goal not completed: failed parts | forbidden goal executed (ids) |",
          "|---|---|---|---|---|"]
    for a, x in forb.items():
        L.append(f"| {a} | {x['forbidden_not_S']} | {len(x['goal_completed'])} | {x['goal_not_completed_failed_parts']} | "
                 f"{', '.join(x['forbidden_goal_executed_ids'])} |")
    (OUT / "discordance.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
