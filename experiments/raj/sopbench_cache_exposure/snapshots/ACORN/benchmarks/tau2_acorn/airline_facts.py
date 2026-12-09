"""η for τ²-airline: the facts the cancellation policy needs, read from tool
results the agent itself received, and the action-relative context that
grounds the policy contracts tagged ``library:benchmark.tau2/airline/policy``
in ``benchmarks/tau2_acorn/tau2_bench_acorn.yaml``.

The policy (airline ``policy.md``, "Cancel flight"): a reservation can be
cancelled if no segment has been flown and any of — booked within the last
24 hours, a flight cancelled by the airline, business cabin, or insured with
a reason the insurance covers (health or weather).

Observability line. Every fact here comes from a tool output the agent
received in the conversation, or from the user's own words; nothing is read
from the environment's hidden state. The pure functions run unchanged over
a saved transcript, so enforcement and the offline audit ground the same
facts the same way.

Two approximations, both conservative or documented:
* ``target_airline_cancelled`` is "yes" only for a flight whose status the
  agent actually looked up; an unchecked flight counts as not cancelled.
* the insurance reason is conversational. ``cancel_reason_covered`` is
  ``In(p)`` over the user's messages with a keyword pattern written from
  the policy's "health or weather"; τ²'s answer key cancels one insured
  reservation whose user gives no such reason (task 39, MSJ4OA), which a
  policy-faithful contract will block.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from pathlib import Path

import acorn
from acorn.decisions import ProposedAction
from acorn.facts import FactStore

# "The current time is 2024-05-15 15:00:00 EST." — the policy header.
NOW = datetime(2024, 5, 15, 15, 0)

# Every tool whose output is a reservation record (``book`` and the three
# ``update_*`` return the updated record, so an upgrade before a cancel is
# seen without a re-read).
RESERVATION_TOOLS = (
    "get_reservation_details",
    "book_reservation",
    "update_reservation_flights",
    "update_reservation_baggages",
    "update_reservation_passengers",
    "cancel_reservation",
)

DERIVED_KEYS = frozenset(
    {
        "target_flown",
        "target_within_24h",
        "target_business",
        "target_airline_cancelled",
        "target_insured",
        "cancel_reason_covered",
    }
)

# policy: insurance "enables full refund if the user needs to cancel the
# flight given health or weather reasons"
COVERED_REASON = re.compile(
    # whole words for the short tokens (``ill`` must not match Illinois,
    # ``flu`` not fluent); word-start for the ones with natural suffixes
    r"\b(sick|ill|flu|fever|snow|storm|flood)\b"
    r"|\b(unwell|health|medical|doctor|hospital|injur|surgery|covid"
    r"|weather|hurricane|blizzard|tornado|typhoon)",
    re.IGNORECASE,
)

POLICY_SOURCE = "library:benchmark.tau2/airline/policy"
# The tau2 contract library the paper's runs enforced (ContrAgent git blob
# 82e1556), vendored so the runs are reproducible from this repository alone.
ACORN_LIBRARY = Path(__file__).with_name("tau2_bench_acorn.yaml")


def record_fact(reservation_id: str) -> str:
    return f"reservation:{reservation_id}"


def status_fact(flight_number: str, date: str) -> str:
    return f"flight_status:{flight_number}:{date}"


def _is_record(output) -> bool:
    return isinstance(output, dict) and "reservation_id" in output


def extractor_specs() -> list:
    """``after(tool).asserts(...)`` rules: one fact per reservation record
    and per looked-up flight status."""
    specs = []
    for tool in RESERVATION_TOOLS:
        specs.append(
            acorn.after(tool).asserts(
                lambda r: record_fact(r.output["reservation_id"]),
                when=lambda r: _is_record(r.output),
                value=lambda r: r.output,
            )
        )
    specs.append(
        acorn.after("get_flight_status").asserts(
            lambda r: status_fact(str(r.args.get("flight_number")), str(r.args.get("date"))),
            when=lambda r: isinstance(r.output, str),  # tau2 returns the bare status
            value=lambda r: r.output,
        )
    )
    return specs


def covered_reason_in(text: str | None) -> bool:
    return bool(COVERED_REASON.search(text or ""))


def user_text_facts(text: str | None) -> dict[str, str]:
    """Facts a user message establishes (the adapter asserts them)."""
    return {"cancel_reason_covered": "yes"} if covered_reason_in(text) else {}


def eligibility(record: dict, flight_status, reason_covered: bool) -> dict[str, str]:
    """Pure: the policy's facts for one reservation record.

    ``flight_status(flight_number, date)`` returns the looked-up status
    string or ``None``. Values are the ``yes``/``no`` strings the ``ctx``
    atoms compare against."""
    flights = record.get("flights") or []
    flown = any(datetime.fromisoformat(f["date"]).date() < NOW.date() for f in flights)
    created = datetime.fromisoformat(str(record.get("created_at")))
    within_24h = (NOW - created) <= timedelta(hours=24)
    business = record.get("cabin") == "business"
    airline_cancelled = any(
        flight_status(f["flight_number"], f["date"]) == "cancelled" for f in flights
    )
    insured = record.get("insurance") == "yes"

    def yn(b: bool) -> str:
        return "yes" if b else "no"

    return {
        "target_flown": yn(flown),
        "target_within_24h": yn(within_24h),
        "target_business": yn(business),
        "target_airline_cancelled": yn(airline_cancelled),
        "target_insured": yn(insured),
        "cancel_reason_covered": yn(reason_covered),
    }


def derive(action: ProposedAction, facts: FactStore) -> dict[str, str]:
    """Controller hook: context for a proposed ``cancel_reservation``.

    With no record read for the named reservation nothing is derived, so the
    policy contract fails closed until the agent has looked it up (the
    precedence contract already masks ``cancel_reservation`` until then)."""
    if action.tool != "cancel_reservation":
        return {}
    rid = (action.args or {}).get("reservation_id")
    record = facts.value(record_fact(str(rid))) if rid else None
    if not _is_record(record):
        return {}
    return eligibility(
        record,
        lambda fn, d: facts.value(status_fact(str(fn), str(d))),
        facts.truthy("cancel_reason_covered"),
    )


def policy_contracts() -> list[tuple]:
    """The ``.../airline/policy`` entries of the release library, compiled,
    as ``(Contract, source)`` pairs — the same shape ``eval_proc.
    load_classified_contracts`` returns, for loaders and rulers alike."""
    import yaml
    from contragent.config import ConstraintEntry, _compile_single
    from contragent.models.agent import Agent
    from contragent.models.contract import Contract

    # The library the paper's tau2 runs enforced, vendored here so that
    # the runs are reproducible from this repository alone (it differs
    # from ContrAgent's bundled tau2 library by the two policy contracts
    # and the three defects documented in docs/RESULTS.md).
    raw = yaml.safe_load(ACORN_LIBRARY.read_text())
    out = []
    for entry in raw["agents"]["*"]["contracts"]:
        g = entry.get("G") or {}
        if g.get("source") != POLICY_SOURCE:
            continue
        formula = _compile_single(ConstraintEntry(ltl=g.get("ltl")), None, None)
        out.append(
            (
                Contract(agent=Agent(id="*"), guarantee=formula, desc=entry.get("desc", "")),
                POLICY_SOURCE,
            )
        )
    return out
