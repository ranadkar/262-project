"""Minimal Prometheus text parser for vLLM's /metrics (only ``vllm:`` series are kept)."""

from __future__ import annotations


def parse(text: str) -> dict[str, float]:
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or not line.startswith("vllm:"):
            continue
        try:
            series, value = line.rsplit(" ", 1)
            out[series] = float(value)
        except ValueError:
            continue
    return out


def name_of(series: str) -> str:
    return series.split("{", 1)[0]


def names(d: dict[str, float]) -> list[str]:
    return sorted({name_of(s) for s in d})


def diff(before: dict[str, float], after: dict[str, float]) -> dict[str, float]:
    return {s: v - before.get(s, 0.0) for s, v in after.items()}


def total(d: dict[str, float], name: str) -> float | None:
    vals = [v for s, v in d.items() if name_of(s) == name]
    return sum(vals) if vals else None


def pick(all_names: list[str], patterns: list[str]) -> str | None:
    """First metric name containing any pattern, in pattern order."""
    for p in patterns:
        for n in all_names:
            if p in n:
                return n
    return None
