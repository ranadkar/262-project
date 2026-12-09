import math

import numpy as np

import stats


def test_ratio_ci_point_is_ratio_of_sums():
    est, lo, hi = stats.ratio_ci([1, 2, 3], [2, 2, 4], B=500, seed=3)
    assert math.isclose(est, 6 / 8)
    assert lo <= est <= hi


def test_ratio_ci_constant_ratio_has_zero_width():
    est, lo, hi = stats.ratio_ci([1, 2, 3], [2, 4, 6], B=500, seed=3)
    assert math.isclose(est, 0.5) and math.isclose(lo, 0.5) and math.isclose(hi, 0.5)


def test_ratio_ci_is_seeded():
    a = stats.ratio_ci(np.arange(1, 20), np.arange(2, 21) ** 1.1, B=300, seed=7)
    b = stats.ratio_ci(np.arange(1, 20), np.arange(2, 21) ** 1.1, B=300, seed=7)
    assert a == b


def test_paired_diff_uses_same_resample_for_both_arms():
    # arm A share 0.5 in every episode, arm B 0.25: difference exactly 0.25 in every resample
    na, da = [1, 2, 3], [2, 4, 6]
    nb, db = [1, 1, 2], [4, 4, 8]
    est, lo, hi = stats.paired_diff_ci(na, da, nb, db, B=400, seed=1)
    assert math.isclose(est, 0.25) and math.isclose(lo, 0.25) and math.isclose(hi, 0.25)


def test_ratio_ci_zero_denominator_resample_is_nan_safe():
    est, lo, hi = stats.ratio_ci([0, 1], [0, 2], B=200, seed=1)
    assert math.isclose(est, 0.5)
    assert not math.isnan(lo) and not math.isnan(hi)
