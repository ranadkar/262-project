"""Write the grid files (REQUEST.md §4.3). Deterministic; rerun to regenerate.

    python -I -B scripts/make_grids.py

Families
  main    N = 32, rules and trace drawn once with K_ref = 256 rules and T_max = 256 calls; every
          (K, T) point uses the first K rules and the first T calls (the trace is admissible under
          all 256 rules, hence under every prefix), so the K and T sweeps change one factor only.
  nsweep  one rule list (K_ref = 16) and one trace (T_max = 16) per N.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 1
KS = [1, 2, 4, 8, 16, 32, 64, 128, 256]
TS = [0, 1, 2, 4, 8, 16, 32, 64, 128, 256]
NS = [8, 16, 32, 64, 128, 256]
BASE = {"N": 32, "K": 16, "T": 16}
GRID_K = [1, 4, 16, 64, 256]
GRID_T = [0, 4, 16, 64, 256]


def main_pt(k, t, **kw):
    return {"family": "main", "N": 32, "K": k, "T": t, "K_ref": 256, "T_max": 256, **kw}


def n_pt(n, **kw):
    return {"family": "nsweep", "N": n, "K": 16, "T": 16, "K_ref": 16, "T_max": 16, **kw}


ALL4 = ["AC", "AC_LTL", "CA_G", "CA_L"]
SEEDS = [1, 2, 3]
ORDER_SEED = 20261207
MS = [1, 2, 4, 8, 16]
KEXT = [256, 512, 1024]


def full():
    """Approved design (REQUEST.md §12, 2026-12-07)."""
    pts: dict = {}

    def add(key, base, axis, variants):
        if key not in pts:
            pts[key] = {**base, "axes": [], "variants": []}
        if axis not in pts[key]["axes"]:
            pts[key]["axes"].append(axis)
        pts[key]["variants"] = sorted(set(pts[key]["variants"]) | set(variants))

    mix = ["PREC", "ATMOST", "OBL"]
    for s in SEEDS:
        for k in KS:  # mixed K sweep (AC_C: cache-on column)
            add(("main", s, "MIX", None, 32, k, 16), {**main_pt(k, 16), "seed": s, "mix": mix, "m": None},
                "K", ALL4 + ["AC_C"])
        for t in TS:
            add(("main", s, "MIX", None, 32, 16, t), {**main_pt(16, t), "seed": s, "mix": mix, "m": None},
                "T", ALL4 + ["AC_C"])
        for n in NS:
            add(("nsweep", s, "MIX", None, n, 16, 16), {**n_pt(n), "seed": s, "mix": mix, "m": None},
                "N", ALL4 + ["AC_C"])
        for tpl in ("PREC", "ATMOST", "OBL"):
            for k in KS:
                add(("tpl", s, tpl, None, 32, k, 16),
                    {"family": "tpl", "N": 32, "K": k, "T": 16, "K_ref": 256, "T_max": 16, "seed": s,
                     "mix": [tpl], "m": None}, f"K_{tpl}", ALL4)
        for m in MS:
            add(("precm", s, "PRECM", m, 32, 16, 16),
                {"family": "precm", "N": 32, "K": 16, "T": 16, "K_ref": 16, "T_max": 16, "seed": s,
                 "mix": ["PRECM"], "m": m}, "m", ALL4)
        for k in KEXT:
            add(("kext", s, "MIX", None, 32, k, 16),
                {"family": "kext", "N": 32, "K": k, "T": 16, "K_ref": 1024, "T_max": 16, "seed": s,
                 "mix": mix, "m": None}, "K_ext", ["AC", "AC_LTL"])
    for k in GRID_K:  # K x T grid, seed 1 only
        for t in GRID_T:
            add(("main", 1, "MIX", None, 32, k, t), {**main_pt(k, t), "seed": 1, "mix": mix, "m": None},
                "KxT", ALL4)
    out = [pts[k] for k in sorted(pts, key=lambda x: tuple(str(v) for v in x))]
    return {"name": "full", "seed": 1, "order_seed": ORDER_SEED, "reps": 30, "warmup": 3, "base": BASE,
            "points": out}


def pilot():
    pts = [main_pt(1, 16), main_pt(16, 16), main_pt(256, 16), main_pt(16, 0), main_pt(16, 256),
           main_pt(64, 64), main_pt(256, 256, reps=5, warmup=1),
           n_pt(8), n_pt(256)]
    return {"name": "pilot", "seed": SEED, "reps": 10, "warmup": 2, "base": BASE, "points": pts,
            "note": "development data: sizes and run time only, not results"}


def g3():
    return {"name": "g3_base", "seed": SEED, "reps": 30, "warmup": 3, "base": BASE, "points": [main_pt(16, 16)]}


if __name__ == "__main__":
    for name, g in (("grid_full.json", full()), ("grid_pilot.json", pilot()), ("grid_g3.json", g3())):
        (ROOT / "configs" / name).write_text(json.dumps(g, indent=1))
        print(name, len(g["points"]), "points")
