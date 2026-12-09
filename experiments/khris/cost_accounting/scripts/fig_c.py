"""Figure C: output tokens fixed by the grammar, KV4 (REQUEST §4).

Characters of each decoded turn are labelled (wrapper / name / key / value / free / malformed), then
the turn is re-tokenized with the cell's tokenizer and every token is assigned to the labels of its
characters (fractional = primary, majority = sensitivity). The end-of-turn token is its own category.
"""
from __future__ import annotations

import json
import re

W, N, K, V, F, M, EOT = "wrapper", "name", "key", "value", "free", "malformed", "end_of_turn"
CATS = [W, N, K, V, F, M, EOT]
OPEN, CLOSE = "<tool_call>", "</tool_call>"
_CALL = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.S)
_WS = re.compile(r"\s*")
_dec = json.JSONDecoder()


def _ws(s, i):
    return _WS.match(s, i).end()


def _object_spans(s, i):
    """Parse a JSON object starting at s[i] == '{'. Returns (end, [(k0, colon_end, v0, v1, key, value)])."""
    if s[i] != "{":
        raise ValueError("not an object")
    i = _ws(s, i + 1)
    items = []
    if s[i] == "}":
        return i + 1, items
    while True:
        k0 = i
        key, i = _dec.raw_decode(s, i)
        if not isinstance(key, str):
            raise ValueError("key")
        i = _ws(s, i)
        if s[i] != ":":
            raise ValueError("colon")
        colon_end = i + 1
        v0 = _ws(s, colon_end)
        val, v1 = _dec.raw_decode(s, v0)
        items.append((k0, colon_end, v0, v1, key, val))
        i = _ws(s, v1)
        if s[i] == ",":
            i = _ws(s, i + 1)
            continue
        if s[i] == "}":
            return i + 1, items
        raise ValueError("separator")


def _label_blob(blob: str, labels: list, off: int) -> bool:
    """Label a tool-call JSON blob in place (labels already set to wrapper). False if not well formed."""
    try:
        obj = json.loads(blob)
        if not isinstance(obj, dict) or not isinstance(obj["name"], str):
            return False
        start = _ws(blob, 0)
        end, items = _object_spans(blob, start)
        if _ws(blob, end) != len(blob):
            return False
    except (ValueError, KeyError, TypeError, IndexError):
        return False

    def put(a, b, cat):
        for j in range(off + a, off + b):
            labels[j] = cat

    for k0, colon_end, v0, v1, key, val in items:
        if key == "name" and isinstance(val, str):
            put(v0 + 1, v1 - 1, N)  # name characters; quotes stay wrapper
        elif key == "arguments":
            if isinstance(val, dict):
                _, inner = _object_spans(blob, v0)
                for ik0, icolon, iv0, iv1, _k, _v in inner:
                    put(ik0, icolon, K)
                    put(iv0, iv1, V)
            else:
                put(v0, v1, V)
        else:
            put(k0, v1, V)
    return True


def label_chars(text: str) -> list:
    n = len(text)
    labels = [None] * n
    spans = []  # tool-call character spans (start, end)
    pos = 0
    for m in _CALL.finditer(text):
        spans.append((m.start(), m.end()))
        for j in range(m.start(), m.end()):
            labels[j] = W
        if not _label_blob(m.group(1), labels, m.start(1)):
            for j in range(m.start(), m.end()):
                labels[j] = M
        pos = m.end()
    # an opening tag with no closing tag after it: malformed to the end
    k = text.find(OPEN, pos)
    if k >= 0:
        spans.append((k, n))
        for j in range(k, n):
            labels[j] = M
    spans.sort()
    # outside segments
    i = 0
    while i < n:
        if labels[i] is not None:
            i += 1
            continue
        j = i
        while j < n and labels[j] is None:
            j += 1
        seg = text[i:j]
        touches = any(e == i or s == j for s, e in spans)
        cat = W if (seg.strip() == "" and touches) else F
        for t in range(i, j):
            labels[t] = cat
        i = j
    return labels


def token_counts(text: str, labels: list, tok):
    """(fractional counts, majority counts, n_tokens) for the re-tokenized text."""
    enc = tok(text, add_special_tokens=False, return_offsets_mapping=True)
    offs = enc["offset_mapping"]
    frac, maj = {}, {}
    n = len(labels)
    for a, b in offs:
        a, b = int(a), int(b)
        if b <= a:
            idx = a if a < n else n - 1
            cats = [labels[idx]] if n else [F]
        else:
            cats = labels[a:b]
        for c in cats:
            frac[c] = frac.get(c, 0.0) + 1.0 / len(cats)
        cnt = {}
        for c in cats:
            cnt[c] = cnt.get(c, 0) + 1
        best = max(cnt.values())
        winner = next(c for c in cats if cnt[c] == best)  # first character's category among the tied
        maj[winner] = maj.get(winner, 0) + 1
    return frac, maj, len(offs)


def end_of_turn(n_out: int, n_retok: int, max_new: int = 256) -> int:
    if n_out < max_new:
        return 1
    return 1 if n_retok + 1 == max_new else 0


def load_tokenizer_4b():
    from common import TOKENIZER_4B

    if not (TOKENIZER_4B / "tokenizer.json").exists():
        return None
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(str(TOKENIZER_4B))


def cell_row(cell: dict, tok, max_new: int = 256) -> dict:
    frac = {c: 0.0 for c in CATS}
    maj = {c: 0 for c in CATS}
    n_dec = mismatch = absdiff = n_out_total = 0
    for e in cell["episodes"]:
        if e.get("error"):
            continue
        for d in e["decisions"]:
            n_dec += 1
            text = d["text"]
            labels = label_chars(text)
            f, m, nt = token_counts(text, labels, tok) if text else ({}, {}, 0)
            eot = end_of_turn(d["n_out"], nt, max_new)
            for c, v in f.items():
                frac[c] += v
            for c, v in m.items():
                maj[c] += v
            frac[EOT] += eot
            maj[EOT] += eot
            n_out_total += d["n_out"]
            diff = nt + eot - d["n_out"]
            mismatch += diff != 0
            absdiff += abs(diff)
    total = sum(frac.values())
    row = {"exp": "KV4", "cell": cell["cell"], "n_decisions": n_dec, "n_out_logged": n_out_total,
           "n_tokens_retok_plus_eot": total, "fidelity_mismatch_decisions": mismatch,
           "fidelity_mismatch_rate": mismatch / n_dec if n_dec else None, "fidelity_abs_token_diff": absdiff}
    for c in CATS:
        row[f"share_{c}"] = frac[c] / total
        row[f"share_{c}_majority"] = maj[c] / total
    for suf, src in (("", frac), ("_majority", maj)):
        row["S1_wrapper_keys" + suf] = (src[W] + src[K]) / total
        row["S2_wrapper_names_keys" + suf] = (src[W] + src[N] + src[K]) / total
        no_eot = total - src[EOT]
        row["S1_wrapper_keys_no_eot" + suf] = (src[W] + src[K]) / no_eot
        row["S2_wrapper_names_keys_no_eot" + suf] = (src[W] + src[N] + src[K]) / no_eot
    return row
