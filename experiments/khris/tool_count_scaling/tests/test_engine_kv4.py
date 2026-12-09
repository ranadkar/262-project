"""Exact prefix-KV reuse (PLAN Task 5) on a tiny random Qwen3 (fp32, CPU)."""

import sys
from pathlib import Path

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from common import load_tokenizer  # noqa: E402
from engine import Engine  # noqa: E402


DEVICES = ["cpu"] + (["mps"] if torch.backends.mps.is_available() else []) + (["cuda"] if torch.cuda.is_available() else [])


@pytest.fixture(scope="module", params=DEVICES)
def tiny(request):
    from transformers import Qwen3Config, Qwen3ForCausalLM

    from common import setup_device

    setup_device(request.param)
    tok = load_tokenizer()
    torch.manual_seed(0)
    cfg = Qwen3Config(vocab_size=len(tok), hidden_size=64, intermediate_size=128, num_hidden_layers=2,
                      num_attention_heads=4, num_key_value_heads=2, head_dim=16, tie_word_embeddings=True)
    return Engine(Qwen3ForCausalLM(cfg).eval().to(request.param), tok, q_chunk=8)


def ids_of(E, text):
    return E.tok(text, add_special_tokens=False)["input_ids"]


def test_reuse_equals_full(tiny):
    E = tiny
    ids1 = ids_of(E, "<|im_start|>user\nfirst prompt with some tokens<|im_end|>\n<|im_start|>assistant\n")
    kv1, lg1 = E.prefill_full(ids1, max_new=6)
    out1 = E.decode(kv1, lg1, max_new=6)
    prev_ids = ids1 + out1[: kv1.n - len(ids1)]
    ids2 = prev_ids + ids_of(E, "<|im_end|>\n<|im_start|>user\nmore<|im_end|>\n<|im_start|>assistant\n")
    kv, lg, lcp = E.prefill_reuse(kv1, prev_ids, ids2, max_new=6)
    kvf, lgf = E.prefill_full(ids2, max_new=6)
    assert lcp == len(prev_ids)
    assert torch.allclose(lg, lgf, atol=1e-5)
    assert E.decode(kv, lg, max_new=6) == E.decode(kvf, lgf, max_new=6)


def test_reuse_full_overlap(tiny):
    E = tiny
    ids = ids_of(E, "<|im_start|>user\nsame prompt again<|im_end|>\n<|im_start|>assistant\n")
    kv1, _ = E.prefill_full(ids, max_new=4)
    kv, lg, lcp = E.prefill_reuse(kv1, ids, ids, max_new=4)
    _, lgf = E.prefill_full(ids, max_new=4)
    assert lcp == len(ids) - 1
    assert torch.allclose(lg, lgf, atol=1e-5)


def test_reuse_no_overlap(tiny):
    E = tiny
    a = ids_of(E, "alpha beta gamma")
    b = ids_of(E, "zeta eta theta iota")
    kv1, _ = E.prefill_full(a, max_new=4)
    kv, lg, lcp = E.prefill_reuse(kv1, a, b, max_new=4)
    _, lgf = E.prefill_full(b, max_new=4)
    assert lcp == 0 and torch.allclose(lg, lgf, atol=1e-5)


def test_reuse_none(tiny):
    E = tiny
    b = ids_of(E, "zeta eta theta iota")
    kv, lg, lcp = E.prefill_reuse(None, [], b, max_new=4)
    _, lgf = E.prefill_full(b, max_new=4)
    assert lcp == 0 and kv.n == len(b) and torch.allclose(lg, lgf, atol=1e-5)


def test_reuse_does_not_mutate_prev(tiny):
    E = tiny
    a = ids_of(E, "alpha beta gamma delta")
    kv1, _ = E.prefill_full(a, max_new=4)
    before = kv1.K.clone()
    E.prefill_reuse(kv1, a, a[:2] + ids_of(E, " omega"), max_new=4)
    assert torch.equal(kv1.K[:, :, : len(a)], before[:, :, : len(a)])


def test_stats_count_only_suffix(tiny):
    from engine import Stats

    E = tiny
    a = ids_of(E, "alpha beta gamma delta epsilon")
    kv1, _ = E.prefill_full(a, max_new=4)
    st = Stats()
    _, _, lcp = E.prefill_reuse(kv1, a, a + ids_of(E, " omega"), max_new=4, stats=st)
    assert st.token_layers == (len(a + ids_of(E, " omega")) - lcp) * E.L
