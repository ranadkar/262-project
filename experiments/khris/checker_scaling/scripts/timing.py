"""Timing primitives (REQUEST.md §5).

One sample = one call of ``op(state)`` timed with ``time.perf_counter_ns``, in this process's
main thread. ``prep()`` builds the state before every sample (untimed), so an operation that
mutates the checker always sees a fresh state. Garbage collection: ``gc.collect()`` after
``prep()``, then ``gc.disable()`` for the timed call only, then ``gc.enable()``. The first
``warmup`` samples are discarded. The noise floor is the same loop around an empty ``op``.
"""
from __future__ import annotations

import gc
import time

import numpy as np


def measure(prep, op, reps: int, warmup: int):
    samples, results = [], []
    for i in range(warmup + reps):
        st = prep()
        gc.collect()
        gc.disable()
        t0 = time.perf_counter_ns()
        out = op(st)
        t1 = time.perf_counter_ns()
        gc.enable()
        if i >= warmup:
            samples.append(t1 - t0)
            results.append(out)
    return samples, results


def noise_floor(reps: int = 200, warmup: int = 20) -> list[int]:
    s, _ = measure(lambda: None, lambda st: None, reps, warmup)
    return s


def stats(samples_ns) -> dict:
    a = np.asarray(samples_ns, dtype=float)
    q1, med, q3, p95 = np.percentile(a, [25, 50, 75, 95])
    return {"n": int(a.size), "median_ns": float(med), "p95_ns": float(p95), "q1_ns": float(q1),
            "q3_ns": float(q3), "iqr_ns": float(q3 - q1), "min_ns": float(a.min()), "max_ns": float(a.max()),
            "mean_ns": float(a.mean())}


def clock_info() -> dict:
    ci = time.get_clock_info("perf_counter")
    return {"implementation": ci.implementation, "resolution_s": ci.resolution, "monotonic": ci.monotonic}


SLOW_NS = 1_000_000_000  # REQUEST.md §12: an op whose first warm-up sample exceeds 1 s
REDUCED_REPS = 10        # gets 10 timed reps after that single warm-up (never below 10)


def measure_adaptive(prep, op, reps: int, warmup: int):
    """Pre-registered reduced-repetition rule (REQUEST.md §12). The first warm-up sample decides:
    over 1 s -> no further warm-up and REDUCED_REPS timed reps (flagged); else ``warmup - 1``
    further warm-ups and ``reps`` timed reps. Returns (samples, results, reduced)."""
    first, _ = measure(prep, op, 1, 0)
    if first[0] > SLOW_NS:
        s, r = measure(prep, op, REDUCED_REPS, 0)
        return s, r, True
    s, r = measure(prep, op, reps, max(warmup - 1, 0))
    return s, r, False
