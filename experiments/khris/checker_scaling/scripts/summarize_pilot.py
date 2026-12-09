"""Pilot summary (development data, not results): medians per variant / op / point, verdict
checks, and a run-time estimate for configs/grid_full.json.

Run-time estimate: per (variant, op), regress log(wall seconds per sample, build included) on
log K, log(T+1), log N over the pilot points, predict every full-grid point, multiply by
reps + warmup. A rough estimate, labelled as such.

    python -I -B scripts/summarize_pilot.py  ->  results/pilot/summary.txt
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

PILOT = common.RESULTS / "pilot"


def main():
    rows = []
    for f in sorted(PILOT.glob("*.jsonl")):
        rows += [json.loads(x) for x in open(f) if x.strip()]
    pts = [r for r in rows if r["op"] != "noise_floor" and "median_ns" in r]
    lines = ["RV1 pilot (development data; sizes and run time only, NOT results)", ""]
    nf = [r for r in rows if r["op"] == "noise_floor"]
    lines.append("noise floor (empty op) medians, ns: " + ", ".join(f"{r['variant']}/{r['when']} {r['median_ns']:.0f}"
                                                              for r in nf))
    bad = [r for r in pts if not r["verdict_ok"]]
    lines.append(f"timed points: {len(pts)}; points with a verdict different from the oracle: {len(bad)}")
    lines.append("")
    ops = ["setup", "session", "verify", "verify_blocked", "verify_cold", "admissible"]
    keys = sorted({(r["N"], r["K"], r["T"]) for r in pts}, key=lambda k: (k[0] != 32, k))
    for op in ops:
        sub = [r for r in pts if r["op"] == op]
        if not sub:
            continue
        lines.append(f"== {op}: median ms (p95 ms) ==")
        variants = sorted({r["variant"] for r in sub})
        lines.append(f"{'N':>4} {'K':>4} {'T':>4} " + " ".join(f"{v:>22s}" for v in variants))
        for k in keys:
            cells = []
            for v in variants:
                m = [r for r in sub if r["variant"] == v and (r["N"], r["K"], r["T"]) == k]
                cells.append(f"{m[0]['median_ns']/1e6:10.3f} ({m[0]['p95_ns']/1e6:9.3f})" if m else " " * 22)
            lines.append(f"{k[0]:4d} {k[1]:4d} {k[2]:4d} " + " ".join(cells))
        lines.append("")
    # residual diagnostics
    lines.append("== residual formula nodes at T (diagnostic) ==")
    for r in pts:
        if r["op"] == "verify" and "residual_nodes_at_T" in r:
            lines.append(f"  {r['variant']:6s} N={r['N']:3d} K={r['K']:3d} T={r['T']:3d}: {r['residual_nodes_at_T']}")
    lines.append("")
    # run-time estimate for the full grid
    full = json.loads((common.CONFIGS / "grid_full.json").read_text())
    reps = full["reps"] + full["warmup"]
    total = 0.0
    lines.append(f"== run-time ESTIMATE for grid_full.json ({len(full['points'])} points, {reps} samples each) ==")
    for v in sorted({r["variant"] for r in pts}):
        vt = 0.0
        for op in ops:
            sub = [r for r in pts if r["variant"] == v and r["op"] == op]
            if len(sub) < 3:
                continue
            X = np.array([[1, np.log(r["K"]), np.log(r["T"] + 1), np.log(r["N"])] for r in sub])
            y = np.array([np.log(r["wall_s"] / (r["n"] + r["warmup"] + ("residual_nodes_at_T" in r))) for r in sub])
            beta, *_ = np.linalg.lstsq(X, y, rcond=None)
            est = sum(float(np.exp(np.array([1, np.log(p["K"]), np.log(p["T"] + 1), np.log(p["N"])]) @ beta)) * reps
                      for p in full["points"])
            vt += est
            lines.append(f"  {v:6s} {op:14s} ~{est/60:7.1f} min")
        lines.append(f"  {v:6s} total          ~{vt/3600:7.2f} h")
        total += vt
    lines.append(f"  ALL variants   ~{total/3600:.2f} h (sequential)")
    out = "\n".join(lines)
    (PILOT / "summary.txt").write_text(out + "\n")
    print(out)


if __name__ == "__main__":
    main()
