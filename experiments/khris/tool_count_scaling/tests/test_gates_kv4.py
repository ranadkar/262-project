"""Gate comparison logic (PLAN Task 7, G2)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from gates_kv4 import compare_g2  # noqa: E402


def rec(key, texts, ok=True, n=(10, 20)):
    return {"domain": "d", "key": key, "ok": ok, "decisions": [{"text": t, "n_prompt": m} for t, m in zip(texts, n)]}


def test_g2_pass():
    r = compare_g2([rec("a", ["x", "y"])], [rec("a", ["x", "y"])])
    assert r["pass"] and r["episodes"] == 1 and r["diffs"] == []


def test_g2_text_diff_fails():
    r = compare_g2([rec("a", ["x", "z"])], [rec("a", ["x", "y"])])
    assert not r["pass"] and r["diffs"][0]["i"] == 1


def test_g2_outcome_and_length_diff_fail():
    assert not compare_g2([rec("a", ["x", "y"], ok=False)], [rec("a", ["x", "y"])])["pass"]
    assert not compare_g2([rec("a", ["x", "y"], n=(10, 21))], [rec("a", ["x", "y"])])["pass"]
    assert not compare_g2([rec("a", ["x"])], [rec("a", ["x", "y"])])["pass"]


def test_g2_missing_reference_fails():
    assert not compare_g2([rec("zz", ["x"])], [rec("a", ["x"])])["pass"]


def test_first_divergence():
    from gates_kv4 import first_divergence

    assert first_divergence([1, 2, 3], [1, 2, 3]) is None
    assert first_divergence([1, 2, 3], [1, 9, 3]) == 1
    assert first_divergence([1, 2], [1, 2, 5]) == 2


def test_g3_verdict():
    from gates_kv4 import compare_g3

    rows = [{"domain": "d", "key": "a", "i": 0, "div": None, "reuse_match": True},
            {"domain": "d", "key": "a", "i": 1, "div": 4, "reuse_match": True}]
    assert compare_g3(rows, {("d", "a", 1): 0.004})["pass"] is True
    assert compare_g3(rows, {("d", "a", 1): 0.02})["pass"] is False
    assert compare_g3(rows, {})["pass"] is False  # a divergence without a Mac margin fails
    rows[0]["reuse_match"] = False
    assert compare_g3(rows, {("d", "a", 1): 0.004})["pass"] is False
