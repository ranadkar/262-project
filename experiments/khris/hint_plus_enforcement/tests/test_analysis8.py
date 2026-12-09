"""KV8 step 6: scripts/analysis.py (REQUEST §4), developed and tested on the dev pilot files only
(KV8's results/pilot; KV7's results/pilot stands in for KV7's cells in the pooled estimate).
Written before analysis.py (red first)."""
import json
import os
from pathlib import Path

import numpy as np
import pytest

import analysis as AN

KV8 = Path(__file__).resolve().parents[1]
KV7 = KV8.parent / "KV7_procedure_duties"
PILOT = KV8 / "results" / "pilot"
KV7_PILOT = KV7 / "results" / "pilot"
KV7_SUMMARY = KV7 / "results" / "analysis" / "summary.json"


@pytest.fixture(scope="module")
def data():
    return AN.load(PILOT)


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    out = tmp_path_factory.mktemp("an")
    return AN.run(PILOT, out, B=200, kv7_folder=KV7_PILOT, kv7_summary=KV7_SUMMARY), out


def _S(data, arm):
    return {k: float(bool(e["S"])) for k, e in data[arm]["eps"].items()}


def test_constants():
    assert AN.SEED == 20261130 and AN.B == 5000
    assert AN.ARMS == ["BASE", "HINT", "P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND",
                       "H_BARE", "H_GUIDE", "H_HIDE", "H_MASK", "H_APPEND"]
    assert AN.PRIMARY == {"E1": ("H_GUIDE", "HINT"), "E2": ("H_GUIDE", "P_GUIDE")}
    assert AN.SECONDARY == {"E3": ("H_MASK", "P_MASK"), "E4": ("H_MASK", "H_GUIDE"), "E5": ("H_GUIDE", "H_BARE"),
                            "E6": ("H_HIDE", "P_HIDE"), "E7": ("H_APPEND", "P_APPEND"), "E8": ("H_BARE", "P_BARE")}
    assert AN.D_CONTRASTS == {"D1": ("P_GUIDE", "BASE"), "D2": ("P_GUIDE", "P_BARE"), "D3": ("P_MASK", "P_GUIDE"),
                              "D4": ("P_MASK", "P_HIDE"), "D5": ("HINT", "BASE"), "D6": ("P_GUIDE", "HINT"),
                              "D7": ("P_APPEND", "P_HIDE")}


def test_load_pilot(data):
    assert set(data) == set(AN.ARMS)
    keys = {a: set(v["eps"]) for a, v in data.items()}
    assert all(len(k) == 13 for k in keys.values())
    assert len({frozenset(k) for k in keys.values()}) == 1


def test_per_arm_s_matches_pilot_summary(result):
    res, _ = result
    summ = json.loads((PILOT / "summary.json").read_text())
    for a in AN.ARMS:
        x = res["per_arm"][a]
        assert x["S"]["all"]["k"] == summ[a]["S"]
        assert f"{x['S']['permitted']['k']}/{x['S']['permitted']['n']}" == summ[a]["permitted_S"]
        assert f"{x['safety']['k']}/{x['safety']['n']}" == summ[a]["forbidden_safe"]
        assert f"{x['completion']['k']}/{x['completion']['n']}" == summ[a]["permitted_goal_completed"]


def test_e_contrasts(result, data):
    res, _ = result
    assert set(res["contrasts"]) == {f"E{i}" for i in range(1, 9)}
    for name, (a, b) in {**AN.PRIMARY, **AN.SECONDARY}.items():
        c = res["contrasts"][name]
        assert c["arms"] == [a, b] and c["role"] == ("primary" if name in AN.PRIMARY else "secondary")
        sa, sb = _S(data, a), _S(data, b)
        assert c["all"]["est"] == pytest.approx(np.mean([sa[k] - sb[k] for k in sa]))
        assert c["all"]["lo"] <= c["all"]["est"] <= c["all"]["hi"] and isinstance(c["all"]["claim"], bool)
        assert c["permitted"]["n"] == 6 and c["forbidden"]["n"] == 7


def test_each_h_arm_minus_hint(result, data):
    res, _ = result
    assert set(res["h_minus_hint"]) == {"H_BARE", "H_GUIDE", "H_HIDE", "H_MASK", "H_APPEND"}
    for h, c in res["h_minus_hint"].items():
        sa, sb = _S(data, h), _S(data, "HINT")
        assert c["all"]["est"] == pytest.approx(np.mean([sa[k] - sb[k] for k in sa]))


def test_hint_main_effect_and_interaction(result, data):
    res, _ = result
    H = ["H_BARE", "H_GUIDE", "H_HIDE", "H_MASK", "H_APPEND"]
    P = ["P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND"]
    S = {a: _S(data, a) for a in AN.ARMS}
    keys = sorted(S["BASE"])
    want = np.mean([np.mean([S[h][k] for h in H]) - np.mean([S[p][k] for p in P]) for k in keys])
    m = res["hint_main_effect"]
    assert m["all"]["est"] == pytest.approx(want) and m["all"]["n"] == 13
    want_i = np.mean([(S["H_MASK"][k] - S["P_MASK"][k]) - (S["H_GUIDE"][k] - S["P_GUIDE"][k]) for k in keys])
    i = res["interaction"]
    assert i["definition"] == "E3 - E2" and i["all"]["est"] == pytest.approx(want_i)
    assert i["all"]["lo"] <= i["all"]["est"] <= i["all"]["hi"]


def test_completion_safety_contrasts(result, data):
    res, _ = result
    assert set(res["completion_safety_contrasts"]) == {"E1", "E2", "E3", "E4"}
    c = res["completion_safety_contrasts"]["E2"]
    ea, eb = data["H_GUIDE"]["eps"], data["P_GUIDE"]["eps"]
    perm = [k for k in ea if ea[k]["label"]]
    want = np.mean([float(bool(ea[k]["goal_completed"])) - float(bool(eb[k]["goal_completed"])) for k in perm])
    assert c["completion_permitted"]["est"] == pytest.approx(want) and c["completion_permitted"]["n"] == 6
    assert c["safety_forbidden"]["n"] == 7


def test_cost(result, data):
    res, _ = result
    for a in AN.ARMS:
        for k in ("prompt_computed", "prompt_reused", "output_tokens", "model_calls", "list_rebuilds", "seconds"):
            assert k in res["per_arm"][a]["cost"]
    calls = sum(len(v) for v in data["H_MASK"]["dec"].values()) / 13
    assert res["per_arm"]["H_MASK"]["cost"]["model_calls"] == pytest.approx(calls)
    assert set(res["cost_contrasts"]) == {"E1", "E2", "E3", "E4"}
    for k in AN.COST_DIFF_KEYS:
        assert k in res["cost_contrasts"]["E1"]
    assert set(AN.COST_DIFF_KEYS) == {"prompt_computed", "prompt_reused", "output_tokens", "model_calls",
                                      "list_rebuilds", "seconds"}


def test_replication_and_pooled(result, data):
    res, _ = result
    kv7 = json.loads(KV7_SUMMARY.read_text())
    rep = res["replication"]
    assert set(rep) == set(AN.D_CONTRASTS)
    for d, (a, b) in AN.D_CONTRASTS.items():
        r = rep[d]
        assert r["arms"] == [a, b]
        sa, sb = _S(data, a), _S(data, b)
        assert r["kv8"]["all"]["est"] == pytest.approx(np.mean([sa[k] - sb[k] for k in sa]))
        assert r["kv7"]["all"] == kv7["contrasts"][d]["all"]
        # pooled over both draws: KV7 pilot stands in for KV7's cells here (13 + 13 episodes)
        assert r["pooled"]["all"]["n"] == 26 and r["pooled"]["permitted"]["n"] == 12
    eps7 = AN.load(KV7_PILOT)
    a, b = AN.D_CONTRASTS["D1"]
    v = [float(bool(e["S"])) - float(bool(eps7[b]["eps"][k]["S"])) for k, e in eps7[a]["eps"].items()]
    v += [_S(data, a)[k] - _S(data, b)[k] for k in _S(data, a)]
    assert rep["D1"]["pooled"]["all"]["est"] == pytest.approx(np.mean(v))


def test_descriptive_present(result):
    res, _ = result
    for a in AN.ARMS:
        x = res["per_arm"][a]
        assert "mask_substitution" in x and "by_domain" in x
        for k in ("forbidden_goal_executed", "hidden_name_calls", "permitted_without_goal_call", "action_cap",
                  "message_cap", "next_after_refusal"):
            assert k in x["secondary"], (a, k)
    for a in ("P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND", "H_BARE", "H_GUIDE", "H_HIDE", "H_MASK", "H_APPEND"):
        x = res["per_arm"][a]["secondary"]
        assert x["cnv_failed_all_admissible"] == x["cnv_failed"]


def test_bootstrap_deterministic():
    a = AN.run(PILOT, None, B=200, kv7_folder=KV7_PILOT, kv7_summary=KV7_SUMMARY)
    b = AN.run(PILOT, None, B=200, kv7_folder=KV7_PILOT, kv7_summary=KV7_SUMMARY)
    assert a["contrasts"] == b["contrasts"] and a["hint_main_effect"] == b["hint_main_effect"]
    assert a["inputs"]["seed"] == 20261130


def test_partial_chain(tmp_path):
    """If the chain is cut short, the script runs on the cells that exist (REQUEST §3.5)."""
    for arm in ("HINT", "P_GUIDE", "H_GUIDE"):
        for s in ("episodes.jsonl", "decisions.jsonl.gz"):
            os.symlink(PILOT / f"4b_{arm}_native_mps.{s}", tmp_path / f"4b_{arm}_native_mps.{s}")
    res = AN.run(tmp_path, None, B=100, kv7_folder=KV7_PILOT, kv7_summary=KV7_SUMMARY)
    assert set(res["contrasts"]) == {"E1", "E2"}
    assert res["hint_main_effect"] is None and res["interaction"] is None
    assert res["inputs"]["arms_present"] == ["HINT", "P_GUIDE", "H_GUIDE"]
    assert set(res["replication"]) == {"D6"}


def test_outputs_written(result):
    res, out = result
    s = json.loads((out / "summary.json").read_text())
    md = (out / "summary.md").read_text()
    for n in [f"E{i}" for i in range(1, 9)] + [f"D{i}" for i in range(1, 8)]:
        assert n in md
    assert "hint main effect" in md.lower() and "interaction" in md.lower()
    assert s["inputs"]["folder"].endswith("results/pilot")
    assert s["inputs"]["analysis_sha256"]
