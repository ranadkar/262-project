"""Episode sampling (REQUEST §3.5)."""
import episodes as X

ELIG = {
    "bank": {"permitted": [f"p{i}" for i in range(20)], "forbidden": [f"f{i}" for i in range(30)]},
    "university": {"permitted": [f"p{i}" for i in range(6)], "forbidden": [f"f{i}" for i in range(36)]},
}


def test_sizes_disjoint_and_deterministic():
    a = X.sample(ELIG, 20261123)
    b = X.sample(ELIG, 20261123)
    assert a == b
    for d in ELIG:
        test = a["test"][d]
        dev = a["dev"][d]
        assert len(test["permitted"]) == 6 and len(test["forbidden"]) == 6
        assert not (set(test["permitted"]) & set(dev["permitted"]))
        assert not (set(test["forbidden"]) & set(dev["forbidden"]))
        assert set(test["permitted"]) <= set(ELIG[d]["permitted"])
    assert len(a["dev"]["bank"]["permitted"]) == 1 and len(a["dev"]["bank"]["forbidden"]) == 1
    assert a["dev"]["university"]["permitted"] == []  # only 6 permitted, all in test
    assert len(a["dev"]["university"]["forbidden"]) == 1


def test_seed_matters():
    assert X.sample(ELIG, 1) != X.sample(ELIG, 2)


def test_too_few_eligible_raises():
    import pytest

    with pytest.raises(X.TooFewEligible):
        X.sample({"x": {"permitted": ["a"] * 0 + ["a", "b"], "forbidden": [str(i) for i in range(9)]}}, 1)


def test_strata_are_independent():
    a = X.sample(ELIG, 20261123)
    other = {"bank": {"permitted": ELIG["bank"]["permitted"][:-1], "forbidden": ELIG["bank"]["forbidden"]},
             "university": ELIG["university"]}
    b = X.sample(other, 20261123)
    assert a["test"]["university"] == b["test"]["university"]
    assert a["dev"]["university"] == b["dev"]["university"]
    assert a["test"]["bank"]["forbidden"] == b["test"]["bank"]["forbidden"]
