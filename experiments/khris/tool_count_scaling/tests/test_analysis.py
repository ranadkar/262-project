"""KV4 analysis core (REQUEST §5) on synthetic per-episode outcomes."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from analysis import check_same_device, cost_crossover, decompose, nstar, paired_boot, wilson  # noqa: E402

EPS = [("d", f"k{i}") for i in range(60)]


def vec(ones):
    return {e: int(i < ones) for i, e in enumerate(EPS)}


def test_decompose_point_estimates():
    a, b, c, d = vec(47), vec(50), vec(55), vec(60)  # STEP, STEP_M, FULLINV, STABLE
    r = decompose(a, b, c, d, B=200, seed=1)
    assert r["I"]["est"] == pytest.approx(((55 - 47) + (60 - 50)) / 2 / 60)
    assert r["M"]["est"] == pytest.approx(((50 - 47) + (60 - 55)) / 2 / 60)
    assert r["X"]["est"] == pytest.approx(((60 - 55) - (50 - 47)) / 60)
    assert r["n"] == 60


def test_bootstrap_deterministic_and_paired():
    a, d = vec(30), vec(45)
    r1 = paired_boot({"a": a, "d": d}, lambda v: v["d"] - v["a"], B=500, seed=20261101)
    r2 = paired_boot({"a": a, "d": d}, lambda v: v["d"] - v["a"], B=500, seed=20261101)
    assert r1 == r2 and r1["lo"] > 0
    same = paired_boot({"a": a, "d": dict(a)}, lambda v: v["d"] - v["a"], B=500, seed=1)
    assert same["lo"] == same["hi"] == 0


def test_bootstrap_uses_common_episodes_only():
    a = vec(30)
    d = {e: v for e, v in vec(45).items() if e[1] != "k0"}
    assert paired_boot({"a": a, "d": d}, lambda v: v["d"] - v["a"], B=50, seed=1)["n"] == 59


def test_nstar_monotone():
    ci = {"native": (0.1, 0.3), 25: (0.05, 0.2), 50: (-0.05, 0.1), 100: (-0.2, -0.05), 200: (-0.4, -0.2)}
    assert nstar(ci) == {"loss": 100, "tie": 50}


def test_nstar_non_monotone_and_none():
    ci = {"native": (0.1, 0.3), 25: (-0.1, 0.1), 50: (0.02, 0.2), 100: (0.01, 0.1)}
    assert nstar(ci) == {"loss": "> 100", "tie": 25}
    assert nstar({"native": (0.1, 0.3), 25: (0.2, 0.3)}) == {"loss": "> 25", "tie": "> 25"}


def test_cost_crossover():
    assert cost_crossover({"native": 0.4, 25: 0.5, 50: 0.9, 100: 1.6}, step_latency=0.8) == 50
    assert cost_crossover({"native": 0.4, 25: 0.5}, step_latency=0.8) == "> 25"


def test_mixed_devices_raise():
    with pytest.raises(ValueError):
        check_same_device({"a": "cuda", "b": "mps"})
    check_same_device({"a": "cuda", "b": "cuda"})


# ---- main: summary.json / tables.md from cell files ------------------------------------

import json  # noqa: E402

from analysis import build_summary, cell_stats, latency_stats, render_tables  # noqa: E402


def dec(n_prompt, lcp_prompt=0, calls=(("T1",),), parse_error=False, unknown=(), overridden=()):
    return {"n_prompt": n_prompt, "lcp_prompt": lcp_prompt, "calls": [{"name": c[0], "args": {}} for c in calls],
            "parse_error": parse_error, "unknown_called": list(unknown), "overridden": [list(o) for o in overridden],
            "masked_steps": len(overridden)}


def rec(cell, key, ok, decisions, submitted=True, blocked=None, unknown=(), device=None, domain="d"):
    parts = cell.split("_")
    return {"domain": domain, "key": key, "cell": cell, "model": parts[0], "cond": "_".join(parts[1:-3]),
            "n": parts[-3], "arm": parts[-2], "machine": {"device": device or parts[-1]},
            "ok": ok, "submitted": submitted, "model_calls": len(decisions),
            "blocked": sum((blocked or {}).values()),
            "blocked_reasons": blocked or {"unknown": 0, "stage": 0, "contract": 0},
            "unknown_called": list(unknown), "audit": {"proc_clean": True}, "decisions": decisions}


def test_cell_stats_metrics():
    rs = [
        rec("8b_FULLINV_native_far_cuda", "k0", True, [dec(100), dec(120, 100), dec(130, 120, unknown=["X"])],
            blocked={"unknown": 1, "stage": 0, "contract": 0}, unknown=["X"]),
        rec("8b_FULLINV_native_far_cuda", "k1", False, [dec(100), dec(110, 100, calls=(), parse_error=True)],
            submitted=False),
    ]
    s = cell_stats(rs)
    assert s["n"] == 2 and s["ok"] == 1
    assert s["wilson"] == pytest.approx(wilson(1, 2))
    # after the first call: 3 decisions, valid = k0#1 only (k0#2 names a distractor, k1#1 parse error)
    assert s["valid_call_rate"] == pytest.approx(1 / 3)
    assert s["blocked_reasons"] == {"unknown": 1, "stage": 0, "contract": 0}
    assert s["unknown_calls"] == 1
    assert s["never_submit"] == 1 and s["wrong_submit"] == 0
    # stable list (FULLINV): prompt minus LCP; first decisions full
    assert s["tokeq_per_decision"] == pytest.approx((100 + 20 + 10 + 100 + 10) / 5)
    assert s["tokeq_per_episode"] == pytest.approx((130 + 110) / 2)


def test_cell_stats_step_list_counts_full_prompt_and_overrides():
    rs = [rec("8b_STEP_M_native_na_cuda", "k0", True, [dec(100), dec(120, 100, overridden=[(3, "Del")])])]
    s = cell_stats(rs)
    assert s["tokeq_per_decision"] == pytest.approx(110)
    assert s["mask_overrides"] == 1


def _write(cells_dir, cell, oks, device=None):
    with open(cells_dir / f"{cell}.jsonl", "w") as fh:
        for i, ok in enumerate(oks):
            fh.write(json.dumps(rec(cell, f"k{i}", bool(ok), [dec(50)], device=device)) + "\n")


def _results(tmp_path):
    cells = tmp_path / "cells"
    cells.mkdir()
    ones = lambda k: [1] * k + [0] * (20 - k)  # noqa: E731
    _write(cells, "8b_STEP_native_na_cuda", ones(10))
    _write(cells, "8b_STEP_M_native_na_cuda", ones(12))
    _write(cells, "8b_FULLINV_native_far_cuda", ones(11))
    _write(cells, "8b_STABLE_native_far_cuda", ones(20))
    _write(cells, "8b_STABLE_25_far_cuda", ones(15))
    _write(cells, "g2_4b_STABLE", ones(5))  # gate file, not a cell
    return tmp_path


def test_build_summary_q1_q2(tmp_path):
    s = build_summary(_results(tmp_path), kv2_results=tmp_path / "nokv2", B=200)
    q1 = s["q1"]["8b"]
    assert q1["I"]["est"] == pytest.approx(((11 - 10) + (20 - 12)) / 2 / 20)
    assert q1["M"]["est"] == pytest.approx(((12 - 10) + (20 - 11)) / 2 / 20)
    assert s["q1"]["4b"]["status"].startswith("n/a")
    q2 = s["q2"]["8b"]["far"]
    assert q2["diff"]["native"]["est"] == pytest.approx((20 - 12) / 20)
    assert q2["diff"]["50"] == "n/a (n=0)"
    assert set(q2["nstar"]) == {"loss", "tie"}
    assert q2["nstar_cost"] == "n/a (no latency)"
    assert "g2_4b_STABLE" not in s["cells"]
    md = render_tables(s)
    assert "8b_STABLE_25_far_cuda" in md and "n/a (n=0)" in md


def test_q1_mixed_devices_raise(tmp_path):
    r = _results(tmp_path)
    _write(r / "cells", "8b_STEP_M_native_na_cuda", [1] * 12 + [0] * 8, device="mps")
    with pytest.raises(ValueError):
        build_summary(r, kv2_results=tmp_path / "nokv2", B=50)


def test_q1_4b_uses_kv2_mac_cells(tmp_path):
    r = _results(tmp_path)
    _write(r / "cells", "4b_STEP_M_native_na_mps", [1] * 12 + [0] * 8)
    _write(r / "cells", "4b_FULLINV_native_far_mps", [1] * 11 + [0] * 9)
    kv2 = tmp_path / "kv2"
    kv2.mkdir()
    for name, k in (("phaseA_episodes.jsonl", 10), ("phaseC_STABLE.jsonl", 20)):
        with open(kv2 / name, "w") as fh:
            for i in range(20):
                fh.write(json.dumps({"domain": "d", "key": f"k{i}", "ok": i < k, "submitted": True}) + "\n")
    s = build_summary(r, kv2_results=kv2, B=50)
    assert s["q1"]["4b"]["I"]["est"] == pytest.approx(((11 - 10) + (20 - 12)) / 2 / 20)
    assert s["cells"]["4b_STABLE_native_far_mps"]["source"] == "KV2 phaseC_STABLE.jsonl"


def test_latency_warm_mean(tmp_path):
    p = tmp_path / "latency_8b_c1.jsonl"
    rows = [{"meta": True}] + [
        {"cell": "C", "domain": d, "key": "k", "i": i, "wave_s": t}
        for d, ts in (("a", [5.0, 1.0, 1.0]), ("b", [4.0, 2.0])) for i, t in enumerate(ts)]
    p.write_text("".join(json.dumps(x) + "\n" for x in rows))
    lat = latency_stats(p)["C"]
    assert lat["mean"] == pytest.approx(13 / 5)
    assert lat["warm_mean"] == pytest.approx(4 / 3)  # first request of each domain dropped


def test_cell_stats_kv2_records_without_cell_field():
    rs = [{"domain": "d", "key": "k0", "ok": True, "submitted": True, "model_calls": 2,
           "decisions": [{"n_prompt": 100, "calls": [{"name": "T"}], "parse_error": False},
                         {"n_prompt": 120, "calls": [{"name": "T"}], "parse_error": False}]}]
    s = cell_stats(rs, cell="4b_STEP_native_na_mps")
    assert s["tokeq_per_decision"] == pytest.approx(110) and s["valid_call_rate"] == 1.0


def test_cell_stats_uses_kv2_recorded_cost():
    rs = [{"domain": "d", "key": "k0", "ok": True, "submitted": True, "model_calls": 2,
           "decisions": [{"n_prompt": 3000, "cost": 3000, "calls": [{"name": "T"}], "parse_error": False},
                         {"n_prompt": 3100, "cost": 100, "calls": [{"name": "T"}], "parse_error": False}]}]
    assert cell_stats(rs, cell="4b_STABLE_native_far_mps")["tokeq_per_decision"] == pytest.approx(1550)


def test_cell_stats_kv2_blocked_without_reasons():
    rs = [{"domain": "d", "key": "k0", "ok": True, "submitted": True, "blocked": 3}]
    s = cell_stats(rs, cell="4b_STABLE_native_far_mps")
    assert s["blocked"] == 3 and s["blocked_reasons"] is None


def test_cell_stats_unrecorded_fields_are_none():
    rs = [{"domain": "d", "key": "k0", "ok": True, "submitted": True, "model_calls": 1,
           "decisions": [{"n_prompt": 100, "calls": [{"name": "T"}], "parse_error": False}]}]
    s = cell_stats(rs, cell="4b_STABLE_native_far_mps")
    assert s["mask_overrides"] is None and s["distractor_attempts"] is None


def test_cell_stats_splits_distractors_from_invented_names():
    # review 2026-11-03: unknown_called mixes distractors (in the shown inventory) and invented names
    rs = [rec("4b_FULLINV_50_near_cuda", "k0", False, [dec(100, unknown=["Revoke"]), dec(110, 100, unknown=["made_up"])],
              domain="a"),
          rec("4b_FULLINV_50_near_cuda", "k1", False, [dec(100, unknown=["Revoke"])], domain="b")]
    s = cell_stats(rs, shown={"a": {"Real", "Revoke"}, "b": {"Real"}})
    assert s["distractor_attempts"] == 1   # only domain a showed "Revoke"
    assert s["invented_calls"] == 2


def test_cell_stats_without_inventory_cannot_split():
    rs = [rec("4b_FULLINV_50_near_cuda", "k0", False, [dec(100, unknown=["X"])])]
    s = cell_stats(rs)
    assert s["unknown_calls"] == 1 and s["distractor_attempts"] is None and s["invented_calls"] is None


def test_shown_names_step_list_is_native(tmp_path):
    from analysis import shown_names
    inv = {"d": {"native": {"names": ["A", "submit"]}, "50": {"names": ["A", "Z", "submit"]}}}
    assert shown_names("4b_STEP_M_native_na_cuda", {"far": inv}) == {"d": {"A", "submit"}}
    assert shown_names("4b_STABLE_50_far_cuda", {"far": inv}) == {"d": {"A", "Z", "submit"}}
    assert shown_names("4b_STABLE_50_near_cuda", {"far": inv}) is None  # near inventory not loaded
