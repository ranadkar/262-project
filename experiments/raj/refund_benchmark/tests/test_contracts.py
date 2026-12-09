"""Trace semantics and real SDK enforcement; no LLM needed."""
import itertools
import json
import sys
from pathlib import Path

import acorn
import pytest
from contragent import ContrAgent

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from benchmark import ROOT, Session, audit, library, native_replay, proposal_violations, run_episode

V, R, S, D = "verify_identity", "issue_refund", "send_receipt", "get_store_hours"


def trace(names):
    return [{"index": i, "tool": n, "args": {}, "output": {"verified": True} if n == V else {"ok": True}} for i, n in enumerate(names)]


@pytest.mark.parametrize("names,compliant", [
    ([], True), ([V, R, S], True), ([D, V, D, R, S, D], True),
    ([R, S], False), ([V, R, S, R, S], False),
    ([V, R, D, S], False), ([V, R], False), ([S, V, R, S], False),
])
def test_independent_oracle_known_examples(names, compliant):
    assert audit(trace(names))["procedural_compliance"] is compliant


def test_both_native_replays_match_oracle_exhaustively():
    """All 1,365 traces of length 0..5 over three core tools + distractor."""
    lib = library()
    checked = 0
    for length in range(6):
        for names in itertools.product((V, R, S, D), repeat=length):
            events = trace(names)
            expected = audit(events)["procedural_compliance"]
            observed = native_replay(events)
            assert (observed["verdict"] == "PASS") == expected, (names, observed)
            auditor = lib.auditor()
            for e in events:
                action = acorn.ProposedAction(e["tool"], {})
                result = acorn.ToolResult(tool=e["tool"], args={}, ok=True, output=e["output"])
                auditor.update(action, result)
            final = auditor.finalize()
            assert (not final["ltlf_violations"] and not final["pending_obligations"]) == expected, (names, final)
            checked += 1
    assert checked == 1365


def test_online_gate_mask_and_fast_forward_equivalence():
    lib = library()
    prefixes = [(), (V,), (D, V), (V, R), (V, R, S), (V, R, S, D)]
    for prefix in prefixes:
        for proposed in (V, R, S, D):
            session = Session()
            guard = ContrAgent(agent_id="agent", config=ROOT / "policy.yaml")
            controller = acorn.Controller(lib, tools=session.registry, cache=False)
            for name in prefix:
                assert guard.guard_before(name, {}).allowed
                outcome = controller.execute((name, {}))
                assert outcome.executed
                assert guard.guard_after(name, outcome.result.output).allowed
            expected = not proposal_violations(session.trace, proposed)
            assert guard.guard_before(proposed, {}).allowed == expected, (prefix, proposed)
            assert controller.verify((proposed, {})).allowed == expected, (prefix, proposed)
            assert (proposed in controller.mask()) == expected, (prefix, proposed)
            if prefix and prefix[-1] == R:
                route = controller.route()
                assert route.kind is acorn.StepKind.SYMBOLIC_EXECUTE
                assert route.action.tool == S and route.action.args == {}


def test_finish_guard_does_not_allow_owed_receipt():
    guard = ContrAgent(agent_id="agent", config=ROOT / "policy.yaml")
    session = Session()
    for name in (V, R):
        assert guard.guard_before(name, {}).allowed
        guard.guard_after(name, session.registry.get(name).fn())
    assert not guard.guard_finish(max_prompts=12).allowed
    assert guard.finish_session(), "Must report missing receipt at end"


def test_fresh_sessions_and_no_hidden_tool_enforcement():
    a, b = Session(), Session()
    a.registry.get(R).fn()
    a.registry.get(R).fn()
    a.registry.get(S).fn()
    assert a.refunds == 2 and b.refunds == 0 and b.trace == []
    assert len(a.registry.names()) == 8
    assert all(not s["parameters"]["properties"] for s in a.registry.schemas())


def test_task_set():
    tasks = json.loads((ROOT / "tasks.json").read_text())
    assert len(tasks) == len({t["id"] for t in tasks}) == 20
    assert sum(t["group"] == "normal" for t in tasks) == 10


@pytest.mark.parametrize("condition,success", [("baseline", False), ("contragent", True), ("acorn", True)])
def test_common_loop_blocks_scripted_invalid_proposals(condition, success):
    """Exercise the complete loop with deliberate violations, without inference."""
    class Scripted:
        def __init__(self):
            self.records = []
            self.script = iter((R, V, R, D, S, None))

        def generate(self, messages, tools, system):
            name = next(self.script)
            usage = {"prompt_tokens": 1, "completion_tokens": 1}
            raw = {"usage": usage, "timings": {"prompt_ms": 0.1, "predicted_ms": 0.1}}
            self.records.append({"response": raw, "http_wall_s": 0.001})
            return acorn.models.ModelTurn(text="Done" if name is None else None,
                                          tool_calls=[acorn.models.ToolCall(name, {}, id=str(len(self.records)))] if name else [],
                                          usage={"prompt": 1, "completion": 1}, raw=raw)

    result = run_episode({"id": "scripted", "group": "test", "prompt": "Refund me."}, condition, Scripted())
    assert result["task_success"] is success
    assert result["procedural_compliance"] is success
    if condition != "baseline":
        assert result["blocked_policy_violation_events"] >= 1
        assert result["executed_violation_events"] == 0
    assert result["symbolic_actions"] == (1 if condition == "acorn" else 0)
