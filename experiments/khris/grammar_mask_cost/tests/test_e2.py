"""Unit checks for E2 semantics and the exact encoder."""
import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest  # noqa: E402
import xgrammar as xgr  # noqa: E402
from xgrammar.testing import _is_grammar_accept_string as accepts  # noqa: E402

from e2_encoders import _no_secret_rules, grammar  # noqa: E402
from e2_semantics import ParseError, allowed_constraints, parse_call, reference, render  # noqa: E402


def test_no_secret_automaton_is_exact_on_all_short_strings():
    g = xgr.Grammar.from_ebnf('root ::= "\\"" b0\n' + _no_secret_rules() + "\n")
    for n in range(0, 8):
        for chars in itertools.product("SECRTx", repeat=n):
            s = "".join(chars)
            assert accepts(g, f'"{s}"') == ("SECRET" not in s), s


@pytest.mark.parametrize("text,reason", [
    ('{"name": "transfer_funds", "arguments": {"amount": 1, "amount": 2, "to": "A"}}', "duplicate"),
    ('{"name": "transfer_funds", "arguments": {"amount": 1.0, "to": "A"}}', "integer"),
    ('{"name": "transfer_funds", "arguments": {"amount": true, "to": "A"}}', "integer"),
    ('{"name": "verify_identity", "arguments": {}} x', "invalid json"),
    ('{"name": "transfer_funds", "arguments": {"amount": NaN, "to": "A"}}', "non-finite"),
])
def test_strict_parser_rejects(text, reason):
    with pytest.raises(ParseError, match=reason):
        parse_call(text)


def test_unescaped_recipient_is_the_same_value():
    assert parse_call('{"name": "transfer_funds", "arguments": {"amount": 1, "to": "\\u0041"}}') == \
        ("transfer_funds", 1, "A")


def test_cap_zero_masks_transfer():
    spec = dict(family="parameters", quota=2, amount_cap=0, recipient="A")
    assert "transfer_funds" not in allowed_constraints(spec, (True, False, 0))


def test_exact_encoder_matches_reference_on_pairs():
    spec = dict(family="pairs", quota=2, amount_cap=5, recipient="A")
    state = (True, False, 0)
    g = grammar(allowed_constraints(spec, state), "ebnf_exact")
    for amount in range(0, 7):
        for to in "AB":
            text = render(("transfer_funds", amount, to))
            assert accepts(g, text) == reference(spec, state, text)[0], text
