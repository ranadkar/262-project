"""KV7 statistics (copied from KV6 scripts/stats.py, sha256 in configs/provenance_step6.json). KV6: ``wilson``, ``paired_boot`` and ``_claim`` are copied VERBATIM from KV5
(`Experiments/KV5_fastforward_ablation/scripts/analysis.py`, which has them from KV4); only the
default seed is KV6's (REQUEST §4: B = 5000, seed 20261123).
"""

from __future__ import annotations

import math

import numpy as np

B_DEFAULT, SEED = 5000, 20261124  # KV7 REQUEST §4 (the only change from KV6)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def paired_boot(vectors: dict[str, dict], stat, B: int = B_DEFAULT, seed: int = SEED) -> dict:
    """Cluster (episode) bootstrap of ``stat`` over per-episode 0/1 vectors, resampling the
    episodes common to every vector jointly. ``stat`` maps {name: mean} to a number."""
    common = sorted(set.intersection(*(set(v) for v in vectors.values())))
    names = list(vectors)
    X = np.array([[vectors[nm][e] for nm in names] for e in common], dtype=float)
    est = float(stat(dict(zip(names, X.mean(0)))))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(common), size=(B, len(common)))
    means = X[idx].mean(1)
    boots = np.array([stat(dict(zip(names, m))) for m in means])
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"est": est, "lo": float(lo), "hi": float(hi), "n": len(common)}


def _claim(ci: dict) -> dict:
    ci["claim"] = bool(ci["lo"] > 0 or ci["hi"] < 0)
    return ci
