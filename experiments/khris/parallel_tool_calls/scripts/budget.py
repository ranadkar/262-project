"""Time model (REQUEST §4, Part D). Arithmetic on logged quantities; nothing is executed.

Episode time = LLM time + one tool latency per round. Calls in the same round overlap fully;
every tool has the same latency ``t``.
"""

from __future__ import annotations


def episode_time(L: float, rounds: int, t: float) -> float:
    return L + rounds * t


def speedup(L: float, n: int, r: int, t: float) -> float:
    """Sequential time (n calls, one per round) over batched time (r rounds)."""
    return episode_time(L, n, t) / episode_time(L, r, t)


def breakeven(L: float, n: int) -> float:
    """Tool latency at which sequential tool time equals LLM time."""
    return L / n if n else float("inf")
