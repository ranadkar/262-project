"""Batch classes under the contracts (REQUEST §4, Part B2), built on ACORN's own
``Controller.verify_batch``: it validates call k against the state the admitted calls before it
would leave, stepping the monitors as if each had succeeded with no result, and commits nothing.
"""

from __future__ import annotations

import itertools
import random

FULL_PERMUTATIONS_UP_TO = 5
SAMPLED_ORDERS = 200


def orders(calls: list, seed: int = 0) -> list[list]:
    """Every order of ``calls`` up to 5 calls; above that the logged order, its reversal and
    200 seeded random orders."""
    if len(calls) <= FULL_PERMUTATIONS_UP_TO:
        return [list(p) for p in itertools.permutations(calls)]
    rng = random.Random(seed)
    out = [list(calls), list(reversed(calls))]
    for _ in range(SAMPLED_ORDERS):
        p = list(calls)
        rng.shuffle(p)
        out.append(p)
    return out


def _allowed(ctl, calls: list[dict], state=None) -> bool:
    return all(d.allowed for d in ctl.verify_batch(calls, state))


def approvable(ctl, calls: list[dict], state=None) -> bool:
    """The whole batch can be approved before any call runs, in the given order."""
    return _allowed(ctl, calls, state)


def order_free(ctl, calls: list[dict], state=None, seed: int = 0) -> bool:
    """The batch is approved in every order tried (see ``orders``)."""
    return all(_allowed(ctl, p, state) for p in orders(calls, seed))


def rounds_of_turn(n_executed: int, parallel_safe: bool) -> int:
    """Rounds one model turn costs: a parallel-safe batch runs together, anything else runs
    one call at a time."""
    if n_executed <= 1:
        return n_executed
    return 1 if parallel_safe else n_executed
