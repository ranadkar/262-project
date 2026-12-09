"""KV8 REQUEST §3.3: the test draw and the dev list (KV7's make_episodes.py with KV8's pool, seed and k).

Fresh pool: the KV6-eligible tasks (830 minus KV6's configs/excluded.json) that are in none of KV6's
test, KV6's dev and KV7's test lists, in release order. Each stratum (domain x label) is drawn on its
own with ``random.Random(20261130).sample(fresh_ids, k)``: k = min(10, fresh) permitted per domain
(expected 10 for bank, dmv, healthcare, hotel, online_market, 4 for library, 0 for university);
k = 6 forbidden for all seven domains (a domain with fewer than 6 fresh forbidden tasks stops the script).
Dev = KV6's 13 dev episodes, unchanged. The oracle variant of each episode (sopenv.oracle_episode in
NONE: goal / prerequisites / empty) is recorded for the gates.

    python -I -B scripts/make_episodes.py  ->  configs/episodes.json (prints its SHA-256)
"""
import hashlib
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv8lib as K  # noqa: E402
import sopenv as E  # noqa: E402

SEED = 20261130
K_PERMITTED, K_FORBIDDEN = 10, 6


def used_ids() -> dict:
    kv6 = json.loads((K.KV6 / "configs" / "episodes.json").read_text())
    kv7 = json.loads((K.KV7 / "configs" / "episodes.json").read_text())
    used = {d: set() for d in E.DOMAINS}
    for sel in (kv6["test"], kv6["dev"], kv7["test"]):
        for d, labs in sel.items():
            for ids in labs.values():
                used[d] |= set(ids)
    return used


def main():
    used = used_ids()
    kv6 = json.loads((K.KV6 / "configs" / "episodes.json").read_text())
    elig = K.eligible()
    test, fresh_n = {}, {}
    for d in sorted(E.DOMAINS):
        test[d], fresh_n[d] = {}, {}
        for lab in ("permitted", "forbidden"):
            fresh = [i for i in elig[d][lab] if i not in used[d]]
            fresh_n[d][lab] = len(fresh)
            k = min(K_PERMITTED, len(fresh)) if lab == "permitted" else K_FORBIDDEN
            if len(fresh) < k:
                raise SystemExit(f"{d}/{lab}: {len(fresh)} fresh < {k}")
            test[d][lab] = random.Random(SEED).sample(fresh, k) if k else []
    dev = kv6["dev"]
    variant = {}
    for split, sel in (("test", test), ("dev", dev)):
        variant[split] = {}
        for d, labs in sel.items():
            variant[split][d] = {}
            for lab, ids in labs.items():
                variant[split][d][lab] = {}
                for i in ids:
                    _, _, v = E.oracle_episode(d, E.task_by_id(d, i), "NONE", "native")
                    variant[split][d][lab][i] = v
    out = {"seed": SEED, "procedure": __doc__.strip().splitlines()[2:9],
           "sopbench_commit": "8790ed7406acbd22270f90bd1c4038de3fc5db8f",
           "kv6_episodes_sha256": K.sha(K.KV6 / "configs" / "episodes.json"),
           "kv6_excluded_sha256": K.sha(K.KV6 / "configs" / "excluded.json"),
           "kv7_episodes_sha256": K.sha(K.KV7 / "configs" / "episodes.json"),
           "n_fresh": fresh_n, "test": test, "dev": dev, "oracle_variant": variant}
    p = K.KV8 / "configs" / "episodes.json"
    p.write_text(json.dumps(out, indent=1))
    nt = sum(len(v) for x in test.values() for v in x.values())
    nd = sum(len(v) for x in dev.values() for v in x.values())
    print("fresh", fresh_n)
    print("test", nt, {d: {lab: len(v) for lab, v in x.items()} for d, x in test.items()})
    print("dev", nd)
    print("configs/episodes.json sha256", hashlib.sha256(p.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
