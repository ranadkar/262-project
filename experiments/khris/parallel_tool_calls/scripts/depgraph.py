"""Name-based data-flow graph between tools (REQUEST §4, Part B2).

Tool j depends on tool i when one of j's input parameters is an output of i, unless that
parameter is given in the task prompt. An input that neither the prompt nor any tool provides
is "unsourced" and creates no dependency.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Graph:
    tools: list[str]
    # tool -> {input parameter -> producing tools}
    produced: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    # tool -> inputs nobody provides
    missing: dict[str, list[str]] = field(default_factory=dict)

    def inputs_from(self, tool: str) -> dict[str, list[str]]:
        return self.produced.get(tool, {})

    def deps(self, tool: str) -> set[str]:
        return {p for ps in self.inputs_from(tool).values() for p in ps}

    def unsourced(self, tool: str) -> list[str]:
        return self.missing.get(tool, [])

    def ready(self, tool: str, done: set[str], present: set[str]) -> bool:
        """Every producer that is part of this episode (``present``) has already run."""
        return all(p in done for p in self.deps(tool) if p in present)

    def independent(self, tools: list[str]) -> bool:
        s = set(tools)
        return not any(self.deps(t) & (s - {t}) for t in tools)

    def depth(self, tools: list[str]) -> int:
        """Longest dependency chain over ``tools`` (rounds needed by data flow alone)."""
        present = set(tools)
        memo: dict[str, int] = {}

        def level(t: str, seen: frozenset) -> int:
            if t in memo:
                return memo[t]
            ups = [p for p in self.deps(t) if p in present and p not in seen]
            memo[t] = 1 + max((level(p, seen | {t}) for p in ups), default=0)
            return memo[t]

        return max((level(t, frozenset()) for t in present), default=0)

    def as_dict(self) -> dict:
        return {
            "deps": {t: sorted(self.deps(t)) for t in self.tools},
            "inputs_from": {t: v for t, v in self.produced.items() if v},
            "unsourced": {t: v for t, v in self.missing.items() if v},
        }


def build_graph(specs: list[dict], outputs: dict[str, list[str]], prompt_fields: list[str],
                key_field: str | None = None) -> Graph:
    """``specs``: [{name, parameters: {properties}}]; ``outputs``: tool -> output names."""
    given = set(prompt_fields) | ({key_field} if key_field else set())
    tools = [s["name"] for s in specs]
    g = Graph(tools=tools)
    for s in specs:
        name = s["name"]
        g.produced[name], g.missing[name] = {}, []
        for param in s["parameters"].get("properties", {}):
            if param in given:
                continue
            producers = [t for t in tools if t != name and param in outputs.get(t, [])]
            if producers:
                g.produced[name][param] = producers
            else:
                g.missing[name].append(param)
    return g
