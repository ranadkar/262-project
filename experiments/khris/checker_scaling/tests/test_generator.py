"""Red-first tests for the synthetic generator (REQUEST.md §4)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import generator as G  # noqa: E402
import oracle  # noqa: E402


def test_tools_and_split():
    tools = G.tools(8)
    assert tools == [f"t{i:03d}" for i in range(8)]
    con, free = G.split(tools)
    assert len(con) == 4 and len(free) == 4 and set(con) | set(free) == set(tools)


def test_rules_distinct_nested_deterministic():
    r1 = G.rules(32, 256, seed=1)
    r2 = G.rules(32, 256, seed=1)
    assert r1 == r2
    keys = [G.rule_key(r) for r in r1]
    assert len(set(keys)) == len(keys) == 256
    assert G.rules(32, 16, seed=1) == r1[:16]  # prefix-nested in K
    assert [r["tpl"] for r in r1[:6]] == ["PREC", "ATMOST", "OBL"] * 2


def test_constrained_side_never_free():
    tools = G.tools(16)
    con, free = G.split(tools)
    for r in G.rules(16, 64, seed=3):
        side = {"PREC": r.get("b"), "ATMOST": r.get("t"), "OBL": r.get("g")}[r["tpl"]]
        assert side in con
        if r["tpl"] == "OBL":
            assert len({r["a"], r["b"], r["g"]}) == 3


def test_pure_template_sets():
    for tpl in ("PREC", "ATMOST", "OBL"):
        rs = G.rules(32, 32, seed=2, mix=(tpl,))
        assert {r["tpl"] for r in rs} == {tpl}


def test_trace_admissible_and_nested():
    rules = G.rules(32, 64, seed=5)
    tr = G.trace(rules, G.tools(32), 40, seed=7)
    assert len(tr) == 41  # T_max calls plus the proposal at T_max
    for i, c in enumerate(tr):
        assert oracle.allowed(rules, tr[:i], c)
    # admissible under every prefix of the rule list
    for k in (1, 4, 16):
        for i, c in enumerate(tr):
            assert oracle.allowed(rules[:k], tr[:i], c)


def test_renderers_cover_every_rule():
    rules = G.rules(16, 12, seed=4)
    y = G.render_contragent_yaml(rules)
    assert y.count("ltl:") == len(rules)
    specs = G.acorn_specs(rules)
    assert specs  # builder objects; compiled count checked in test_equivalence


def test_existing_rule_sets_unchanged_after_extension():
    import hashlib
    import json

    want = json.loads((Path(__file__).resolve().parents[1] / "configs" / "rules_sha256_before_ext.json").read_text())
    for key, h in want.items():
        n, k, s, mix = key.split("|")
        got = hashlib.sha256(json.dumps(G.rules(int(n), int(k), int(s), mix=tuple(mix.split(",")))).encode()).hexdigest()
        assert got == h, key
    assert G.rules(32, 1024, 1)[:256] == G.rules(32, 256, 1)


def test_precm_rules_and_trace():
    for m in (1, 2, 4, 8, 16):
        rs = G.rules_precm(32, 16, m, seed=2)
        assert len({G.rule_key(r) for r in rs}) == 16
        assert all(len(set(r["a"])) == m and r["b"] not in r["a"] for r in rs)
        tr = G.trace(rs, G.tools(32), 16, seed=2)
        for i, c in enumerate(tr):
            assert oracle.allowed(rs, tr[:i], c)
