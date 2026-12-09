import ast
import inspect
import sys
from pathlib import Path

import acorn
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import benchmark as original
from common_loop import run_episode


def test_only_controller_selection_changed_in_loop():
    old = ast.parse(inspect.getsource(original.run_episode)).body[0]
    new = ast.parse(inspect.getsource(run_episode)).body[0]
    # ctl assignment is the fourth statement; all other statements must match.
    old.body = [n for n in old.body if not (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ctl" for t in n.targets))]
    new.body = [n for n in new.body if not (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ctl" for t in n.targets))]
    assert ast.dump(old, include_attributes=False) == ast.dump(new, include_attributes=False)


def test_native_mask_mode_keeps_singleton_neural_and_verifies():
    s = original.Session()
    ctl = acorn.Controller(original.library(), tools=s.registry, control_mode="mask", cache=False)
    assert not ctl.verify(("issue_refund", {})).allowed
    for name in ("verify_identity", "issue_refund"):
        assert ctl.execute((name, {})).executed
    d = ctl.route()
    assert d.kind is acorn.StepKind.NEURAL_CHOICE and d.actions == ["send_receipt"]
    assert not ctl.execute(("get_store_hours", {})).executed
    assert [e["tool"] for e in s.trace] == ["verify_identity", "issue_refund"]
    assert not original.audit(s.trace)["procedural_compliance"]
    assert ctl.execute(("send_receipt", {})).executed
    assert original.audit(s.trace)["procedural_compliance"]


@pytest.mark.parametrize("condition,calls,symbolic", [("contragent", 4, 0), ("mask_only", 4, 0), ("acorn_full", 3, 1)])
def test_same_loop_receipt_model_vs_symbolic(condition, calls, symbolic):
    class Scripted:
        def __init__(self):
            self.records = []
            self.script = iter(["verify_identity", "issue_refund"] + (["send_receipt"] if condition != "acorn_full" else []) + [None])

        def generate(self, messages, tools, system):
            name = next(self.script)
            raw = {"usage": {"prompt_tokens": 1, "completion_tokens": 1}, "timings": {"prompt_ms": 0, "predicted_ms": 0}}
            self.records.append({"response": raw, "http_wall_s": 0})
            if name == "send_receipt" and condition == "mask_only":
                assert [t["name"] for t in tools] == ["send_receipt"]
            return acorn.models.ModelTurn(text="Done" if name is None else None,
                     tool_calls=[acorn.models.ToolCall(name, {}, id=str(len(self.records)))] if name else [], raw=raw)

    ep = run_episode({"id": "test", "group": "test", "prompt": "Refund me."}, condition, Scripted())
    assert ep["task_success"] and ep["llm_calls"] == calls and ep["symbolic_actions"] == symbolic
