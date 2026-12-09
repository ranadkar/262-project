"""The fixed texts of KV7 REQUEST §3.3 (bare refusal, guidance, step-0 hint, append message).
Not tuned on any episode; tests/test_texts.py checks them against REQUEST.md character for character."""
from __future__ import annotations

import arms as A

BARE = "`{tool}` was blocked: the procedure requires other calls before it."
GUIDE = ("`{tool}` was blocked. Before calling `{tool}`, the procedure still requires these calls "
         "(arguments are named by the request's fields):\n{duties}\nMake these calls, then call `{tool}` again.")
HINT = "Before calling `{goal}`, the procedure requires these calls (arguments are named by the request's fields):\n{duties}"
APPEND = "New tools are now available:\n<tools>\n{lines}\n</tools>"


def bare(tool: str) -> str:
    return BARE.format(tool=tool)


def guidance(tool: str, duties: str) -> str:
    return GUIDE.format(tool=tool, duties=duties)


def hint(goal: str, duties: str) -> str:
    return HINT.format(goal=goal, duties=duties)


def append_text(schemas: list[dict]) -> str:
    """One JSON line per tool, the form the Qwen3 template writes in its <tools> header (KV6's
    arms.tool_json), in the order given."""
    return APPEND.format(lines="\n".join(A.tool_json(s) for s in schemas))
