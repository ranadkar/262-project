"""Transparent exposure rules; no labels, row data, model or argument repair."""
from __future__ import annotations

import copy
import difflib
import json

STRATEGIES = ("name_masked_approx", "full_schema", "adaptive")


def stable(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def skeleton(tool):
    """Approximation, NOT the unavailable teammate implementation.

    Keep exact names, parameter identifiers, required fields and structural types;
    omit descriptions, enums, patterns, ranges, examples and defaults.
    Only native-admissible tools are included, in stable name order.
    """
    def structural(node):
        keep = {"type", "properties", "required", "items", "additionalProperties"}
        if not isinstance(node, dict):
            return copy.deepcopy(node)
        out = {}
        for key in sorted(keep & node.keys()):
            value = node[key]
            if key == "properties":
                out[key] = {k: structural(value[k]) for k in sorted(value)}
            elif key in ("items", "additionalProperties") and isinstance(value, dict):
                out[key] = structural(value)
            elif key == "required":
                out[key] = sorted(value)
            else:
                out[key] = copy.deepcopy(value)
        return out
    p = structural(tool["parameters"])
    return {"name": tool["name"], "description": "", "parameters": {
        "type": "object", "properties": p.get("properties", {}),
        "required": sorted(p.get("required", [])),
        "additionalProperties": p.get("additionalProperties", True)}}


def complexity(schema):
    def walk(node, depth=0):
        if isinstance(node, dict):
            nodes, max_depth, structured = 1, depth, int(node.get("type") in ("array", "object") and depth > 0)
            for v in node.values():
                n, d, s = walk(v, depth + 1)
                nodes += n
                max_depth = max(max_depth, d)
                structured += s
            return nodes, max_depth, structured
        if isinstance(node, list):
            vals = [walk(v, depth + 1) for v in node]
            return sum(v[0] for v in vals), max([depth] + [v[1] for v in vals]), sum(v[2] for v in vals)
        return 0, depth, 0
    nodes, depth, structured = walk(schema)
    return {"required_count": len(schema.get("required", [])), "schema_nodes": nodes,
            "schema_depth": depth, "nested_structures": structured}


class Exposure:
    def __init__(self, strategy):
        assert strategy in STRATEGIES
        self.strategy = strategy
        self.mode = "full" if strategy == "full_schema" else "names"
        self.residence = 0
        self.low_risk_streak = 0
        self.transitions = []
        self.previous_state = None
        self.previous_failures = 0

    def choose(self, tools, state_key, failures):
        ordered = sorted(copy.deepcopy(tools), key=lambda t: t["name"])
        changed = self.previous_state is not None and state_key != self.previous_state
        self.previous_state = state_key
        self.transitions.append(int(changed))
        per_tool = {t["name"]: complexity(t["parameters"]) for t in ordered}
        max_required = max([0] + [c["required_count"] for c in per_tool.values()])
        nested = sum(c["nested_structures"] for c in per_tool.values())
        names = [t["name"] for t in ordered]
        ambiguity = max([0.0] + [difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()
                                     for i, a in enumerate(names) for b in names[i+1:]])
        recent_changes = sum(self.transitions[-3:])
        new_failure = failures > self.previous_failures
        self.previous_failures = failures
        triggers = []
        if max_required >= 4:
            triggers.append("at_least_four_required_arguments")
        if nested:
            triggers.append("nested_or_array_arguments")
        if ambiguity >= .78:
            triggers.append("similar_admissible_names")
        if new_failure:
            triggers.append("previous_validation_failure")
        if recent_changes >= 2 and max_required >= 3:
            triggers.append("rapid_state_changes_with_three_required_arguments")
        old = self.mode
        if self.strategy == "adaptive":
            self.low_risk_streak = 0 if triggers else self.low_risk_streak + 1
            if triggers:
                self.mode = "full"
            elif self.mode == "full" and self.residence >= 2 and self.low_risk_streak >= 2:
                self.mode = "names"
            reason = triggers or (["hysteresis_hold"] if self.mode == "full" else ["simple_state"])
        else:
            reason = ["fixed_representation"]
        switched = self.mode != old
        self.residence = 1 if switched else self.residence + 1
        exposed = ordered if self.mode == "full" else [skeleton(t) for t in ordered]
        # Both representations pass through the same stable JSON serialization.
        exposed = json.loads(stable(exposed))
        return exposed, {"exposure_mode": self.mode, "exposure_switched": switched, "decision_reasons": reason,
                         "admissible_count": len(ordered), "admissible_names": names,
                         "contract_state_changed": changed, "recent_state_changes": recent_changes,
                         "required_argument_count": max_required, "tool_schema_complexity": per_tool,
                         "schema_complexity_sum": sum(c["schema_nodes"] for c in per_tool.values()),
                         "nested_structures": nested, "name_ambiguity": ambiguity,
                         "previous_validation_failures": failures}
