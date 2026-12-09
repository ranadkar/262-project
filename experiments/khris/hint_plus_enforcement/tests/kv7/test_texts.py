"""KV7 step 2: the fixed texts equal REQUEST §3.3 character for character (written before texts.py)."""
import re
from pathlib import Path

import texts as T

REQ = Path(__file__).resolve().parents[1] / "REQUEST.md"


def _blocks():
    s = REQ.read_text()
    sec = s[s.index("Fixed texts"): s.index("### 3.4")]
    blocks = re.findall(r"``` (.*?) ```", sec, re.S)
    assert len(blocks) == 4, blocks
    return [b.replace("\\n", "\n") for b in blocks]


def test_texts_equal_request():
    bare, guide, hint, append = _blocks()
    assert T.BARE == bare
    assert T.GUIDE == guide
    assert T.HINT == hint
    assert T.APPEND.replace("{lines}", "{one JSON line per tool}") == append


def test_text_functions_fill_placeholders():
    assert T.bare("x") == "`x` was blocked: the procedure requires other calls before it."
    g = T.guidance("x", "- `a`(u)")
    assert g.startswith("`x` was blocked. Before calling `x`,") and "\n- `a`(u)\nMake these calls, then call `x` again." in g
    assert T.hint("goal", "- `a`(u)").endswith(":\n- `a`(u)")
    a = T.append_text([{"name": "a", "description": "d", "parameters": {"type": "object", "properties": {}}},
                       {"name": "b", "description": "e", "parameters": {"type": "object", "properties": {}}}])
    lines = a.split("\n")
    assert lines[0] == "New tools are now available:" and lines[1] == "<tools>" and lines[-1] == "</tools>"
    assert len(lines) == 5 and lines[2].startswith('{"type": "function", "function": {"name": "a"')
