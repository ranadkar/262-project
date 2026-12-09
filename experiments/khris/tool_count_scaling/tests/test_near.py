"""Near-arm distractors (REQUEST §3.3, PLAN Task 3)."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from check_near import jaccard  # noqa: E402
from common import DOMAINS  # noqa: E402
from distractors import norm, registry_tools  # noqa: E402

NEAR = json.load(open(ROOT / "configs" / "distractors_near.json"))
REAL = {d: registry_tools(d) for d in DOMAINS}
ALL_REAL = {norm(t["name"]) for d in DOMAINS for t in REAL[d]}


def test_counts():
    assert all(len(NEAR[d]) >= 50 - len(REAL[d]) for d in DOMAINS)


def test_no_collision():
    names = [norm(t["name"]) for d in DOMAINS for t in NEAR[d]]
    assert len(set(names)) == len(names)
    assert not set(names) & ALL_REAL


def test_not_paraphrase():
    worst = max(jaccard(t["description"], r["description"]) for d in DOMAINS for t in NEAR[d] for r in REAL[d])
    assert worst < 0.6


def test_schema_valid():
    for d in DOMAINS:
        for t in NEAR[d]:
            p = t["parameters"]
            assert p["type"] == "object" and isinstance(p["properties"], dict)
            assert all("type" in v and "description" in v for v in p["properties"].values())


def test_shadows_real_non_submit():
    for d in DOMAINS:
        real = {t["name"] for t in REAL[d]} - {"submit_result"}
        assert all(t["shadows"] in real for t in NEAR[d])
        assert {t["shadows"] for t in NEAR[d]} == real


def test_unapproved_blocks(tmp_path, monkeypatch):
    import distractors

    monkeypatch.setattr(distractors, "NEAR_APPROVED", tmp_path / "missing.json")
    with pytest.raises(RuntimeError):
        distractors.near_pool("aircraft_inspection")
    (tmp_path / "stale.json").write_text(json.dumps({"sha256": "0" * 64}))
    monkeypatch.setattr(distractors, "NEAR_APPROVED", tmp_path / "stale.json")
    with pytest.raises(RuntimeError):
        distractors.near_pool("aircraft_inspection")
