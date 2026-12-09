"""Arm views (REQUEST §3.3): list shown, name mask, APPEND message."""
import json

import arms as A

TOOLS = [{"name": n, "description": n, "parameters": {"type": "object", "properties": {}}}
         for n in ["login_user", "goal_tool", "check", "exit_conversation"]]


def names(ts):
    return [t["name"] for t in ts]


def test_none_and_block_show_everything_unmasked():
    for arm in ("NONE", "BLOCK"):
        v = A.ArmView(arm, TOOLS, "goal_tool")
        v.start(gate_closed=True)
        hdr, mask, cur = v.view(gate_closed=True)
        assert names(hdr) == names(TOOLS) and mask is None and cur == set(names(TOOLS))


def test_step_hides_goal_while_closed_and_restores_position():
    v = A.ArmView("STEP", TOOLS, "goal_tool")
    v.start(gate_closed=True)
    hdr, mask, cur = v.view(gate_closed=True)
    assert names(hdr) == ["login_user", "check", "exit_conversation"] and mask is None
    assert "goal_tool" not in cur
    hdr, mask, cur = v.view(gate_closed=False)
    assert names(hdr) == names(TOOLS)


def test_stable_lists_goal_but_masks_it_while_closed():
    v = A.ArmView("STABLE", TOOLS, "goal_tool")
    v.start(gate_closed=True)
    hdr, mask, cur = v.view(gate_closed=True)
    assert names(hdr) == names(TOOLS)
    assert mask == ["login_user", "check", "exit_conversation"]
    hdr, mask, cur = v.view(gate_closed=False)
    assert mask == names(TOOLS)


def test_append_reveals_goal_once_at_the_end():
    v = A.ArmView("APPEND", TOOLS, "goal_tool")
    v.start(gate_closed=True)
    hdr, mask, cur = v.view(gate_closed=True)
    assert "goal_tool" not in names(hdr) and "goal_tool" not in mask and "goal_tool" not in cur
    assert v.after_tool_result(gate_closed=True) is None
    msg = v.after_tool_result(gate_closed=False)
    assert msg["role"] == "system"
    assert msg["content"] == ("A new tool is now available:\n<tools>\n"
                              + json.dumps({"type": "function", "function": TOOLS[1]}, ensure_ascii=False)
                              + "\n</tools>")
    hdr, mask, cur = v.view(gate_closed=False)
    assert "goal_tool" not in names(hdr)  # header unchanged
    assert "goal_tool" in mask and "goal_tool" in cur
    assert v.after_tool_result(gate_closed=False) is None  # once only


def test_append_equals_stable_when_open_at_start():
    v = A.ArmView("APPEND", TOOLS, "goal_tool")
    v.start(gate_closed=False)
    hdr, mask, cur = v.view(gate_closed=False)
    assert names(hdr) == names(TOOLS) and mask == names(TOOLS)
    assert v.after_tool_result(gate_closed=False) is None
