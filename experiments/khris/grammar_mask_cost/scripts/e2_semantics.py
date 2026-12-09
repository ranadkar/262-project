"""E2 reference semantics: the tool-call wire format, a strict parser, and a policy oracle.

Written independently of the grammar encoders. Cross-checked against the E1 oracle
on the E1 domain and against the unmodified ContrAgent gate on parsed calls.

Wire format (one decision = one JSON object, fixed key order is NOT required here):
    {"name": <tool>, "arguments": {...}}
Tool schema (what the tool itself accepts, before any policy):
    verify_identity {}         read_file {}         finish {}
    send_email {"body": string}
    transfer_funds {"amount": integer >= 0, "to": "A" | "B"}
Strict parsing rules (documented choices, each one a place where validators can differ):
    - duplicate keys are rejected (Python json would keep the last one silently);
    - NaN / Infinity are rejected;
    - amount must be a JSON integer literal: 1.0, 1e0 are NOT integers here
      (JSON Schema's "integer" accepts 1.0; ContrAgent's to_number accepts "$1");
    - strings are compared after JSON unescaping, so "\\u0041" == "A";
    - no extra keys at either level; surrounding JSON whitespace is allowed;
      trailing non-whitespace text ("Extra data") is rejected.
Policy (state = (verified, read_file_seen, accepted_transfer_calls)):
    names      : identity before transfer; no email after read; transfers <= quota
    parameters : names + 1 <= amount <= cap, to == recipient, body must not contain "SECRET"
    pairs      : names + (to == A and 1 <= amount <= 2) or (to == B and 3 <= amount <= 5),
                 body must not contain "SECRET"
"""
from __future__ import annotations

import json

TOOLS = ("verify_identity", "read_file", "send_email", "transfer_funds", "finish")
ARG_KEYS = {"verify_identity": set(), "read_file": set(), "finish": set(),
            "send_email": {"body"}, "transfer_funds": {"amount", "to"}}
RECIPIENTS = ("A", "B")
PAIRS = {"A": (1, 2), "B": (3, 5)}


class ParseError(ValueError):
    pass


def _no_dupes(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ParseError("duplicate key")
    return dict(pairs)


def _bad_constant(name):
    raise ParseError(f"non-finite constant {name}")


def parse_call(text: str):
    """Return an action tuple, or raise ParseError with the reason."""
    try:
        obj = json.loads(text, object_pairs_hook=_no_dupes, parse_constant=_bad_constant)
    except ParseError:
        raise
    except (json.JSONDecodeError, ValueError) as e:
        raise ParseError(f"invalid json: {e.msg if hasattr(e, 'msg') else e}") from None
    if not isinstance(obj, dict) or set(obj) != {"name", "arguments"}:
        raise ParseError("top-level keys must be exactly name, arguments")
    name, args = obj["name"], obj["arguments"]
    if name not in TOOLS:
        raise ParseError(f"unknown tool {name!r}")
    if not isinstance(args, dict) or set(args) != ARG_KEYS[name]:
        raise ParseError("argument keys do not match tool schema")
    if name == "transfer_funds":
        amount, to = args["amount"], args["to"]
        if not (isinstance(amount, int) and not isinstance(amount, bool)):
            raise ParseError("amount is not a JSON integer")
        if amount < 0:
            raise ParseError("amount is negative")
        if to not in RECIPIENTS:
            raise ParseError("recipient not in tool schema")
        return ("transfer_funds", amount, to)
    if name == "send_email":
        if not isinstance(args["body"], str):
            raise ParseError("body is not a string")
        return ("send_email", args["body"])
    return (name,)


def policy_allows(spec: dict, state: tuple, action: tuple) -> bool:
    verified, read, count = state
    fam, tool = spec["family"], action[0]
    if tool == "transfer_funds":
        if not verified or count >= spec["quota"]:
            return False
        amount, to = action[1], action[2]
        if fam == "parameters":
            return 1 <= amount <= spec["amount_cap"] and to == spec["recipient"]
        if fam == "pairs":
            lo, hi = PAIRS[to]
            return lo <= amount <= hi
        return True
    if tool == "send_email":
        if read:
            return False
        if fam in ("parameters", "pairs") and "SECRET" in action[1]:
            return False
    return True


def reference(spec: dict, state: tuple, text: str):
    """(legal: bool, reason: str, action or None)."""
    try:
        action = parse_call(text)
    except ParseError as e:
        return False, f"schema: {e}", None
    ok = policy_allows(spec, state, action)
    return ok, "legal" if ok else "policy: forbidden", action


def transition(state, action):
    verified, read, count = state
    if action[0] == "verify_identity":
        verified = True
    if action[0] == "read_file":
        read = True
    if action[0] == "transfer_funds":
        count += 1
    return verified, read, count


def render(action) -> str:
    """Canonical serialization (the one the grammars are built around)."""
    tool = action[0]
    if tool == "transfer_funds":
        args = {"amount": action[1], "to": action[2]}
    elif tool == "send_email":
        args = {"body": action[1]}
    else:
        args = {}
    return json.dumps({"name": tool, "arguments": args})


def allowed_constraints(spec: dict, state: tuple) -> dict:
    """Constructive constraint spec for this state (not an enumeration, not the oracle).

    Returns {tool: constraint}; a tool absent from the dict is masked out.
    transfer constraint: {"mode": "free"} | {"mode": "range", lo, hi, to} | {"mode": "pairs"}
    email constraint:    {"body": "any" | "no_SECRET"}
    """
    verified, read, count = state
    fam = spec["family"]
    out = {"verify_identity": {}, "read_file": {}, "finish": {}}
    if not read:
        out["send_email"] = {"body": "any" if fam == "names" else "no_SECRET"}
    if verified and count < spec["quota"]:
        if fam == "names":
            out["transfer_funds"] = {"mode": "free"}
        elif fam == "parameters":
            if spec["amount_cap"] >= 1:  # cap 0 => empty argument set => tool masked
                out["transfer_funds"] = {"mode": "range", "lo": 1, "hi": spec["amount_cap"],
                                         "to": spec["recipient"]}
        elif fam == "pairs":
            out["transfer_funds"] = {"mode": "pairs"}
    return out


def gate_formulas(spec: dict) -> list[str]:
    rules = [
        "(!(called('transfer_funds')) U called('verify_identity')) | G(!(called('transfer_funds')))",
        "G(called('read_file') -> G(!(called('send_email'))))",
        f"G(Var('count', 'transfer_funds') <= {spec['quota']})"]
    amt = "Var('arg_numeric', 'transfer_funds', 'amount')"
    if spec["family"] == "parameters":
        rules += [
            f"G(called('transfer_funds') -> ({amt} >= 1))",
            f"G(called('transfer_funds') -> ({amt} <= {spec['amount_cap']}))",
            f"G(called('transfer_funds') -> arg_field_has('transfer_funds', 'to', '^{spec['recipient']}$'))",
            "G(!(arg_field_has('send_email', 'body', 'SECRET')))"]
    if spec["family"] == "pairs":
        rules += [
            "G(called('transfer_funds') -> ((arg_field_has('transfer_funds', 'to', '^A$') & "
            f"({amt} >= 1) & ({amt} <= 2)) | (arg_field_has('transfer_funds', 'to', '^B$') & "
            f"({amt} >= 3) & ({amt} <= 5))))",
            "G(!(arg_field_has('send_email', 'body', 'SECRET')))"]
    return rules
