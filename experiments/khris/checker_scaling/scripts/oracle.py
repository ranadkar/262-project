"""Independent oracle for the three synthetic templates (REQUEST.md §4.2). Plain Python over the
list of tool names already called; shares no code with either checker.

PREC   {a, b}     b is allowed only if a occurs in the prefix.
PRECM  {a[], b}   b is allowed only if one of the a_i occurs in the prefix.
ATMOST {t, c}     t is allowed only if t occurs fewer than c times in the prefix.
OBL    {a, b, g}  g is allowed only if no a occurs in the prefix after the last b
                  (every a opens an obligation that the next b discharges).
"""
from __future__ import annotations


def _ok(rule: dict, prefix: list[str], call: str) -> bool:
    tpl = rule["tpl"]
    if tpl == "PREC":
        return call != rule["b"] or rule["a"] in prefix
    if tpl == "PRECM":
        return call != rule["b"] or any(x in prefix for x in rule["a"])
    if tpl == "ATMOST":
        return call != rule["t"] or prefix.count(rule["t"]) < rule["c"]
    if tpl == "OBL":
        if call != rule["g"]:
            return True
        last_a = max((i for i, x in enumerate(prefix) if x == rule["a"]), default=-1)
        last_b = max((i for i, x in enumerate(prefix) if x == rule["b"]), default=-1)
        return last_a < last_b or last_a == -1
    raise ValueError(f"unknown template {tpl!r}")


def allowed(rules: list[dict], prefix: list[str], call: str) -> bool:
    return all(_ok(r, prefix, call) for r in rules)


def admissible(rules: list[dict], prefix: list[str], tools: list[str]) -> list[str]:
    return [t for t in tools if allowed(rules, prefix, t)]
