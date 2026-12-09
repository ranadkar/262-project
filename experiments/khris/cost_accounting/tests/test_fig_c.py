"""Figure C character and token labelling (REQUEST §4)."""
import math

import pytest

import fig_c

W, N, K, V, F, M = "wrapper", "name", "key", "value", "free", "malformed"


def lab(text):
    return "".join({W: "w", N: "n", K: "k", V: "v", F: "f", M: "m"}[c] for c in fig_c.label_chars(text))


def test_single_well_formed_call():
    t = '<tool_call>\n{"name": "Ab", "arguments": {"x": 1, "yy": "hi"}}\n</tool_call>'
    got = lab(t)
    exp = ("w" * len("<tool_call>\n")
           + "w" * len('{"name": "') + "nn" + "w" * len('", "arguments": {')
           + "k" * len('"x":') + "w" + "v" + "w" * len(", ")
           + "k" * len('"yy":') + "w" + "v" * len('"hi"')
           + "w" * len("}}") + "w" * len("\n</tool_call>"))
    assert got == exp


def test_nested_value_is_one_value_span():
    t = '<tool_call>\n{"name": "A", "arguments": {"p": {"q": [1, 2]}}}\n</tool_call>'
    s = lab(t)
    i = t.index('{"q"')
    j = t.index("]}") + 2
    assert set(s[i:j]) == {"v"}
    assert s[t.index('"p":'):t.index('"p":') + 4] == "kkkk"


def test_key_includes_space_before_colon():
    t = '<tool_call>\n{"name": "A", "arguments": {"x" : 1}}\n</tool_call>'
    s = lab(t)
    i = t.index('"x"')
    assert s[i:i + 5] == "kkkkk"


def test_free_text_and_whitespace_between_calls():
    c = '<tool_call>\n{"name": "A", "arguments": {}}\n</tool_call>'
    t = "Sure.\n" + c + "\n" + c
    s = lab(t)
    assert s[:6] == "ffffff"  # "Sure.\n" is not all whitespace -> free text, whitespace included
    k = 6 + len(c)
    assert s[k] == "w"  # the newline between two calls


def test_text_only_turn_is_free_text():
    assert set(lab("The answer is 42.\n")) == {"f"}


def test_unparseable_call_is_malformed():
    t = 'ok <tool_call>\n{"name": "A", "arguments={"x": 1}}\n</tool_call>'
    s = lab(t)
    assert s[:3] == "fff"
    assert set(s[3:]) == {"m"}


def test_unclosed_call_is_malformed_to_end():
    t = '<tool_call>\n{"name": "A", "argu'
    assert set(lab(t)) == {"m"}


def test_non_string_name_is_malformed():
    t = '<tool_call>\n{"name": 5, "arguments": {}}\n</tool_call>'
    assert set(lab(t)) == {"m"}


def test_non_object_arguments_are_a_value():
    t = '<tool_call>\n{"name": "A", "arguments": "{\\"x\\": 1}"}\n</tool_call>'
    s = lab(t)
    i = t.index('"{')
    j = t.index('}"') + 2
    assert set(s[i:j]) == {"v"}


def test_extra_top_level_key_is_value():
    t = '<tool_call>\n{"name": "A", "arguments": {}, "id": 3}\n</tool_call>'
    s = lab(t)
    i = t.index('"id"')
    assert set(s[i:i + len('"id": 3')]) == {"v"}


class FakeTok:
    """Tokens are given as (start, end) spans; ids are dummies."""

    def __init__(self, spans):
        self.spans = spans

    def __call__(self, text, add_special_tokens=False, return_offsets_mapping=True):
        return {"input_ids": list(range(len(self.spans))), "offset_mapping": list(self.spans)}


def test_token_shares_fractional_and_majority():
    labels = [W, W, K, K, K, V]  # 6 chars
    tok = FakeTok([(0, 3), (3, 5), (5, 6)])  # "wwk" | "kk" | "v"
    frac, maj, n = fig_c.token_counts("x" * 6, labels, tok)
    assert n == 3
    assert math.isclose(frac[W], 2 / 3) and math.isclose(frac[K], 1 + 1 / 3) and math.isclose(frac[V], 1)
    assert maj[W] == 1 and maj[K] == 1 and maj[V] == 1


def test_majority_tie_goes_to_first_char():
    labels = [W, K]
    tok = FakeTok([(0, 2)])
    frac, maj, n = fig_c.token_counts("xy", labels, tok)
    assert maj[W] == 1 and maj.get(K, 0) == 0
    assert math.isclose(frac[W], 0.5) and math.isclose(frac[K], 0.5)


def test_empty_span_token_takes_start_char_or_previous():
    labels = [W, V]
    tok = FakeTok([(0, 1), (1, 1), (1, 2), (2, 2)])
    frac, maj, n = fig_c.token_counts("xy", labels, tok)
    assert math.isclose(frac[V], 3) and math.isclose(frac[W], 1)  # (1,1) -> char 1 = V; (2,2) -> previous = V
    assert maj[V] == 3 and maj[W] == 1


@pytest.mark.parametrize("n_out,n_retok,eot", [(11, 10, 1), (256, 256, 0), (256, 255, 1), (100, 100, 1)])
def test_end_of_turn_rule(n_out, n_retok, eot):
    assert fig_c.end_of_turn(n_out, n_retok, max_new=256) == eot


def test_real_tokenizer_round_trip_if_available():
    tok = fig_c.load_tokenizer_4b()
    if tok is None:
        pytest.skip("4B tokenizer not in .runtime")
    t = '<tool_call>\n{"name": "VerifyAircraftClearance", "arguments": {"aircraft_id": "a_00127"}}\n</tool_call>'
    labels = fig_c.label_chars(t)
    frac, maj, n = fig_c.token_counts(t, labels, tok)
    assert math.isclose(sum(frac.values()), n)
    assert sum(maj.values()) == n
    assert frac[N] > 0 and frac[K] > 0 and frac[V] > 0
