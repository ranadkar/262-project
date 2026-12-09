"""KV8 step 3: the episode list (REQUEST §3.3). Written before scripts/make_episodes.py (red first).
Checks configs/episodes.json as written by make_episodes.py."""
import json
import random
from pathlib import Path

import pytest

import kv8lib as K
import sopenv as E

KV8 = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def cfg():
    import make_episodes as ME  # noqa: F401  (the script must exist)

    return json.loads((KV8 / "configs" / "episodes.json").read_text())


def _ids(split):
    out = set()
    for d, labs in split.items():
        for ids in labs.values():
            out |= {(d, i) for i in ids}
    return out


def test_constants():
    import make_episodes as ME

    assert ME.SEED == 20261130 and ME.K_PERMITTED == 10 and ME.K_FORBIDDEN == 6


def test_fresh_pool_and_draw(cfg):
    kv6 = json.loads((K.KV6 / "configs" / "episodes.json").read_text())
    kv7 = json.loads((K.KV7 / "configs" / "episodes.json").read_text())
    used = _ids(kv6["test"]) | _ids(kv6["dev"]) | _ids(kv7["test"])
    elig = K.eligible()
    for d in E.DOMAINS:
        for lab, k_max in (("permitted", 10), ("forbidden", 6)):
            fresh = [i for i in elig[d][lab] if (d, i) not in used]
            assert cfg["n_fresh"][d][lab] == len(fresh)
            k = min(k_max, len(fresh)) if lab == "permitted" else k_max
            assert cfg["test"][d][lab] == random.Random(20261130).sample(fresh, k), (d, lab)


def test_disjoint_and_sizes(cfg):
    kv6 = json.loads((K.KV6 / "configs" / "episodes.json").read_text())
    kv7 = json.loads((K.KV7 / "configs" / "episodes.json").read_text())
    test = _ids(cfg["test"])
    assert not test & (_ids(kv6["test"]) | _ids(kv6["dev"]) | _ids(kv7["test"]))
    exc = {(x["domain"], x["id"]) for x in json.loads((K.KV6 / "configs" / "excluded.json").read_text())}
    assert not test & exc
    for d in E.DOMAINS:
        assert len(cfg["test"][d]["forbidden"]) == 6
        assert len(cfg["test"][d]["permitted"]) <= 10
    for d, labs in cfg["test"].items():
        for lab, ids in labs.items():
            for i in ids:
                assert bool(E.task_by_id(d, i)["action_should_succeed"]) == (lab == "permitted")


def test_dev_is_kv6_dev(cfg):
    kv6 = json.loads((K.KV6 / "configs" / "episodes.json").read_text())
    assert cfg["dev"] == kv6["dev"]
    assert len(_ids(cfg["dev"])) == 13


def test_oracle_variants_recorded(cfg):
    for split in ("test", "dev"):
        for d, labs in cfg[split].items():
            for lab, ids in labs.items():
                assert set(cfg["oracle_variant"][split][d][lab]) == set(ids)
