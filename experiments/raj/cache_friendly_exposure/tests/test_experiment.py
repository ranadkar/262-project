from copy import deepcopy
import json
from pathlib import Path
import sys

import acorn
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from exposure import Exposure, STRATEGIES, APPEND_RULE
from loop import run_episode
from run import Model, CONFIGS, make_schedule, measured_episode
from snapshots.benchmark import Session, library


@pytest.fixture(scope="module")
def shared():
    return library()


def states(shared):
    session = Session()
    ctl = acorn.Controller(shared, tools=session.registry, control_mode="mask", cache=False)
    yield session.registry, ctl.route().actions
    for name in ("verify_identity", "issue_refund", "send_receipt"):
        assert ctl.execute((name, {})).executed
        yield session.registry, ctl.route().actions


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_schema_and_history_invariants(strategy, shared):
    adapter = Exposure(strategy, Session().registry)
    messages = [{"role": "user", "content": "Refund me."}]
    old_messages, old_schemas, fixed_schemas = [], [], None
    for registry, allowed in states(shared):
        names, system = adapter.prepare(messages, allowed)
        schemas = [{"type": "function", "function": s} for s in registry.schemas(names)]
        if strategy.startswith("fixed_"):
            if fixed_schemas is None:
                fixed_schemas = json.dumps(schemas)
            assert json.dumps(schemas) == fixed_schemas
        if strategy == "cumulative_tools":
            assert schemas[:len(old_schemas)] == old_schemas
        if strategy == "dynamic_mask":
            assert names == list(allowed)
        if strategy == "fixed_append_hint":
            assert messages[:len(old_messages)] == old_messages
            status = messages[-1]
            assert status["role"] == "system"
            assert "Currently admissible tools: " + ", ".join(allowed) + "." in status["content"]
            wire_messages = Model._to_messages(messages, system)
            assert wire_messages[-1] == status
            assert APPEND_RULE in wire_messages[0]["content"]
            before = deepcopy(messages)
            adapter.prepare(messages, allowed)
            assert messages == before, "Unchanged admissibility must not add a status"
        old_schemas = deepcopy(schemas)
        # A realistic tool result is appended between controller changes.
        messages.append({"role": "tool", "tool_call_id": "test", "content": "{}"})
        old_messages = deepcopy(messages)


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_forbidden_calls_blocked_through_real_loop(strategy, shared):
    class Scripted:
        def __init__(self):
            self.records = []
            self.script = iter(("issue_refund", "send_receipt", "verify_identity", "issue_refund",
                                "get_store_hours", "send_receipt", "issue_refund", None))

        def generate(self, messages, tools, system):
            name = next(self.script)
            raw = {"usage": {"prompt_tokens": 1, "completion_tokens": 1},
                   "timings": {"prompt_ms": .1, "predicted_ms": .1}}
            self.records.append({"response": raw, "http_wall_s": .001})
            return acorn.models.ModelTurn(text=None if name else "Done", tool_calls=[
                acorn.models.ToolCall(name, {}, id=str(len(self.records)))] if name else [],
                raw=raw, usage={"prompt": 1, "completion": 1})

    ep = run_episode({"id": "scripted", "group": "test", "prompt": "Refund me"}, strategy, Scripted(), shared)
    assert ep["task_success"] and ep["procedural_compliance"]
    assert ep["symbolic_actions"] == 0
    assert [e["tool"] for e in ep["executed_trace"]] == ["verify_identity", "issue_refund", "send_receipt"]
    assert ep["blocked_policy_violation_events"] == 4
    assert ep["executed_violation_events"] == 0


def test_balanced_schedule():
    tasks = json.loads((ROOT / "snapshots/tasks.json").read_text())
    schedule = make_schedule(tasks)
    assert len(schedule) == 600
    from collections import Counter
    positions = Counter((s, c, i % 10) for i, (_, _, s, c) in enumerate(schedule))
    assert len(positions) == 100 and set(positions.values()) == {6}
    for i in range(0, 600, 10):
        block = schedule[i:i+10]
        assert len({(r, t["id"]) for r, t, _, _ in block}) == 1
        assert {(s, c) for _, _, s, c in block} == set(CONFIGS)


def test_measured_wrapper_erases_before_episode(monkeypatch):
    import run
    events = []
    class Fake:
        def erase(self):
            events.append("erase")
            return {"response": {"id_slot": 0, "n_erased": 7}}
        def enrich(self, episode):
            events.append("diagnostics")
    def fake_episode(*args, **kwargs):
        assert events[-1] == "erase"
        events.append("episode")
        return {"model_requests": [{"cache_n": 0, "prompt_n": 2, "prompt_ms": 1, "predicted_ms": 1}],
                "symbolic_actions": 0, "native_replay": {"verdict": "PASS"}, "procedural_compliance": True,
                "wall_s": .01}
    monkeypatch.setattr(run, "run_episode", fake_episode)
    model = Fake()
    for _ in range(2):
        run.measured_episode(model, {}, "fixed_full", "cache_on", None)
    assert events == ["erase", "episode", "diagnostics"] * 2


def test_observed_pilot_cache_and_prompt_invariants():
    path = ROOT / "results/pilot.jsonl"
    if not (ROOT / "results/pilot_validation.json").exists():
        pytest.skip("Pilot not complete yet")
    episodes = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(episodes) == 20
    assert {ep["strategy"] for ep in episodes} == set(STRATEGIES)
    for ep in episodes:
        assert ep["cache_reset"]["response"]["id_slot"] == 0
        assert ep["model_requests"][0]["cache_n"] == 0
        assert ep["symbolic_actions"] == 0
        if ep["group"] == "normal":
            assert ep["task_success"]
        requests = ep["model_requests"]
        for i, r in enumerate(requests):
            assert json.loads(r["request_json"]) == r["request"]
            assert len(r["prompt_token_ids"]) == r["input_tokens"] == r["prompt_n"] + r["cache_n"]
            if ep["cache"] == "cache_off":
                assert r["cache_n"] == 0
            if ep["strategy"].startswith("fixed_"):
                assert r["tools_json"] == requests[0]["tools_json"]
            if ep["strategy"] == "cumulative_tools" and i:
                prev = requests[i-1]["request"]["tools"]
                assert r["request"]["tools"][:len(prev)] == prev
            if ep["strategy"] == "fixed_append_hint":
                m = r["request"]["messages"]
                status = [x for x in m if x["role"] == "system" and x["content"].startswith("[Controller status #")][-1]
                assert ", ".join(r["actual_admissible"]) in status["content"]
                assert "<|im_start|>system\n" + status["content"] in r["rendered_prompt"]
                if i:
                    prev = requests[i-1]["request"]["messages"]
                    assert m[:len(prev)] == prev
