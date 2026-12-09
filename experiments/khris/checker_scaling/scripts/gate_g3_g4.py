"""Gates G3 (repeatability) and G4 (noise floor), REQUEST.md §6.

G3  base point, every (variant, op), two separate processes: max/min of the medians <= 1.15.
G4  every process's empty-op median <= 1 us and its start/end values within 2x; every timed
    point whose median is below 10x its process's noise floor is listed as flagged.

    python -I -B scripts/gate_g3_g4.py  ->  results/gates/g3.json, g4.json
Reads results/gates/g3_run{1,2}/*.jsonl and, for G4, every results/pilot/*.jsonl too.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

TOL = 1.15
G = common.RESULTS / "gates"


def rows(path: Path):
    return [json.loads(x) for x in open(path) if x.strip()]


def main():
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="", help="g3_<tag>.json / g4_<tag>.json; dirs g3_<tag>_run1, _run2")
    ap.add_argument("--g4-dirs", nargs="*", default=None, help="result dirs whose processes G4 checks")
    a = ap.parse_args()
    pre = f"g3_{a.tag}_run" if a.tag else "g3_run"
    sfx = f"_{a.tag}" if a.tag else ""
    med = {}
    for run in (1, 2):
        for f in sorted((G / f"{pre}{run}").glob("*.jsonl")):
            for r in rows(f):
                if r["op"] != "noise_floor" and "median_ns" in r:
                    med.setdefault((r["variant"], r["op"]), {})[run] = r["median_ns"]
    g3 = []
    for (v, op), m in sorted(med.items()):
        if len(m) == 2:
            ratio = max(m.values()) / min(m.values())
            g3.append({"variant": v, "op": op, "median_run1_ms": m[1] / 1e6, "median_run2_ms": m[2] / 1e6,
                       "ratio": ratio, "ok": ratio <= TOL})
    g3_pass = bool(g3) and all(x["ok"] for x in g3)
    (G / f"g3{sfx}.json").write_text(json.dumps({"PASS": g3_pass, "tolerance": TOL, "rows": g3}, indent=1))
    print(f"G3 {'PASS' if g3_pass else 'FAIL'} (tolerance {TOL}):")
    for x in g3:
        print(f"  {x['variant']:6s} {x['op']:14s} {x['median_run1_ms']:10.4f} ms  {x['median_run2_ms']:10.4f} ms  "
              f"ratio {x['ratio']:.3f} {'ok' if x['ok'] else 'OVER'}")

    if a.g4_dirs is None:
        files = sorted(G.glob(f"{pre}*/*.jsonl")) + sorted((common.RESULTS / "pilot").glob("*.jsonl"))
    else:
        files = sorted(G.glob(f"{pre}*/*.jsonl"))
        for d in a.g4_dirs:
            files += sorted(Path(d).resolve().glob("*.jsonl"))
    procs, flagged = [], []
    for f in files:
        rs = rows(f)
        nf = {r["when"]: r["median_ns"] for r in rs if r["op"] == "noise_floor"}
        if not nf:
            continue
        floor = max(nf.values())
        ok = floor <= 1000 and max(nf.values()) <= 2 * min(nf.values())
        procs.append({"file": str(f.relative_to(common.ROOT)), "start_ns": nf.get("start"), "end_ns": nf.get("end"),
                      "ok": ok})
        for r in rs:
            if r["op"] != "noise_floor" and "median_ns" in r and r["median_ns"] < 10 * floor:
                flagged.append({"file": procs[-1]["file"], "variant": r["variant"], "op": r["op"], "N": r["N"],
                                "K": r["K"], "T": r["T"], "median_ns": r["median_ns"], "floor_ns": floor})
    g4_pass = bool(procs) and all(p["ok"] for p in procs)
    (G / f"g4{sfx}.json").write_text(json.dumps({"PASS": g4_pass, "processes": procs, "flagged": flagged}, indent=1))
    lo = min(min(p["start_ns"], p["end_ns"]) for p in procs)
    hi = max(max(p["start_ns"], p["end_ns"]) for p in procs)
    print(f"G4 {'PASS' if g4_pass else 'FAIL'}: {len(procs)} processes, noise floor {lo:.0f}-{hi:.0f} ns; "
          f"{len(flagged)} points below 10x floor")
    for x in flagged[:40]:
        print(f"  flagged {x['variant']} {x['op']} N={x['N']} K={x['K']} T={x['T']} {x['median_ns']:.0f} ns")
    if not (g3_pass and g4_pass):
        sys.exit(3)


if __name__ == "__main__":
    main()
