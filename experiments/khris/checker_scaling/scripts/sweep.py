"""Part B runner: time one checker variant over the points of a grid file (REQUEST.md §4-§5, §12).

    python -I -B scripts/sweep.py --grid configs/<grid>.json --variant AC --out results/<dir>/AC.jsonl

One JSONL row per (point, op). Each row carries all samples, the summary statistics, whether
every timed call returned the oracle's verdict, the reduced-repetition flag, and diagnostics.
The process records the harness noise floor and the load average at start and end (rows with
op "noise_floor"). Points run grouped by seed (ascending), in an order shuffled within each seed
with random.Random(f"{order_seed}|{variant}|{seed}"); the position is stored as "order".

Point fields: family, N, K, T, K_ref, T_max, seed, mix (template list), m (PRECM size or null),
variants (which variants time this point), axes (curve families it belongs to). Rule list =
generator.rules(N, K_ref, seed, mix) or generator.rules_precm(N, K_ref, m, seed); trace =
generator.trace(rules, tools, T_max, seed); the point uses the first K rules and T calls.
"""
from __future__ import annotations

import argparse
import functools
import json
import os
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import checkers as C  # noqa: E402
import generator as G  # noqa: E402
import oracle  # noqa: E402
import timing as TM  # noqa: E402

OPS_BY_VARIANT = {
    "AC": ["setup", "session", "verify", "verify_blocked", "admissible"],
    "AC_C": ["admissible"],
    "AC_LTL": ["setup", "session", "verify", "verify_blocked", "admissible"],
    "CA_G": ["setup", "session", "verify", "verify_blocked", "verify_cold", "admissible"],
    "CA_L": ["setup", "session", "verify", "verify_blocked", "admissible"],
}


@functools.lru_cache(maxsize=None)
def family(n: int, k_ref: int, t_max: int, seed: int, mix: tuple, m):
    ts = G.tools(n)
    rs = G.rules_precm(n, k_ref, m, seed) if m else G.rules(n, k_ref, seed, mix=mix)
    tr = G.trace(rs, ts, t_max, seed)
    return ts, rs, tr


def lib_name(pt: dict) -> str:
    tag = f"m{pt['m']}" if pt.get("m") else "-".join(pt.get("mix", G.MIX))
    return f"{tag}_N{pt['N']}_K{pt['K']}_Kref{pt['K_ref']}_s{pt['seed']}"


def run_point(ck, grid: dict, pt: dict, ops: list[str], libdir: Path):
    n, k, t, seed = pt["N"], pt["K"], pt["T"], pt["seed"]
    mix = tuple(pt.get("mix", G.MIX))
    ts, rs_all, tr = family(n, pt["K_ref"], pt["T_max"], seed, mix, pt.get("m"))
    rs = rs_all[:k]
    prefix, nxt = tr[:t], tr[t]
    blk = G.blocked_proposal(rs, ts, prefix)
    wd = libdir / lib_name(pt)
    if not (wd / "contragent.yaml").exists():
        wd.mkdir(parents=True, exist_ok=True)
        (wd / "contragent.yaml").write_text(G.render_contragent_yaml(rs))
        (wd / "acorn_rules.py").write_text(G.render_acorn_py(rs))
        (wd / "rules.json").write_text(json.dumps(rs))
    comp = ck.setup(rs, wd)
    want_adm = oracle.admissible(rs, prefix, ts)
    reps = pt.get("reps", grid["reps"])
    warm = pt.get("warmup", grid["warmup"])
    con = set(G.split(ts)[0])
    base = {"grid": grid["name"], "family": pt.get("family"), "axes": pt.get("axes", []),
            "mix": list(mix), "m": pt.get("m"), "N": n, "K": k, "T": t, "K_ref": pt["K_ref"],
            "T_max": pt["T_max"], "seed": seed, "order": pt.get("order"), "variant": ck.name,
            "n_contracts": ck.n_contracts(comp), "n_admissible_oracle": len(want_adm),
            "prefix_constrained_share": (sum(1 for c in prefix if c in con) / len(prefix)) if prefix else None}
    rows = []
    for op in ops:
        t0 = time.perf_counter()
        diag = {}
        if op == "setup":
            samples, res, red = TM.measure_adaptive(lambda: None, lambda _: ck.setup(rs, wd), reps, warm)
            ok = all(ck.n_contracts(r) == k for r in res)
            comp = ck.setup(rs, wd)  # AC_C: a fresh cache for the ops that follow
        elif op == "session":
            samples, res, red = TM.measure_adaptive(lambda: comp, ck.session, reps, warm)
            ok = True
        elif op in ("verify", "verify_blocked", "verify_cold"):
            prop = nxt if op != "verify_blocked" else blk
            if prop is None:
                rows.append({**base, "op": op, "skipped": "no blocked proposal at this point"})
                continue
            want = prop in want_adm

            def prep(prop=prop, cold=(op == "verify_cold")):
                st = ck.build(comp, prefix)
                if cold:
                    ck.make_cold(st, nxt)
                return st

            samples, res, red = TM.measure_adaptive(prep, lambda st, prop=prop: ck.verify(st, prop), reps, warm)
            ok = all(r == want for r in res)
            diag["proposal"] = prop
            diag["expected"] = want
        elif op == "admissible":
            samples, res, red = TM.measure_adaptive(lambda: ck.build(comp, prefix),
                                                    lambda st: ck.admissible(st, ts), reps, warm)
            ok = all(r == want_adm for r in res)
            if hasattr(ck, "cache_stats"):
                diag["cache_stats_after"] = ck.cache_stats()
        else:
            raise ValueError(op)
        if hasattr(ck, "residual_nodes") and op in ("verify", "admissible"):
            diag["residual_nodes_at_T"] = ck.residual_nodes(ck.build(comp, prefix))
        rows.append({**base, "op": op, **TM.stats(samples), "reduced_reps": red, "verdict_ok": ok, **diag,
                     "wall_s": time.perf_counter() - t0, "samples_ns": samples})
    return rows


def ordered_points(grid: dict, variant: str) -> list[dict]:
    pts = []
    for i, p in enumerate(grid["points"]):
        if variant not in p.get("variants", OPS_BY_VARIANT):
            continue
        q = dict(p)
        q.setdefault("seed", grid["seed"])
        q["grid_index"] = i
        pts.append(q)
    out = []
    order_seed = grid.get("order_seed")
    for s in sorted({p["seed"] for p in pts}):
        grp = [p for p in pts if p["seed"] == s]
        if order_seed is not None:
            random.Random(f"{order_seed}|{variant}|{s}").shuffle(grp)
        out += grp
    for j, p in enumerate(out):
        p["order"] = j
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grid", required=True)
    ap.add_argument("--variant", required=True, choices=sorted(OPS_BY_VARIANT))
    ap.add_argument("--out", required=True)
    ap.add_argument("--ops", default=None, help="comma-separated subset of ops")
    a = ap.parse_args()
    common.use_rv1_vendor()
    common.check_vendor()
    grid = json.loads(Path(a.grid).read_text())
    ck = C.make(a.variant)
    ops = a.ops.split(",") if a.ops else OPS_BY_VARIANT[a.variant]
    ops = [o for o in ops if o in OPS_BY_VARIANT[a.variant]]
    pts = ordered_points(grid, a.variant)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    libdir = out.parent / "libs"
    t_start = time.time()
    with open(out, "w") as fh:
        def emit(r):
            fh.write(json.dumps(r) + "\n")
            fh.flush()

        nf = TM.noise_floor()
        emit({"grid": grid["name"], "variant": a.variant, "op": "noise_floor", "when": "start",
              **TM.stats(nf), "samples_ns": nf, "loadavg": os.getloadavg(), "machine": common.machine(),
              "clock": TM.clock_info(), "started_unix": t_start, "order_seed": grid.get("order_seed"),
              "point_order": [p["grid_index"] for p in pts]})
        for i, pt in enumerate(pts):
            for r in run_point(ck, grid, pt, ops, libdir):
                emit(r)
                if "median_ns" in r:
                    print(f"[{i+1}/{len(pts)}] {a.variant:6s} {r['family']} s{r['seed']} m={r['m']} "
                          f"{'-'.join(r['mix'])} N={r['N']} K={r['K']} T={r['T']} {r['op']:14s} "
                          f"median {r['median_ns']/1e6:10.4f} ms  n={r['n']}{' REDUCED' if r['reduced_reps'] else ''} "
                          f"ok={r['verdict_ok']}  ({r['wall_s']:.1f} s)", flush=True)
        nf = TM.noise_floor()
        emit({"grid": grid["name"], "variant": a.variant, "op": "noise_floor", "when": "end",
              **TM.stats(nf), "samples_ns": nf, "loadavg": os.getloadavg(), "elapsed_s": time.time() - t_start})


if __name__ == "__main__":
    main()
