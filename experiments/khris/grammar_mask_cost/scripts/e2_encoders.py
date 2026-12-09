"""E2 grammar encoders: constraint spec (from e2_semantics.allowed_constraints) -> grammar.

Four encoders, ordered from weakest to strongest claim:
    names_only        allowed tool names; arguments only follow the base tool schema
    schema_naive      JSON Schema; correlated fields as independent per-field enums;
                      "must not contain SECRET" as a negative-lookahead pattern
    schema_structured JSON Schema; correlated fields as anyOf of whole objects;
                      body still a negative-lookahead pattern (isolates that one issue)
    ebnf_exact        hand-built EBNF; anyOf for pairs; "no SECRET" as a KMP automaton
                      over unescaped JSON string characters (bodies needing escapes are
                      denied: a deliberate, measured false-deny region)
All encoders emit the canonical serialization of e2_semantics.render (separators ", ", ": ",
fixed key order). Strings in other layouts are expected false rejects, reported separately.
"""
from __future__ import annotations

import json

import xgrammar as xgr

from e2_semantics import PAIRS, RECIPIENTS

ENCODERS = ("names_only", "schema_naive", "schema_structured", "ebnf_exact")
NO_SECRET_LOOKAHEAD = "^(?!.*SECRET).*$"


def _obj(name, props, required):
    return {"type": "object",
            "properties": {"name": {"const": name},
                           "arguments": {"type": "object", "properties": props,
                                         "required": required, "additionalProperties": False}},
            "required": ["name", "arguments"], "additionalProperties": False}


def _transfer_schemas(c, encoder):
    base_to = {"enum": list(RECIPIENTS)}
    if encoder == "names_only" or c["mode"] == "free":
        return [_obj("transfer_funds", {"amount": {"type": "integer", "minimum": 0}, "to": base_to},
                     ["amount", "to"])]
    if c["mode"] == "range":
        return [_obj("transfer_funds", {"amount": {"type": "integer", "minimum": c["lo"],
                                                   "maximum": c["hi"]},
                                        "to": {"enum": [c["to"]]}}, ["amount", "to"])]
    # pairs
    if encoder == "schema_naive":
        lo = min(v[0] for v in PAIRS.values())
        hi = max(v[1] for v in PAIRS.values())
        return [_obj("transfer_funds", {"amount": {"type": "integer", "minimum": lo, "maximum": hi},
                                        "to": {"enum": sorted(PAIRS)}}, ["amount", "to"])]
    return [_obj("transfer_funds", {"amount": {"type": "integer", "minimum": lo, "maximum": hi},
                                    "to": {"enum": [to]}}, ["amount", "to"])
            for to, (lo, hi) in sorted(PAIRS.items())]


def json_schema(constraints: dict, encoder: str) -> dict:
    alts = []
    for tool in ("verify_identity", "read_file", "finish"):
        if tool in constraints:
            alts.append(_obj(tool, {}, []))
    if "send_email" in constraints:
        body = {"type": "string"}
        if constraints["send_email"]["body"] == "no_SECRET" and encoder != "names_only":
            body = {"type": "string", "pattern": NO_SECRET_LOOKAHEAD}
        alts.append(_obj("send_email", {"body": body}, ["body"]))
    if "transfer_funds" in constraints:
        alts += _transfer_schemas(constraints["transfer_funds"], encoder)
    return {"anyOf": alts}


# ---------------------------------------------------------------- EBNF (exact encoder)
_CH = r'[^\0-\x1f\"\\]'           # one unescaped JSON string character


def _no_secret_rules() -> str:
    """KMP automaton for strings that do not contain "SECRET".

    State k = length of the longest suffix that is a prefix of SECRET. Because 'S' occurs
    only at position 0 of the pattern, every mismatch falls back to state 1 on 'S', else 0.
    Escapes are excluded on purpose: "\\u0053ECRET" would otherwise smuggle the word in.
    """
    pat = "SECRET"
    lines = []
    for k in range(len(pat)):
        nxt = pat[k]
        alts = ['"\\""']                              # closing quote: string ends
        alts.append(f'"{nxt}" b{k + 1}' if k + 1 < len(pat) else None)
        if nxt != "S":
            alts.append('"S" b1')
        excl = "".join(sorted({"S", nxt}))
        alts.append(f'[^\\0-\\x1f\\"\\\\{excl}] b0')
        lines.append(f"b{k} ::= " + " | ".join(a for a in alts if a))
    return "\n".join(lines)


def _int_range(lo, hi):
    return " | ".join(f'"{n}"' for n in range(lo, hi + 1))


def ebnf(constraints: dict) -> str:
    sep, kv = '", "', '": "'
    alts, extra = [], []

    def call(name, args_rule):
        return f'"{{\\"name\\": \\"{name}\\", \\"arguments\\": " {args_rule} "}}"'

    for tool in ("verify_identity", "read_file", "finish"):
        if tool in constraints:
            alts.append(call(tool, '"{}"'))
    if "send_email" in constraints:
        if constraints["send_email"]["body"] == "no_SECRET":
            body = '"\\"" b0'
            extra.append(_no_secret_rules())
        else:
            body = "anystr"
            extra.append(f'anystr ::= "\\"" ({_CH} | "\\\\" ([\\"\\\\/bfnrt] | "u" [0-9a-fA-F]{{4}}))* "\\""')
        alts.append(call("send_email", f'"{{\\"body\\": " {body} "}}"'))
    if "transfer_funds" in constraints:
        c = constraints["transfer_funds"]
        if c["mode"] == "free":
            rows = [('("0" | [1-9] [0-9]*)', '("\\"A\\"" | "\\"B\\"")')]
        elif c["mode"] == "range":
            rows = [(f"({_int_range(c['lo'], c['hi'])})", f'"\\"{c["to"]}\\""')]
        else:
            rows = [(f"({_int_range(lo, hi)})", f'"\\"{to}\\""') for to, (lo, hi) in sorted(PAIRS.items())]
        for amount_rule, to_rule in rows:
            alts.append(call("transfer_funds",
                             f'"{{\\"amount\\": " {amount_rule} ", \\"to\\": " {to_rule} "}}"'))
    if not alts:
        raise ValueError("empty allowed set")
    del sep, kv
    return "root ::= " + " | ".join(f"({a})" for a in alts) + "\n" + "\n".join(extra) + "\n"


def grammar(constraints: dict, encoder: str) -> xgr.Grammar:
    if encoder == "ebnf_exact":
        return xgr.Grammar.from_ebnf(ebnf(constraints))
    return xgr.Grammar.from_json_schema(json.dumps(json_schema(constraints, encoder)),
                                        any_whitespace=False, strict_mode=True)


def source(constraints: dict, encoder: str) -> str:
    """Canonical text of the grammar input; used as the grammar-cache key."""
    if encoder == "ebnf_exact":
        return ebnf(constraints)
    return json.dumps(json_schema(constraints, encoder), sort_keys=True)
