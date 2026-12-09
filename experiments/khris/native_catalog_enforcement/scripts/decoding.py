"""One call per turn (REQUEST §3.1): greedy decoding that stops at the end of the first complete
tool call, the parser for that call, and a tokenizer-only check of the name mask.

``decode_until`` is engine.py's ``Engine.decode`` (copied from KV5) with one change: it also stops
after a token in ``stop_ids`` (``</tool_call>``). Like eos, the stop token is appended but not
computed into the cache. ``cap_hit`` = the budget ran out before eos or a stop token.
"""
from __future__ import annotations

import json
import re
import time

import torch

from engine import NameConstraint

TOOL_OPEN, TOOL_CLOSE = "<tool_call>", "</tool_call>"
_FIRST = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.S)


@torch.no_grad()
def decode_until(engine, kv, logits, max_new, stop_ids, constrain=None, stats=None):
    out = []
    t = time.perf_counter()
    cap = True
    for _ in range(max_new):
        nxt = constrain(out, logits) if constrain is not None else int(torch.argmax(logits))
        out.append(nxt)
        if nxt in engine.eos or nxt in stop_ids:
            cap = False
            break
        hl = engine.compute(kv, torch.tensor([kv.n]), torch.tensor([nxt]))
        kv.n += 1
        logits = engine.logits(hl)
    if stats is not None and hasattr(engine, "_sync"):
        stats.t_decode += engine._sync(t)
    return out, cap


def parse_first_call(text: str):
    """(call {"name", "args"} or None, plain text, parse_error). ``plain`` is the text before
    the first <tool_call> (or the whole text when there is no call)."""
    i = text.find(TOOL_OPEN)
    if i < 0:
        return None, (text.strip() or None), False
    plain = text[:i].strip() or None
    m = _FIRST.search(text, i)
    if not m:
        return None, plain, True
    try:
        obj = json.loads(m.group(1))
        name = obj["name"]
        args = obj.get("arguments", {}) or {}
        if not isinstance(name, str) or not isinstance(args, dict):
            raise TypeError
    except (ValueError, KeyError, TypeError, AttributeError):
        return None, plain, True
    return {"name": name, "args": args}, plain, False


def call_text(name: str, args: dict) -> str:
    """A call written the way the Qwen3 template renders an assistant tool call."""
    return TOOL_OPEN + '\n{"name": "' + name + '", "arguments": ' + json.dumps(args, ensure_ascii=False) + "}\n" + TOOL_CLOSE


def forced_through_mask(tok, target_text: str, allowed: list[str]) -> str:
    """Tokenizer-only mask check: at every position the logits rank the target's next token
    first and every other token after it (by id), and engine.NameConstraint picks the first
    allowed token. Returns the text produced up to and including the first token where the mask
    departed from the target (or the whole target if it never did)."""
    ids = tok(target_text, add_special_tokens=False)["input_ids"]
    vocab = len(tok)
    base = -torch.arange(vocab, dtype=torch.float32) / vocab  # fixed fallback order
    con = NameConstraint(tok, allowed)
    out = []
    for tgt in ids:
        lg = base.clone()
        lg[tgt] = 1.0
        ch = con(out, lg)
        out.append(ch)
        if ch != tgt:
            break
    return tok.decode(out, skip_special_tokens=False)


class LoggingNameConstraint(NameConstraint):
    """NameConstraint that also logs every step where it replaced the unconstrained top token
    (REQUEST A1, mask substitution): position in the output, the text since the last
    <tool_call> before the step (``seg``), the top token's text and the chosen token's text.
    The choice itself is NameConstraint's, unchanged."""

    def __init__(self, tok, allowed):
        super().__init__(tok, allowed)
        self.log = []

    def __call__(self, out_ids, logits):
        top = int(torch.argmax(logits))
        choice = super().__call__(out_ids, logits)
        if choice != top:
            text = self.tok.decode(out_ids, skip_special_tokens=False)
            i = text.rfind(TOOL_OPEN)
            self.log.append({"pos": len(out_ids), "seg": text[i:] if i >= 0 else "",
                             "top": self.tok.decode([top], skip_special_tokens=False),
                             "chosen": self.tok.decode([choice], skip_special_tokens=False)})
        return choice


def continues_name(entry: dict, name: str) -> bool:
    """True if the unconstrained top token at a logged override would have continued writing
    the call name ``name`` (the segment plus the top token is a prefix of the call header, or
    reaches past it)."""
    target = NameConstraint.PREFIX + name + '"'
    seg = entry["seg"] + entry["top"]
    if not seg.startswith(TOOL_OPEN):
        return False
    return target.startswith(seg) or seg.startswith(target)
