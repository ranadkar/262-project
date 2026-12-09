"""P1 integration tests: replay of logged episodes and oracle schedules through the vendored
ACORN (no LLM). Needs .runtime (venv + SOP-Bench) and the KV4/KV5 result files."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from common import SOPBENCH, cell_path, check_vendor, load_cells  # noqa: E402
from harness import domain_graph, load_domain, oracle_episode, replay_episode  # noqa: E402

pytestmark = pytest.mark.skipif(not SOPBENCH.exists(), reason="no .runtime/sopbench")

FFOFF = "4b_STABLE_native_far_mps_ffoff"
REF = "8b_STABLE_native_far_cuda"


def cell(cid):
    return next(c for c in load_cells() if c["id"] == cid)


def episode(cid, domain, key=None):
    for line in open(cell_path(cell(cid))):
        r = json.loads(line)
        if r["domain"] == domain and (key is None or r["key"] == key):
            return r
    raise KeyError((cid, domain, key))


def test_imports_come_from_this_folders_vendor():
    check_vendor()


def test_aircraft_graph_matches_the_adapters_own_description():
    g = domain_graph("aircraft_inspection")
    assert g.deps("ReportComponentIncident") == {"VerifyMechanicalComponents", "VerifyElectricalSystems"}
    assert g.deps("ReportCrossCheck") == {"ReportComponentIncident", "ReportComponentMismatch"}
    for t in ("VerifyAircraftClearance", "VerifyMechanicalComponents", "VerifyElectricalSystems",
              "ReportComponentMismatch", "CrossCheckSpecifications"):
        assert g.deps(t) == set()
    assert g.depth(list(g.tools)) == 3


def test_replay_reproduces_a_logged_episode():
    rec = episode(FFOFF, "aircraft_inspection", "a_00127")
    out = replay_episode(cell(FFOFF), rec)
    assert out["identity"]["ok"], out["identity"]["diffs"]
    assert [t["exposed"] for t in out["turns"]] == [d["tools"] for d in rec["decisions"]]


def test_first_turn_of_that_episode_is_a_parallel_safe_batch_of_three():
    rec = episode(FFOFF, "aircraft_inspection", "a_00127")
    turn = replay_episode(cell(FFOFF), rec)["turns"][0]
    assert [c["outcome"] for c in turn["calls"]] == ["executed"] * 3
    b = turn["batch"]
    assert b["approvable"] and b["order_free"] and b["data_independent"] and b["parallel_safe"]


def test_reversing_a_clean_order_free_batch_changes_nothing_downstream():
    rec = episode(FFOFF, "aircraft_inspection", "a_00127")
    out = replay_episode(cell(FFOFF), rec)
    assert out["reversed"]["reversed_turns"] >= 1
    assert out["reversed"]["first_divergence"] is None


def test_replay_classification_does_not_change_the_replay():
    rec = episode(FFOFF, "patient_intake")
    out = replay_episode(cell(FFOFF), rec)
    assert out["identity"]["ok"], out["identity"]["diffs"]
    assert out["identity"]["classify_pass_identical"]


def test_oracle_on_aircraft_needs_eight_calls_and_four_rounds():
    dom, pack = load_domain("aircraft_inspection")
    rec = episode(REF, "aircraft_inspection")
    ref = replay_episode(cell(REF), rec)["reference_calls"]
    seq = oracle_episode("aircraft_inspection", rec["key"], ref, "SEQ")
    par = oracle_episode("aircraft_inspection", rec["key"], ref, "PAR")
    assert seq["valid"] and par["valid"], (seq, par)
    assert seq["n"] == par["n"] == 8
    assert seq["rounds"] == 8
    assert par["rounds"] == 4
    assert par["data_depth"] == 4


def test_oracle_batches_survive_reversed_and_shuffled_execution():
    rec = episode(REF, "aircraft_inspection")
    ref = replay_episode(cell(REF), rec)["reference_calls"]
    for order in ("rev", "shuffle1", "shuffle2"):
        o = oracle_episode("aircraft_inspection", rec["key"], ref, "PAR", order=order)
        assert o["valid"] and o["rounds"] == 4, (order, o)


def test_customer_service_is_a_chain():
    rec = episode(REF, "customer_service")
    ref = replay_episode(cell(REF), rec)["reference_calls"]
    seq = oracle_episode("customer_service", rec["key"], ref, "SEQ")
    par = oracle_episode("customer_service", rec["key"], ref, "PAR")
    assert seq["valid"] and par["valid"], (seq, par)
    assert par["rounds"] <= seq["rounds"]
    assert par["rounds"] >= par["data_depth"]


FULLINV = "4b_FULLINV_native_far_mps"


def test_reversing_a_batch_that_needs_a_siblings_result_diverges_at_that_turn():
    # warehouse PO987654490, no mask: [validateBarcode, calculateQuantityVariance,
    # verifyWarehouseLocation] in one turn; the last two require the barcode result.
    rec = episode(FULLINV, "warehouse_package_inspection", "PO987654490")
    out = replay_episode(cell(FULLINV), rec)
    b = out["turns"][0]["batch"]
    assert b["clean"] and not b["approvable"] and not b["order_free"]
    assert out["reversed"]["first_divergence"] == 0
    assert out["reversed"]["attributed_turn"] == 0


def test_blocked_calls_keep_their_reasons_and_duplicates_are_flagged():
    stable = "4b_STABLE_native_far_cuda"
    blocked = [c for line in open(cell_path(cell(stable)))
               for t in replay_episode(cell(stable), json.loads(line))["turns"] for c in t["calls"]
               if c["outcome"] != "executed"]
    assert blocked and all(c["reasons"] for c in blocked)
    assert all(c["pos"] >= 2 and c["dup"] for c in blocked)
