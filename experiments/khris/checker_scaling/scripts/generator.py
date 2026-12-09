"""Synthetic rule sets and traces (REQUEST.md §4).

Tools are ``t000 .. t{N-1}``. The first ceil(N/2) are *constrained* (they may be the guarded side
of a rule); the rest are *free* (never guarded), so every trace can always continue and no
rule set dead-ends. Rule ``i`` uses template ``mix[i % len(mix)]``; parameters come from one
seeded stream, rejecting duplicates, so rule lists are prefix-nested in K (``rules(N, 16)`` is
the first 16 of ``rules(N, 256)``) and every rule is distinct (ContrAgent's verifier shares a
monitor between structurally equal formulas, so a duplicate would be free there and not in
ACORN).

Templates (oracle.py states the semantics):
  PREC   {a, b}     b only after a                    b constrained, a any other tool
  ATMOST {t, c}     t at most c times                 t constrained; c = 1 + earlier ATMOST rules on t
  OBL    {a, b, g}  after a, g is forbidden until b   g constrained; a, b any two other tools

Each rule set is rendered in each checker's own language:
  ContrAgent  a YAML library file with one ``G: {ltl: ...}`` contract per rule
  ACORN       fluent builders (``action(b).requires_before(a)``, ``action(t).at_most(c)``, and for
              OBL the fact form ``after(a).asserts(f)``, ``after(b).invalidates(f)``,
              ``action(g).forbidden_when(f)``)
  ACORN-LTL   (control) ACORN's ``CustomRule`` escape hatch holding the ContrAgent formula
"""
from __future__ import annotations

import math
import random

MIX = ("PREC", "ATMOST", "OBL")


def tools(n: int) -> list[str]:
    return [f"t{i:03d}" for i in range(n)]


def split(ts: list[str]) -> tuple[list[str], list[str]]:
    k = math.ceil(len(ts) / 2)
    return ts[:k], ts[k:]


def rule_key(r: dict) -> tuple:
    if r["tpl"] == "PRECM":
        return ("PRECM", r["b"], frozenset(r["a"]))
    return (r["tpl"],) + tuple(r[k] for k in ("a", "b", "t", "c", "g") if k in r)


def capacity(n: int, tpl: str) -> float:
    c = math.ceil(n / 2)
    return {"PREC": c * (n - 1), "ATMOST": math.inf, "OBL": c * (n - 1) * (n - 2)}[tpl]


def rules(n: int, k: int, seed: int, mix: tuple[str, ...] = MIX) -> list[dict]:
    ts = tools(n)
    con, _ = split(ts)
    need = {tpl: sum(1 for i in range(k) if mix[i % len(mix)] == tpl) for tpl in mix}
    for tpl, m in need.items():
        if m > capacity(n, tpl):
            raise ValueError(f"N={n}: {m} distinct {tpl} rules requested, capacity {capacity(n, tpl)}")
    rng = random.Random(f"rules|{n}|{seed}|{','.join(mix)}")
    seen: set[tuple] = set()
    at_count: dict[str, int] = {}
    out: list[dict] = []
    for i in range(k):
        tpl = mix[i % len(mix)]
        for _attempt in range(100_000):
            if tpl == "PREC":
                b = rng.choice(con)
                a = rng.choice([t for t in ts if t != b])
                r = {"tpl": "PREC", "a": a, "b": b}
            elif tpl == "ATMOST":
                t = rng.choice(con)
                r = {"tpl": "ATMOST", "t": t, "c": at_count.get(t, 0) + 1}
            elif tpl == "OBL":
                g = rng.choice(con)
                a, b = rng.sample([t for t in ts if t != g], 2)
                r = {"tpl": "OBL", "a": a, "b": b, "g": g}
            else:
                raise ValueError(tpl)
            if rule_key(r) not in seen:
                break
        else:
            raise RuntimeError(f"could not draw a distinct {tpl} rule")
        seen.add(rule_key(r))
        if tpl == "ATMOST":
            at_count[r["t"]] = r["c"]
        out.append({"id": f"r{i:04d}", **r})
    return out


def rules_precm(n: int, k: int, m: int, seed: int) -> list[dict]:
    """K rules "b only after one of a_1..a_m" (template PRECM, the formula-size axis, added
    2026-12-07 after the checkpoint). b constrained, the a_i distinct other tools. Separate
    generator and seed stream; rules() is unchanged, so its rule sets stay byte-identical."""
    ts = tools(n)
    con, _ = split(ts)
    if m > n - 1:
        raise ValueError(f"m={m} needs at least {m + 1} tools")
    rng = random.Random(f"precm|{n}|{m}|{seed}")
    seen: set = set()
    out = []
    for i in range(k):
        for _attempt in range(100_000):
            b = rng.choice(con)
            a = rng.sample([t for t in ts if t != b], m)
            r = {"tpl": "PRECM", "a": a, "b": b}
            if rule_key(r) not in seen:
                break
        else:
            raise RuntimeError("could not draw a distinct PRECM rule")
        seen.add(rule_key(r))
        out.append({"id": f"r{i:04d}", **r})
    return out


class Walker:
    """Incremental oracle state, used only to *generate* admissible traces quickly. Checked
    against oracle.allowed in tests/test_generator.py."""

    def __init__(self, rs: list[dict]):
        self.by_target: dict[str, list[dict]] = {}
        for r in rs:
            tgt = {"PREC": "b", "PRECM": "b", "ATMOST": "t", "OBL": "g"}[r["tpl"]]
            self.by_target.setdefault(r[tgt], []).append(r)
        self.count: dict[str, int] = {}
        self.last: dict[str, int] = {}
        self.n = 0

    def allowed(self, call: str) -> bool:
        for r in self.by_target.get(call, ()):
            if r["tpl"] == "PREC" and self.count.get(r["a"], 0) == 0:
                return False
            if r["tpl"] == "PRECM" and not any(self.count.get(x, 0) for x in r["a"]):
                return False
            if r["tpl"] == "ATMOST" and self.count.get(call, 0) >= r["c"]:
                return False
            if r["tpl"] == "OBL":
                la, lb = self.last.get(r["a"], -1), self.last.get(r["b"], -1)
                if la != -1 and la > lb:
                    return False
        return True

    def step(self, call: str) -> None:
        self.count[call] = self.count.get(call, 0) + 1
        self.last[call] = self.n
        self.n += 1


def trace(rs: list[dict], ts: list[str], t_max: int, seed: int) -> list[str]:
    """A random admissible walk of ``t_max + 1`` calls (uniform over the admissible tools at each
    step) under ``rs``: positions 0..t_max-1 are the committed prefix for T <= t_max, position T is
    the proposal checked at T. Admissible under ``rs`` implies admissible under every prefix of
    ``rs`` (fewer rules allow more)."""
    rng = random.Random(f"trace|{len(ts)}|{seed}|{len(rs)}")
    w = Walker(rs)
    out: list[str] = []
    for _ in range(t_max + 1):
        adm = [t for t in ts if w.allowed(t)]
        c = rng.choice(adm)
        out.append(c)
        w.step(c)
    return out


def blocked_proposal(rs: list[dict], ts: list[str], prefix: list[str]) -> str | None:
    """The first tool (in tool order) not admissible after ``prefix``, or None."""
    w = Walker(rs)
    for c in prefix:
        w.step(c)
    for t in ts:
        if not w.allowed(t):
            return t
    return None


# ---------------------------------------------------------------------------------------------
# renderers
# ---------------------------------------------------------------------------------------------


def ltl(r: dict) -> str:
    """ContrAgent formula text (infix form accepted by contragent.formulas.parser.parse_repr)."""
    if r["tpl"] == "PREC":
        return f"(!called({r['b']}) U called({r['a']})) | G(!called({r['b']}))"
    if r["tpl"] == "PRECM":
        alts = " | ".join(f"called({x})" for x in r["a"])
        return f"(!called({r['b']}) U ({alts})) | G(!called({r['b']}))"
    if r["tpl"] == "ATMOST":
        return f"G(called({r['t']}) -> count({r['t']}) <= {r['c']})"
    if r["tpl"] == "OBL":
        return (f"G(called({r['a']}) -> X((!called({r['g']}) U called({r['b']})) "
                f"| G(!called({r['g']}))))")
    raise ValueError(r["tpl"])


def desc(r: dict) -> str:
    if r["tpl"] == "PREC":
        return f"{r['id']} PREC {r['b']} only after {r['a']}"
    if r["tpl"] == "PRECM":
        return f"{r['id']} PRECM {r['b']} only after one of {' '.join(r['a'])}"
    if r["tpl"] == "ATMOST":
        return f"{r['id']} ATMOST {r['t']} at most {r['c']} times"
    return f"{r['id']} OBL after {r['a']}, {r['g']} forbidden until {r['b']}"


def render_contragent_yaml(rs: list[dict], agent_id: str = "agent") -> str:
    lines = ["# RV1 synthetic library (generated by scripts/generator.py)", "version: '1'",
             "agents:", f"  {agent_id}:", "    contracts:"]
    for r in rs:
        lines += [f"    - desc: \"{desc(r)}\"", "      G:", f"        ltl: \"{ltl(r)}\""]
    return "\n".join(lines) + "\n"


def acorn_specs(rs: list[dict]) -> list:
    from acorn.contracts import action, after

    out = []
    for r in rs:
        if r["tpl"] == "PREC":
            out.append(action(r["b"]).requires_before(r["a"]))
        elif r["tpl"] == "PRECM":
            out.append(action(r["b"]).requires_before(*r["a"]))
        elif r["tpl"] == "ATMOST":
            out.append(action(r["t"]).at_most(r["c"]))
        elif r["tpl"] == "OBL":
            f = f"owe_{r['id']}"
            out += [after(r["a"]).asserts(f), after(r["b"]).invalidates(f),
                    action(r["g"]).forbidden_when(f)]
        else:
            raise ValueError(r["tpl"])
    return out


def acorn_ltl_specs(rs: list[dict]) -> list:
    from acorn.contracts import CustomRule
    from contragent.formulas.parser import parse_repr

    return [CustomRule(formula=parse_repr(ltl(r)), name=desc(r), kind="custom") for r in rs]


def render_acorn_py(rs: list[dict]) -> str:
    """The ACORN builder calls as source text, for the record (acorn_specs builds the same)."""
    lines = ["# RV1 synthetic library for ACORN (generated by scripts/generator.py)",
             "from acorn.contracts import action, after", "", "CONTRACTS = ["]
    for r in rs:
        if r["tpl"] == "PREC":
            lines.append(f"    action({r['b']!r}).requires_before({r['a']!r}),  # {r['id']}")
        elif r["tpl"] == "PRECM":
            args = ", ".join(repr(x) for x in r["a"])
            lines.append(f"    action({r['b']!r}).requires_before({args}),  # {r['id']}")
        elif r["tpl"] == "ATMOST":
            lines.append(f"    action({r['t']!r}).at_most({r['c']}),  # {r['id']}")
        else:
            f = f"owe_{r['id']}"
            lines += [f"    after({r['a']!r}).asserts({f!r}),  # {r['id']}",
                      f"    after({r['b']!r}).invalidates({f!r}),",
                      f"    action({r['g']!r}).forbidden_when({f!r}),"]
    lines.append("]")
    return "\n".join(lines) + "\n"
