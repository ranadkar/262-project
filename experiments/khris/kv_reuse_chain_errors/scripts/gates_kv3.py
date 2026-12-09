"""Check KV3 gates G1-G4 (REQUEST.md §5) from run outputs. Exit 1 on any failure.

    python scripts/gates_kv3.py g1 g4 g3 g2

G1  results/gates_kv2_repro.json  == KV2 results/gates.json (every value)
G2  results/tfchain.jsonl i=1     == KV2 phaseB_decisions.jsonl text, per method
G3  results/gate3_ownexact_EXACT_H.jsonl == KV2 Phase A trajectories + outcomes (10 episodes)
G4  results/gate4_ownchain_PC_H.jsonl    == KV2 phaseC_PC_H.jsonl (5 episodes)
"""

from __future__ import annotations

import json
import sys

from common import KV2_RESULTS, RESULTS


def jl(p):
    return [json.loads(l) for l in open(p)]


def g1():
    mine = json.load(open(RESULTS / "gates_kv2_repro.json"))
    ref = json.load(open(KV2_RESULTS / "gates.json"))
    return {"pass": mine == ref and mine.get("pass") is True, "identical": mine == ref}


def g2():
    B = {(r["domain"], r["key"], r["i"]): r for r in jl(KV2_RESULTS / "phaseB_decisions.jsonl")}
    T = [r for r in jl(RESULTS / "tfchain.jsonl") if r["i"] == 1]
    expect = sorted(k for k in B if k[2] == 1)
    res, ok = {}, True
    for m in ("PC_H", "CB15_H", "EPIC128_H"):
        rows = {(r["domain"], r["key"], 1): r for r in T if r["method"] == m}
        bad = [k for k in expect if k not in rows or rows[k]["text"] != B[k]["conds"][m]["text"]]
        res[m] = {"n_expected": len(expect), "n_found": len(rows), "mismatch": [list(k) for k in bad]}
        ok &= not bad and len(rows) == len(expect)
    res["pass"] = bool(ok)
    return res


def compare_episodes(mine, ref, fields):
    out, ok = [], True
    for e in mine:
        r = ref[(e["domain"], e["key"])]
        same_ok = bool(e.get("ok")) == bool(r.get("ok"))
        diffs = {f: [i for i, (a, b) in enumerate(zip(e["decisions"], r["decisions"])) if a[f] != b[f]]
                 for f in fields}
        same_len = len(e["decisions"]) == len(r["decisions"])
        good = same_ok and same_len and not any(diffs.values())
        out.append({"domain": e["domain"], "key": e["key"], "ok": e.get("ok"), "ref_ok": r.get("ok"),
                    "calls": len(e["decisions"]), "ref_calls": len(r["decisions"]), "diffs": diffs, "pass": good})
        ok &= good
    return out, ok


def g3():
    A = {(e["domain"], e["key"]): e for e in jl(KV2_RESULTS / "phaseA_episodes.jsonl")}
    mine = jl(RESULTS / "gate3_ownexact_EXACT_H.jsonl")
    eps, ok = compare_episodes(mine, A, ["text"])
    doms = {e["domain"] for e in mine}
    return {"episodes": eps, "n": len(mine), "pass": bool(ok and len(mine) >= 10 and len(doms) == 5)}


def g4():
    C = {(e["domain"], e["key"]): e for e in jl(KV2_RESULTS / "phaseC_PC_H.jsonl")}
    mine = jl(RESULTS / "gate4_ownchain_PC_H.jsonl")
    eps, ok = compare_episodes(mine, C, ["text", "used"])
    return {"episodes": eps, "n": len(mine), "pass": bool(ok and len(mine) == 5)}


def main():
    which = sys.argv[1:] or ["g1", "g2", "g3", "g4"]
    path = RESULTS / "gates_kv3.json"
    try:
        res = json.load(open(path))
    except FileNotFoundError:
        res = {}
    for g in which:
        res[g.upper()] = globals()[g]()
        print(g.upper(), "PASS" if res[g.upper()]["pass"] else "FAIL", flush=True)
    json.dump(res, open(path, "w"), indent=2)
    sys.exit(0 if all(res[g.upper()]["pass"] for g in which) else 1)


if __name__ == "__main__":
    main()
