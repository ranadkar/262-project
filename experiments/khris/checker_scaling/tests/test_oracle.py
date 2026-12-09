"""Red-first tests for the independent oracle (REQUEST.md §5, G1). Hand-written cases only."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import oracle  # noqa: E402

PREC = {"id": "r0", "tpl": "PREC", "a": "a", "b": "b"}
ATMOST2 = {"id": "r1", "tpl": "ATMOST", "t": "t", "c": 2}
OBL = {"id": "r2", "tpl": "OBL", "a": "a", "b": "b", "g": "g"}


def test_prec_blocks_b_until_a():
    assert not oracle.allowed([PREC], [], "b")
    assert not oracle.allowed([PREC], ["x", "x"], "b")
    assert oracle.allowed([PREC], ["a"], "b")
    assert oracle.allowed([PREC], ["x", "a", "x"], "b")
    assert oracle.allowed([PREC], [], "a")
    assert oracle.allowed([PREC], [], "x")


def test_atmost_counts_prefix():
    assert oracle.allowed([ATMOST2], [], "t")
    assert oracle.allowed([ATMOST2], ["t"], "t")
    assert not oracle.allowed([ATMOST2], ["t", "t"], "t")
    assert not oracle.allowed([ATMOST2], ["t", "x", "t", "x"], "t")
    assert oracle.allowed([ATMOST2], ["t", "t"], "x")


def test_obligation_pending_between_a_and_b():
    assert oracle.allowed([OBL], [], "g")
    assert not oracle.allowed([OBL], ["a"], "g")
    assert not oracle.allowed([OBL], ["a", "x"], "g")
    assert oracle.allowed([OBL], ["a", "b"], "g")
    assert not oracle.allowed([OBL], ["a", "b", "a"], "g")
    assert oracle.allowed([OBL], ["a", "a", "b"], "g")
    assert oracle.allowed([OBL], ["b"], "g")
    assert oracle.allowed([OBL], ["a"], "a")
    assert oracle.allowed([OBL], ["a"], "b")


def test_conjunction_and_admissible_set():
    rules = [PREC, ATMOST2, OBL]
    assert oracle.admissible(rules, [], ["a", "b", "g", "t", "x"]) == ["a", "g", "t", "x"]
    assert oracle.admissible(rules, ["a"], ["a", "b", "g", "t", "x"]) == ["a", "b", "t", "x"]
    assert oracle.admissible(rules, ["a", "b", "t", "t"], ["a", "b", "g", "t", "x"]) == ["a", "b", "g", "x"]


def test_precm_any_alternative():
    r = {"id": "r3", "tpl": "PRECM", "a": ["a1", "a2"], "b": "b"}
    assert not oracle.allowed([r], [], "b")
    assert not oracle.allowed([r], ["x"], "b")
    assert oracle.allowed([r], ["a2"], "b")
    assert oracle.allowed([r], ["a1", "x"], "b")
    assert oracle.allowed([r], [], "a1")
