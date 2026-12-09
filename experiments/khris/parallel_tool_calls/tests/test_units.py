"""P1 unit tests: data-flow graph, batch classes on toy contracts, time model (REQUEST §4)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import common  # noqa: E402,F401  (puts vendor/ on sys.path)
from batching import approvable, order_free, orders, rounds_of_turn  # noqa: E402
from budget import breakeven, episode_time, speedup  # noqa: E402
from depgraph import build_graph  # noqa: E402

SPECS = [
    {"name": "A", "parameters": {"properties": {"id": {}, "x": {}}}},
    {"name": "B", "parameters": {"properties": {"id": {}, "a_out": {}}}},
    {"name": "C", "parameters": {"properties": {"b_out": {}, "x": {}}}},
    {"name": "D", "parameters": {"properties": {"id": {}, "x_out": {}}}},
]
OUT = {"A": ["a_out", "x"], "B": ["b_out"], "C": ["c_out"], "D": ["d_out"]}


def graph():
    return build_graph(SPECS, OUT, prompt_fields=["id", "x"], key_field="id")


# --- data-flow graph ---------------------------------------------------------------------


def test_an_input_that_another_tool_outputs_is_a_dependency():
    g = graph()
    assert g.deps("A") == set()
    assert g.deps("B") == {"A"}
    assert g.deps("C") == {"B"}
    assert g.inputs_from("B") == {"a_out": ["A"]}


def test_a_prompt_field_is_never_a_dependency_even_if_a_tool_also_outputs_it():
    # A outputs "x", C takes "x", but "x" is given in the task prompt
    assert "A" not in graph().deps("C")


def test_an_input_nobody_outputs_is_listed_as_unsourced_not_as_a_dependency():
    g = graph()
    assert g.deps("D") == set()
    assert g.unsourced("D") == ["x_out"]


def test_depth_is_the_longest_chain_over_the_calls_present():
    g = graph()
    assert g.depth(["A", "B", "C"]) == 3
    assert g.depth(["A", "D"]) == 1
    # B is absent: C's producer never runs, so C is not held back
    assert g.depth(["A", "C"]) == 1
    assert g.depth([]) == 0


def test_ready_needs_every_present_producer_done():
    g = graph()
    assert g.ready("B", done={"A"}, present={"A", "B"})
    assert not g.ready("B", done=set(), present={"A", "B"})
    assert g.ready("B", done=set(), present={"B"})


def test_independent_means_no_call_feeds_a_sibling():
    g = graph()
    assert g.independent(["A", "D"])
    assert not g.independent(["A", "B"])
    assert g.independent(["A", "C"])  # C depends on B, not on A


# --- batch classes on toy contracts ------------------------------------------------------


def ctl(specs):
    from acorn.controller import Controller

    return Controller(specs)


def call(name, **args):
    return {"name": name, "args": args}


def test_unrelated_calls_are_approvable_and_order_free():
    import acorn

    c = ctl([acorn.action("a").at_most(1), acorn.action("b").at_most(1)])
    batch = [call("a"), call("b")]
    assert approvable(c, batch)
    assert order_free(c, batch)


def test_a_precedence_rule_makes_a_batch_approvable_in_one_order_only():
    import acorn

    c = ctl([acorn.action("b").requires_before("a")])
    assert approvable(c, [call("a"), call("b")])
    assert not approvable(c, [call("b"), call("a")])
    assert not order_free(c, [call("a"), call("b")])


def test_a_call_that_needs_a_siblings_result_is_not_approvable_in_advance():
    import acorn

    c = ctl([acorn.after("a").asserts("a_done"), acorn.action("b").requires("a_done")])
    assert not approvable(c, [call("a"), call("b")])
    assert not order_free(c, [call("a"), call("b")])


def test_a_count_bound_is_seen_across_the_batch():
    import acorn

    c = ctl([acorn.action("a").at_most(1)])
    assert not approvable(c, [call("a", i=1), call("a", i=2)])


def test_classification_commits_nothing():
    import acorn

    c = ctl([acorn.action("a").at_most(1), acorn.action("b").at_most(1)])
    before = (c.symbolic.backend.state_signature(), len(c.symbolic.events))
    order_free(c, [call("a"), call("b")])
    assert (c.symbolic.backend.state_signature(), len(c.symbolic.events)) == before
    assert c.verify(call("a")).allowed


def test_orders_are_all_permutations_up_to_five_calls_and_a_seeded_sample_above():
    assert len(orders(list("abc"), seed=1)) == 6
    assert len(orders(list("abcde"), seed=1)) == 120
    big = orders(list("abcdefg"), seed=1)
    assert len(big) == 202 and big[0] == list("abcdefg") and big[1] == list("gfedcba")
    assert big == orders(list("abcdefg"), seed=1)


def test_rounds_of_a_turn():
    assert rounds_of_turn(0, False) == 0
    assert rounds_of_turn(1, False) == 1
    assert rounds_of_turn(3, True) == 1
    assert rounds_of_turn(3, False) == 3


# --- time model --------------------------------------------------------------------------


def test_time_model_is_llm_time_plus_one_latency_per_round():
    assert episode_time(L=6.0, rounds=4, t=1.0) == pytest.approx(10.0)
    assert speedup(L=6.0, n=8, r=4, t=1.0) == pytest.approx(14.0 / 10.0)
    assert speedup(L=6.0, n=8, r=8, t=5.0) == pytest.approx(1.0)
    assert breakeven(L=6.0, n=8) == pytest.approx(0.75)


def test_speedup_tends_to_n_over_r_as_latency_grows():
    assert speedup(L=6.0, n=8, r=4, t=1e9) == pytest.approx(2.0, rel=1e-6)
