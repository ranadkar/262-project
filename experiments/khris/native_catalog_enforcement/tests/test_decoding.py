"""Stop at the first complete call, parse it, and the tokenizer-only mask check."""
import torch

import decoding as D


class StubEngine:
    """Feeds a fixed token sequence through decode_until: logits always favour the next one."""

    def __init__(self, seq, vocab=200, eos=199):
        self.seq, self.vocab, self.eos, self.i = seq, vocab, {eos}, 0

    def _lg(self):
        lg = torch.zeros(self.vocab)
        lg[self.seq[min(self.i, len(self.seq) - 1)]] = 1.0
        return lg

    def compute(self, kv, idx, ids, stats=None):
        self.i += 1
        return None

    def logits(self, h):
        return self._lg()


class KV:
    n = 0


def test_decode_stops_at_close_tag():
    e = StubEngine([5, 6, 7, 9, 8, 8])
    out, cap = D.decode_until(e, KV(), e._lg(), max_new=10, stop_ids={9})
    assert out == [5, 6, 7, 9] and cap is False


def test_decode_cap():
    e = StubEngine([5] * 50)
    out, cap = D.decode_until(e, KV(), e._lg(), max_new=8, stop_ids={9})
    assert len(out) == 8 and cap is True


def test_decode_eos_is_not_cap():
    e = StubEngine([5, 199])
    out, cap = D.decode_until(e, KV(), e._lg(), max_new=8, stop_ids={9})
    assert out == [5, 199] and cap is False


def test_parse_first_call():
    txt = 'ok\n<tool_call>\n{"name": "a", "arguments": {"x": 1}}\n</tool_call>'
    call, plain, err = D.parse_first_call(txt)
    assert call == {"name": "a", "args": {"x": 1}} and plain == "ok" and err is False
    call, plain, err = D.parse_first_call('<tool_call>\n{"name": "a", "arguments": {"x": }\n</tool_call>')
    assert call is None and err is True
    call, plain, err = D.parse_first_call("just text")
    assert call is None and err is False and plain == "just text"


def test_forced_mask_check(tok):
    allowed = ["login_user", "exit_conversation"]
    good = D.call_text("login_user", {"username": "a"})
    assert D.forced_through_mask(tok, good, allowed) == good
    bad = D.call_text("transfer_funds", {"username": "a"})
    got = D.forced_through_mask(tok, bad, allowed)
    assert got != bad and not got.startswith('<tool_call>\n{"name": "transfer_funds"')


def test_logging_mask_records_overrides(tok):
    """A1 measure: the mask logs every step where it replaced the unconstrained top token."""
    import torch

    from engine import NameConstraint

    allowed = ["transfer_title", "login_user"]
    con = D.LoggingNameConstraint(tok, allowed)
    assert isinstance(con, NameConstraint)
    target = tok(D.call_text("transfer_funds", {"a": 1}), add_special_tokens=False)["input_ids"]
    vocab = len(tok)
    base = -torch.arange(vocab, dtype=torch.float32) / vocab
    out = []
    for t in target[:8]:
        lg = base.clone()
        lg[t] = 1.0
        out.append(con(out, lg))
    assert con.log, "an override was expected"
    first = con.log[0]
    assert set(first) == {"pos", "seg", "top", "chosen"}
    seg_top = first["seg"] + first["top"]
    assert ('<tool_call>\n{"name": "transfer_funds"').startswith(seg_top) or seg_top.startswith('<tool_call>\n{"name": "transfer_f')
    assert D.continues_name(first, "transfer_funds") is True
    assert D.continues_name(first, "login_user") is False
