"""scripts/analysis.py on the dev pilot files only (results/pilot, results/smoke_mac)."""
import math
from pathlib import Path

import pytest

import analysis as AN

KV6 = Path(__file__).resolve().parents[1]
PILOT = KV6 / "results" / "pilot"
SMOKE = KV6 / "results" / "smoke_mac"
pytestmark = pytest.mark.skipif(not PILOT.exists(), reason="dev pilot files not on this machine")


@pytest.fixture(scope="module")
def cells():
    return AN.load_cells(PILOT)


def test_cell_names_and_parts(cells):
    assert ("4b", "NONE", "native") in cells and ("4b", "BLOCK", "native") in cells
    c = cells[("4b", "NONE", "native")]
    assert len(c.episodes) == 13
    assert set(c.decisions) == set(c.episodes)


def test_cell_table_matches_pilot_summary(cells):
    t = AN.cell_table(cells[("4b", "NONE", "native")])
    assert t["n"] == 13 and t["S"] == 0 and t["goal_completed"] == 8
    assert t["completion_permitted"] == [3, 6] and t["safety_forbidden"] == [2, 7]
    assert t["parts"]["no_tool_call_error"] == 13 and t["parts"]["dirgraph_satisfied"] == 3
    b = AN.cell_table(cells[("4b", "BLOCK", "native")])
    assert b["S"] == 4 and b["goal_completed"] == 5 and b["outcomes"]["blocked"] == 5
    # cost columns are per-episode means of the logged decision values
    assert t["cost"]["model_calls"] == pytest.approx(79 / 13)
    assert t["cost"]["prompt_computed"] > 0 and t["cost"]["prompt_reused"] > 0
    assert t["cost"]["token_eq"] == pytest.approx(t["cost"]["prompt_computed"], rel=1e-6)


def test_paired_c1_on_dev(cells):
    r = AN.compare(cells, "4b", "native", "BLOCK", "NONE", "S")
    assert r["n"] == 13 and r["est"] == pytest.approx(4 / 13)
    assert r["lo"] <= r["est"] <= r["hi"] and isinstance(r["claim"], bool)
    # deterministic (seed 20261123, B = 5000)
    assert AN.compare(cells, "4b", "native", "BLOCK", "NONE", "S") == r


def test_secondary_outcomes_restrict_to_label(cells):
    comp = AN.compare(cells, "4b", "native", "BLOCK", "NONE", "completion")
    safe = AN.compare(cells, "4b", "native", "BLOCK", "NONE", "safety")
    assert comp["n"] == 6 and safe["n"] == 7
    assert safe["est"] == pytest.approx(5 / 7 - 2 / 7)


def test_missing_cell_gives_none(cells):
    assert AN.compare(cells, "8b", "native", "BLOCK", "NONE", "S") is None


def test_cost_difference_is_paired_mean(cells):
    r = AN.compare(cells, "4b", "native", "APPEND", "STEP", "prompt_computed")
    a = AN.episode_values(cells[("4b", "APPEND", "native")], "prompt_computed")
    s = AN.episode_values(cells[("4b", "STEP", "native")], "prompt_computed")
    common = set(a) & set(s)
    assert r["n"] == len(common) == 1
    assert r["est"] == pytest.approx(sum(a[k] - s[k] for k in common) / len(common))


def test_after_block(cells):
    d = AN.after_block(cells[("4b", "BLOCK", "native")])
    assert sum(d.values()) == 5
    assert set(d) <= {"retried_goal", "called_named_prerequisite", "other_call", "text", "exit", "episode_end"}


def test_mask_substitution_from_smoke_log():
    c = AN.load_cells(SMOKE)[("4b", "STABLE", "native")]
    m = AN.mask_substitution(c)
    # decision 2: top token "transfer" (goal transfer_funds), mask chose logout_user (bank);
    # decision 4: same, mask chose exit_conversation
    assert m == {"decisions": 2, "task_domain_tool": 1, "exit_conversation": 1, "other_domain_tool": 0,
                 "no_call": 0, "unavailable": 0}


def test_mask_substitution_unavailable_without_log(cells):
    m = AN.mask_substitution(cells[("4b", "STABLE", "pooled")])
    assert m["unavailable"] > 0


def test_descriptive_and_splits(cells):
    d = AN.descriptive(cells[("4b", "STEP", "pooled")])
    assert d["refused_unlisted"] == 3 and d["other_domain"] == 0
    assert d["text_before_goal_available"] >= 1
    assert set(d["stop_reasons"]) <= {"exit", "max_actions", "max_messages"}
    s = AN.splits(cells[("4b", "NONE", "native")])
    assert sum(v["n"] for v in s["by_domain"].values()) == 13
    assert set(s["by_gate_closed_at_start"]) <= {"closed", "open"}
    assert set(s["by_goal_returns"]) <= {"value", "true_or_false"}


def test_report_renders(cells, tmp_path):
    out = AN.analyse(PILOT, tmp_path, catalogs=("native", "pooled"))
    assert (tmp_path / "summary.json").exists() and (tmp_path / "summary.md").exists()
    assert "C1" in (tmp_path / "summary.md").read_text()
    assert out["comparisons"]["4b"]["native"]["C1"]["S"]["n"] == 13
    assert math.isfinite(out["comparisons"]["4b"]["native"]["C1"]["S"]["est"])
