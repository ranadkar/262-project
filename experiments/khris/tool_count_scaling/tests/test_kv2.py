"""Unit tests that need only the tokenizer (no model weights)."""

import sys
from pathlib import Path

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from common import canon, load_tokenizer, parse_calls, render, segments  # noqa: E402
from compose import align, layout, lcp  # noqa: E402
from engine import NameConstraint, cacheblend_selector  # noqa: E402

TOOLS = [
    {"name": "alpha", "description": "first", "parameters": {"type": "object", "properties": {"x": {"type": "string"}}}},
    {"name": "beta", "description": "second", "parameters": {"type": "object", "properties": {}}},
    {"name": "gamma", "description": "third", "parameters": {"type": "object", "properties": {"n": {"type": "integer"}}}},
]
MSGS = [{"role": "user", "content": "Process item A-1."}]


@pytest.fixture(scope="module")
def tok():
    return load_tokenizer()


def test_parse_calls():
    calls, plain, err = parse_calls('<tool_call>\n{"name": "alpha", "arguments": {"x": "1"}}\n</tool_call>')
    assert calls == [{"name": "alpha", "args": {"x": "1"}}] and plain is None and not err
    calls, plain, err = parse_calls("Done. Final answer.")
    assert calls == [] and plain == "Done. Final answer." and not err
    calls, _, err = parse_calls('<tool_call>\n{"name": "alpha", "argu')
    assert calls == [] and err


def test_canon_ignores_key_order():
    a = [{"name": "t", "args": {"a": 1, "b": 2}}]
    b = [{"name": "t", "args": {"b": 2, "a": 1}}]
    assert canon(a) == canon(b)


def test_segments_cover_tool_lines(tok):
    text = render(tok, "SYS", MSGS, TOOLS)
    seg = segments(text, TOOLS)
    assert text[seg["S"][1] - len("<tools>\n") : seg["S"][1]] == "<tools>\n"
    assert len(seg["T"]) == 3 and text[seg["R"][0] :].startswith("</tools>")


def test_layout_has_no_straddles_and_align(tok):
    prev_msgs = MSGS
    cur_msgs = MSGS + [
        {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "name": "alpha", "args": {"x": "A-1"}}]},
        {"role": "tool", "tool_call_id": "c1", "name": "alpha", "content": '{"ok": true}'},
    ]
    P = layout(tok, "SYS", prev_msgs, TOOLS[:1])
    C = layout(tok, "SYS", cur_msgs, TOOLS[1:])
    pair = align(P, C)
    assert pair.h_len == P.n - P.r_start
    assert C.ids[pair.h_cur : pair.d_start] == P.ids[P.r_start :]
    # differs inside the first tool line (lines share the '{"type": "function", ...' prefix)
    assert P.s_end <= lcp(P.ids, C.ids) < P.tool_spans[0][1]


def test_align_rejects_changed_system(tok):
    P = layout(tok, "SYS one", MSGS, TOOLS[:1])
    C = layout(tok, "SYS two", MSGS, TOOLS[:1])
    with pytest.raises(ValueError):
        align(P, C)


def test_cacheblend_selector_picks_largest_deviation():
    old = torch.zeros(2, 10, 4)
    new = torch.zeros(2, 10, 4)
    new[:, 3] = 5.0
    new[:, 7] = 1.0
    keep = cacheblend_selector(0.2)(old, old, new, new)
    assert keep.tolist() == [i in (3, 7) for i in range(10)]


def test_name_constraint_masks_disallowed_name(tok):
    con = NameConstraint(tok, ["beta"])
    prefix = tok('<tool_call>\n{"name": "', add_special_tokens=False)["input_ids"]
    logits = torch.zeros(len(tok))
    bad = tok("alpha", add_special_tokens=False)["input_ids"][0]
    logits[bad] = 10.0
    # KV4: give the allowed name a clear second place; with all-zero ties the winner depended
    # on the platform's argsort tie order (Linux picked "<tool_call>", which the mask allows).
    logits[tok("beta", add_special_tokens=False)["input_ids"][0]] = 1.0
    nxt = con(prefix, logits)
    assert nxt != bad and con.masked_steps == 1
    assert "beta".startswith(tok.decode([nxt]).strip('"')[:1]) or tok.decode([nxt]).startswith("b")
