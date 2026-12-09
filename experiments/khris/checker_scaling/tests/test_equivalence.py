"""Red-first tests for gate G1 (REQUEST.md §6): every checker variant and the oracle give the
same allow/deny verdict, for verify and for the admissible set, on generated traces."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import checkers as C  # noqa: E402
import generator as G  # noqa: E402
import oracle  # noqa: E402

VARIANTS = ["AC", "CA_G", "CA_L"]


@pytest.mark.parametrize("variant", VARIANTS)
def test_compiled_contract_count(variant, tmp_path):
    rules = G.rules(16, 12, seed=4)
    ck = C.make(variant)
    comp = ck.setup(rules, tmp_path)
    assert ck.n_contracts(comp) == len(rules)


@pytest.mark.parametrize("variant", VARIANTS)
@pytest.mark.parametrize("mix", [("PREC",), ("ATMOST",), ("OBL",), G.MIX])
def test_verdicts_match_oracle(variant, mix, tmp_path):
    tools = G.tools(8)
    rules = G.rules(8, 9, seed=11, mix=mix)
    tr = G.trace(rules, tools, 12, seed=13)
    ck = C.make(variant)
    comp = ck.setup(rules, tmp_path)
    for T in (0, 1, 3, 7, 12):
        want = oracle.admissible(rules, tr[:T], tools)
        st = ck.build(comp, tr[:T])
        assert ck.admissible(st, tools) == want, (variant, mix, T)
        for t in tools:
            st = ck.build(comp, tr[:T])
            assert ck.verify(st, t) == (t in want), (variant, mix, T, t)


def test_hand_case_all_variants(tmp_path):
    rules = [{"id": "r0", "tpl": "PREC", "a": "t004", "b": "t000"},
             {"id": "r1", "tpl": "ATMOST", "t": "t001", "c": 1},
             {"id": "r2", "tpl": "OBL", "a": "t005", "b": "t006", "g": "t002"}]
    tools = G.tools(8)
    for v in VARIANTS:
        ck = C.make(v)
        comp = ck.setup(rules, tmp_path / v)
        st = ck.build(comp, ["t001", "t005"])
        assert ck.admissible(st, tools) == ["t003", "t004", "t005", "t006", "t007"], v


def test_vendor_imports_are_rv1():
    import common

    common.check_vendor()


def test_ca_g_cold_equals_warm_and_rollback_restores(tmp_path):
    tools = G.tools(8)
    rules = G.rules(8, 9, seed=11)
    tr = G.trace(rules, tools, 10, seed=13)
    ck = C.make("CA_G")
    comp = ck.setup(rules, tmp_path)
    for T in (0, 4, 10):
        want = oracle.admissible(rules, tr[:T], tools)
        for t in tools:
            st = ck.build(comp, tr[:T])
            ck.make_cold(st, tr[T])
            assert len(st.trace.events) == T  # the probe was undone
            assert ck.verify(st, t) == (t in want)


def test_ca_l_checked_commit(tmp_path):
    tools = G.tools(8)
    rules = G.rules(8, 9, seed=11)
    tr = G.trace(rules, tools, 6, seed=13)
    ck = C.make("CA_L")
    comp = ck.setup(rules, tmp_path)
    st = ck.session(comp)
    for c in tr[:6]:
        ck.commit(st, c, check=True)
    assert ck.admissible(st, tools) == oracle.admissible(rules, tr[:6], tools)


def test_walker_matches_oracle():
    tools = G.tools(16)
    rules = G.rules(16, 48, seed=21)
    import random

    rng = random.Random(0)
    w = G.Walker(rules)
    prefix = []
    for _ in range(60):
        for t in tools:
            assert w.allowed(t) == oracle.allowed(rules, prefix, t)
        c = rng.choice(tools)  # also walks through forbidden calls
        w.step(c)
        prefix.append(c)


@pytest.mark.parametrize("variant", VARIANTS + ["AC_C"])
def test_precm_verdicts(variant, tmp_path):
    tools = G.tools(16)
    rules = G.rules_precm(16, 6, 3, seed=5)
    tr = G.trace(rules, tools, 10, seed=5)
    ck = C.make(variant)
    comp = ck.setup(rules, tmp_path)
    for T in (0, 2, 5, 10):
        st = ck.build(comp, tr[:T])
        assert ck.admissible(st, tools) == oracle.admissible(rules, tr[:T], tools)


def test_ac_c_cache_hits_on_repeat(tmp_path):
    tools = G.tools(8)
    rules = G.rules(8, 9, seed=11)
    tr = G.trace(rules, tools, 6, seed=13)
    ck = C.make("AC_C")
    comp = ck.setup(rules, tmp_path)
    for _ in range(3):
        st = ck.build(comp, tr[:6])
        assert ck.admissible(st, tools) == oracle.admissible(rules, tr[:6], tools)
    s = ck.cache_stats()
    assert s["hits"] == 2 * len(tools) and s["misses"] == len(tools)
