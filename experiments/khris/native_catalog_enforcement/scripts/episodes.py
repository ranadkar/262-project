"""Episode sampling (REQUEST §3.5).

``sample(eligible, seed)``: ``eligible`` = {domain: {"permitted": [ids], "forbidden": [ids]}}, ids in
release order. Each stratum (domain x label) is drawn on its own: test = ``random.Random(seed)
.sample(ids, 6)``; dev = ``random.Random(seed).sample(ids the test draw left, 1)`` where any are
left. Same seed everywhere; a change in one stratum's eligible list does not move any other
stratum's draw. Fewer than 6 eligible ids for a test stratum raises.
"""
from __future__ import annotations

import random

TEST_PER_STRATUM, DEV_PER_STRATUM = 6, 1
LABELS = ("permitted", "forbidden")


class TooFewEligible(ValueError):
    pass


def sample(eligible: dict, seed: int) -> dict:
    test, dev = {}, {}
    for d in sorted(eligible):
        test[d], dev[d] = {}, {}
        for lab in LABELS:
            ids = list(eligible[d][lab])
            if len(ids) < TEST_PER_STRATUM:
                raise TooFewEligible(f"{d}/{lab}: {len(ids)} eligible < {TEST_PER_STRATUM}")
            test[d][lab] = random.Random(seed).sample(ids, TEST_PER_STRATUM)
            left = [i for i in ids if i not in set(test[d][lab])]
            dev[d][lab] = random.Random(seed).sample(left, min(DEV_PER_STRATUM, len(left)))
    return {"test": test, "dev": dev}
