"""KV3 unit tests. The composition tests use a tiny random-weight Qwen3 on CPU (real
tokenizer and chat template, no 4B weights)."""

import sys
from pathlib import Path

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from common import check_vendor, load_tokenizer  # noqa: E402
from compose import ModuleCache, align, compose, layout  # noqa: E402
from engine import Engine  # noqa: E402

TOOLS = [
    {"name": "alpha", "description": "first", "parameters": {"type": "object", "properties": {"x": {"type": "string"}}}},
    {"name": "beta", "description": "second", "parameters": {"type": "object", "properties": {}}},
    {"name": "gamma", "description": "third", "parameters": {"type": "object", "properties": {"n": {"type": "integer"}}}},
]
M0 = [{"role": "user", "content": "Process item A-1 and report back."}]


def turn(name, args, result, cid):
    return [
        {"role": "assistant", "content": None, "tool_calls": [{"id": cid, "name": name, "args": args}]},
        {"role": "tool", "tool_call_id": cid, "name": name, "content": result},
    ]


M1 = M0 + turn("alpha", {"x": "A-1"}, '{"ok": true, "score": 7}', "c1")
M2 = M1 + turn("beta", {}, '{"ok": true, "next": "gamma"}', "c2")


@pytest.fixture(scope="module")
def tok():
    return load_tokenizer()


@pytest.fixture(scope="module")
def E(tok):
    from transformers import Qwen3Config, Qwen3ForCausalLM

    torch.manual_seed(0)
    cfg = Qwen3Config(vocab_size=len(tok), hidden_size=64, intermediate_size=128, num_hidden_layers=2,
                      num_attention_heads=4, num_key_value_heads=2, head_dim=16, tie_word_embeddings=True)
    return Engine(Qwen3ForCausalLM(cfg).eval(), tok)


@pytest.fixture(scope="module")
def chain(tok):
    return [layout(tok, "SYS", M0, TOOLS[:2]), layout(tok, "SYS", M1, TOOLS[1:2]),
            layout(tok, "SYS", M2, TOOLS[2:])]


def test_vendor_imports_are_local():
    check_vendor()


def test_closedloop_modes():
    from closedloop import MODES

    assert MODES["EPIC128_H"] == ("H", "epic:128")
    assert MODES["EXACT_H"] == ("H", "cb_all")
    assert MODES["PC_H"] == ("H", "none") and MODES["CB15_H"] == ("H", "cb:0.15")


@pytest.mark.parametrize("rep", ["none", "epic:4", "cb:0.5"])
def test_compose_never_reads_stale_slots_beyond_prompt(E, chain, rep):
    P, C = chain[0], chain[1]
    stale, lg = E.prefill_full(P.ids, max_new=8)
    E.decode(stale, lg, max_new=8)  # generated tokens now sit in slots >= P.n
    stale.K[:, :, P.n :] = float("nan")
    stale.V[:, :, P.n :] = float("nan")
    kv, lgc, _, _ = compose(E, stale, align(P, C), "H", rep, ModuleCache(E), 8)
    assert torch.isfinite(lgc).all() and torch.isfinite(kv.K[:, :, : C.n]).all()


def test_chained_exact_composition_equals_full(E, chain):
    """cb_all twice along a chain reproduces a FULL prefill of the last prompt."""
    mods = ModuleCache(E)
    stale, _ = E.prefill_full(chain[0].ids, 8)
    kv1, _, _, _ = compose(E, stale, align(chain[0], chain[1]), "H", "cb_all", mods, 8)
    kv2, lg2, _, _ = compose(E, kv1, align(chain[1], chain[2]), "H", "cb_all", mods, 8)
    ref_kv, ref_lg = E.prefill_full(chain[2].ids, 8)
    n = chain[2].n
    assert torch.allclose(lg2, ref_lg, atol=1e-4)
    assert torch.allclose(kv2.K[:, :, :n], ref_kv.K[:, :, :n], atol=1e-4)


def test_chained_reuse_without_repair_differs_from_full(E, chain):
    """Sanity: the chain really is stale when nothing is repaired."""
    mods = ModuleCache(E)
    stale, _ = E.prefill_full(chain[0].ids, 8)
    kv1, _, _, _ = compose(E, stale, align(chain[0], chain[1]), "H", "none", mods, 8)
    _, lg2, _, _ = compose(E, kv1, align(chain[1], chain[2]), "H", "none", mods, 8)
    _, ref_lg = E.prefill_full(chain[2].ids, 8)
    assert not torch.allclose(lg2, ref_lg, atol=1e-4)


def test_track_records_repaired_slots(E, chain):
    P, C = chain[0], chain[1]
    pair = align(P, C)
    stale, _ = E.prefill_full(P.ids, 8)
    t = []
    compose(E, stale, pair, "H", "epic:4", ModuleCache(E), 8, track=t)
    assert t == list(range(pair.h_cur, pair.h_cur + 4))
    t = []
    compose(E, stale, pair, "H", "cb:0.5", ModuleCache(E), 8, track=t)
    assert len(t) == round(0.5 * pair.h_len) and all(pair.h_cur <= x < pair.d_start for x in t)
    t = []
    compose(E, stale, pair, "H", "none", ModuleCache(E), 8, track=t)
    assert t == []


def test_track_does_not_change_output(E, chain):
    P, C = chain[0], chain[1]
    pair = align(P, C)
    stale, _ = E.prefill_full(P.ids, 8)
    _, a, _, _ = compose(E, stale, pair, "H", "cb:0.5", ModuleCache(E), 8)
    _, b, _, _ = compose(E, stale, pair, "H", "cb:0.5", ModuleCache(E), 8, track=[])
    assert torch.equal(a, b)


def test_list_changes():
    from tfchain import list_changes

    names = [["a", "b"], ["c"], ["c"], ["d"], ["a"]]
    assert list_changes(names, 0, 1) == 1
    assert list_changes(names, 1, 2) == 0
    assert list_changes(names, 0, 4) == 3
    assert list_changes(names, 4, 4) == 0


def test_analysis_helpers():
    from analysis import boot, decide, fmt, mcnemar_exact, wilson

    assert fmt(0, 0) == "n/a (n=0)" and wilson(0, 0) is None
    assert fmt(3, 4) == "3/4 = 0.750"
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(0, 6) == round(2 / 2**6, 4)
    assert mcnemar_exact(5, 5) == 1.0
    assert decide([0.1, 0.3], [-0.1, 0.1], [-0.2, -0.1]) == "H-prop supported"
    assert decide([-0.1, 0.1], [0.1, 0.3], [-0.2, -0.1]) == "H-comp supported"
    assert decide([-0.1, 0.1], [0.1, 0.3], [-0.2, 0.1]).startswith("other")
    assert decide([0.05, 0.3], [0.01, 0.2], None) == "both contribute"
    assert decide([-0.1, 0.1], [-0.1, 0.2], None) == "cannot separate at n=60"
    ci = boot(list(range(10)), lambda s: sum(s) / len(s), B=200)
    assert ci[0] <= 4.5 <= ci[1]
