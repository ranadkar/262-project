import copy
import json
import sys
from pathlib import Path

import acorn
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from exposure import Exposure, skeleton, stable
import run


@pytest.fixture
def sample():
    pack = run.load_pack(run.PACK_DIR)
    return pack, pack.rows[0]


def test_typed_name_approximation_preserves_identity_and_structure(sample):
    pack, row = sample
    agent = run.domain.build_agent(None, pack, {}, condition="mask", row=row, flow_profile="free")
    original = agent.registry.schemas()
    before = stable(original)
    thin = [skeleton(t) for t in original]
    assert [t["name"] for t in thin] == [t["name"] for t in original]
    for a, b in zip(original, thin):
        assert set(a["parameters"]["properties"]) == set(b["parameters"]["properties"])
        assert set(a["parameters"]["required"]) == set(b["parameters"]["required"])
        assert "description" not in stable(b["parameters"])
        assert "pattern" not in stable(b["parameters"])
        assert "enum" not in stable(b["parameters"])
    ubo = next(t for t in thin if t["name"] == "verifyUBO")
    assert ubo["parameters"]["properties"]["ubo_list"]["type"] == "array"
    assert "ownership" in ubo["parameters"]["properties"]["ubo_list"]["items"]["properties"]
    assert stable(original) == before


def test_adaptive_hysteresis_without_task_outcomes():
    simple = [{"name": "read", "description": "Read", "parameters": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}}]
    complex_tool = copy.deepcopy(simple)
    complex_tool[0]["parameters"]["properties"]["nested"] = {"type": "array", "items": {"type": "object"}}
    p = Exposure("adaptive")
    assert p.choose(simple, "s0", 0)[1]["exposure_mode"] == "names"
    d = p.choose(complex_tool, "s1", 0)[1]
    assert d["exposure_switched"] and "nested_or_array_arguments" in d["decision_reasons"]
    assert p.choose(simple, "s2", 0)[1]["exposure_mode"] == "full"
    d = p.choose(simple, "s3", 0)[1]
    assert d["exposure_mode"] == "names" and d["exposure_switched"]
    assert p.choose(simple, "s4", 1)[1]["exposure_mode"] == "full"


def test_native_verification_blocks_premature_tool(sample):
    pack, row = sample
    class Dummy:
        records = []
    agent, ctl, sink, world = run.build(pack, row, Dummy())
    outcome = ctl.execute(("verifyBankAccount", {"business_id": row["business_id"]}))
    assert not outcome.executed
    assert world["trace"] == []
    assert not world["attempts"][-1]["allowed"]
    assert run.prefix_violations([], "verifyBankAccount", {})
    assert ctl.route().kind is acorn.StepKind.NEURAL_CHOICE


def test_arguments_are_rejected_without_correction(sample):
    pack, row = sample
    class Dummy:
        records = []
    agent, ctl, sink, world = run.build(pack, row, Dummy())
    out = ctl.execute(("getBusinessProfile", {"business_id": "biz_999999"}))
    assert out.executed and not out.result.ok
    assert world["argument_failures"][0]["args"] == {"business_id": "biz_999999"}
    assert world["trace"][0]["output"] is None
    assert not ctl.facts.truthy("profile_fetched")


def test_official_bank_value_checks_are_preserved(sample):
    pack, row = sample
    class Dummy:
        records = []
    agent, ctl, sink, world = run.build(pack, row, Dummy())
    assert ctl.execute(("getBankData", {"business_id": row["business_id"]})).result.ok
    args = {"business_id": row["business_id"],
            "bank_account_number": str(ctl.facts.value("bank_account_number")) + "9",
            "banking_institution": ctl.facts.value("banking_institution"),
            "bank_account_type": ctl.facts.value("bank_account_type")}
    out = ctl.execute(("verifyBankAccount", args))
    assert out.executed and not out.result.ok
    assert world["argument_failures"][-1].get("source") == "official_tool"
    assert world["argument_failures"][-1]["args"] == args
    assert not ctl.facts.truthy("bank_checked")


def test_official_grader_uses_real_label_and_rejects_wrong(sample):
    pack, row = sample
    expected = {"escalation_status": row["escalation_status"]}
    assert run.GRADER.compare_decisions(dict(expected), expected)
    assert not run.GRADER.compare_decisions({"escalation_status": "definitely_not_a_valid_verdict"}, expected)


def test_sampling_is_fixed_and_disjoint(sample):
    pack, row = sample
    s = run.selections(pack)
    assert len(s["primary_task_ids"]) == len(set(s["primary_task_ids"])) == 40
    assert not set(s["pilot_task_ids"]) & set(s["primary_task_ids"])
    assert set(s["primary_task_ids"]) <= {r["business_id"] for r in pack.rows}
    assert s["cache_control_task_ids"] == s["primary_task_ids"][:10]
