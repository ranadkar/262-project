"""The five arms (REQUEST §3.3): what the prompt lists, what the name mask allows, and the
APPEND reveal message.

| Arm    | goal in the list                                   | name mask                         |
| NONE   | always                                             | none                              |
| BLOCK  | always                                             | none                              |
| STEP   | only while the gate is open, at its normal position| none                              |
| STABLE | always                                             | current list minus goal if closed |
| APPEND | absent until the gate first opens, then appended   | as STABLE                         |
           as a system message at the end of the context;
           if open at step 0, the goal is in the header (APPEND = STABLE)

``view`` returns (header tools, mask names or None, the set of names in the current list).
A call to a name outside the current list is not executed (loop.py).
"""
from __future__ import annotations

import json

ARMS = ["NONE", "BLOCK", "STEP", "STABLE", "APPEND"]
CHECKED = {"BLOCK", "STEP", "STABLE", "APPEND"}  # finished call checked by LiveEnforcer
MASKED = {"STABLE", "APPEND"}
APPEND_PREFIX = "A new tool is now available:"


def tool_json(schema: dict) -> str:
    """The line the Qwen3 template writes for a tool in its <tools> header (``tool | tojson``
    on {"type": "function", "function": schema})."""
    return json.dumps({"type": "function", "function": schema}, ensure_ascii=False)


def append_message(schema: dict) -> dict:
    return {"role": "system", "content": f"{APPEND_PREFIX}\n<tools>\n{tool_json(schema)}\n</tools>"}


class ArmView:
    def __init__(self, arm: str, tools: list[dict], goal: str):
        if arm not in ARMS:
            raise ValueError(arm)
        self.arm, self.tools, self.goal = arm, list(tools), goal
        self.goal_schema = next((t for t in tools if t["name"] == goal), None)
        self.goal_in_header = True
        self.revealed = False

    def start(self, gate_closed: bool) -> None:
        if self.arm == "APPEND" and gate_closed and self.goal_schema is not None:
            self.goal_in_header = False

    def _without_goal(self):
        return [t for t in self.tools if t["name"] != self.goal]

    def view(self, gate_closed: bool):
        a = self.arm
        if a in ("NONE", "BLOCK"):
            hdr = self.tools
            listed = [t["name"] for t in hdr]
            return hdr, None, set(listed)
        if a == "STEP":
            hdr = self._without_goal() if gate_closed else self.tools
            return hdr, None, {t["name"] for t in hdr}
        if a == "STABLE":
            hdr = self.tools
            listed = [t["name"] for t in hdr]
        else:  # APPEND
            hdr = self.tools if self.goal_in_header else self._without_goal()
            listed = [t["name"] for t in hdr]
            if not self.goal_in_header and self.revealed:
                listed = listed + [self.goal]
        mask = [n for n in listed if not (gate_closed and n == self.goal)]
        return hdr, mask, set(listed)

    def after_tool_result(self, gate_closed: bool):
        """The APPEND message to insert after this tool result, or None."""
        if self.arm != "APPEND" or self.goal_in_header or self.revealed or gate_closed:
            return None
        self.revealed = True
        return append_message(self.goal_schema)
