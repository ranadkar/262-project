"""Ratio-of-sums bootstrap over episodes (REQUEST §2, §3). Percentile 95% intervals."""
from __future__ import annotations

import numpy as np


def _ratio(num, den):
    s = den.sum(axis=-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = num.sum(axis=-1) / s
    return r


def ratio_ci(num, den, B=5000, seed=20261207):
    """Point = Σnum/Σden; interval = percentile bootstrap over the units (rows), resampled with
    replacement. Resamples whose Σden is 0 are dropped."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    est = float(num.sum() / den.sum()) if den.sum() else float("nan")
    n = len(num)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    r = _ratio(num[idx], den[idx])
    r = r[np.isfinite(r)]
    lo, hi = (np.percentile(r, [2.5, 97.5]) if len(r) else (float("nan"), float("nan")))
    return est, float(lo), float(hi)


def paired_diff_ci(num_a, den_a, num_b, den_b, B=5000, seed=20261207):
    """(Σa_num/Σa_den) − (Σb_num/Σb_den), units aligned by position (paired by task); the same
    resampled units are used for both arms."""
    na, da, nb, db = (np.asarray(x, float) for x in (num_a, den_a, num_b, den_b))
    est = float(na.sum() / da.sum() - nb.sum() / db.sum())
    n = len(na)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    d = _ratio(na[idx], da[idx]) - _ratio(nb[idx], db[idx])
    d = d[np.isfinite(d)]
    lo, hi = np.percentile(d, [2.5, 97.5])
    return est, float(lo), float(hi)
