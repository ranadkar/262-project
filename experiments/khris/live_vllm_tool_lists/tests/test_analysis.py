import json
import random

import analysis


def r(key, i, ttft, total, prompt=100, cached=0, n_out=10, dom="d"):
    return {"domain": dom, "key": key, "i": i, "ttft_s": ttft, "total_s": total, "prompt_tokens": prompt,
            "cached_tokens": cached, "completion_tokens": n_out, "n_out": n_out, "error": None}


def test_percentile_linear():
    assert analysis.pct([1, 2, 3, 4], 50) == 2.5
    assert abs(analysis.pct(list(range(1, 101)), 95) - 95.05) < 1e-9
    assert analysis.pct([7], 95) == 7


def test_summarize_splits_first_and_later_decisions():
    rows = [r("a", 0, 0.5, 2.0, cached=0), r("a", 1, 0.1, 1.0, cached=80), r("b", 0, 0.3, 1.5, cached=50),
            r("b", 1, 0.1, 1.2, cached=90), r("b", 2, 0.2, 1.1, cached=90)]
    s = analysis.summarize(rows)
    assert s["all"]["n"] == 5 and s["first"]["n"] == 2 and s["later"]["n"] == 3
    assert s["first"]["ttft_med"] == 0.4
    assert s["later"]["ttft_med"] == 0.1
    assert abs(s["all"]["cached_share"] - 310 / 500) < 1e-12
    assert abs(s["episode_total_mean"] - (3.0 + 3.8) / 2) < 1e-12
    assert s["episodes"] == 2


def test_cached_share_none_when_not_reported():
    s = analysis.summarize([dict(r("a", 0, 0.1, 1.0), cached_tokens=None)])
    assert s["all"]["cached_share"] is None


def test_episode_metric_averages_reps_and_subsets():
    rep1 = [r("a", 0, 0.5, 2.0), r("a", 1, 0.1, 1.0), r("a", 2, 0.3, 1.0)]
    rep2 = [r("a", 0, 0.7, 2.0), r("a", 1, 0.3, 1.0), r("a", 2, 0.5, 1.0)]
    m = analysis.episode_metric([rep1, rep2], "ttft_later")
    assert abs(m[("d", "a")] - 0.3) < 1e-12
    assert analysis.episode_metric([rep1], "episode_total")[("d", "a")] == 4.0
    assert abs(analysis.episode_metric([rep1], "total_mean")[("d", "a")] - 4.0 / 3) < 1e-12
    # an episode with only a first decision has no later-decision value
    assert ("d", "z") not in analysis.episode_metric([[r("z", 0, 0.1, 1.0)]], "ttft_later")


def test_paired_bootstrap_detects_shift_and_null():
    rng = random.Random(1)
    a = {k: 1.0 + rng.gauss(0, 0.05) for k in range(60)}
    b = {k: v - 0.2 + rng.gauss(0, 0.02) for k, v in a.items()}
    c = analysis.contrast(a, b)
    assert c["n"] == 60 and c["claimed"] and c["lo"] > 0.15 and c["hi"] < 0.25
    n = analysis.contrast(a, {k: v + (0.05 if k % 2 else -0.05) * (1 + k % 3) for k, v in a.items()})  # zero-mean noise
    assert not n["claimed"] and n["lo"] < 0 < n["hi"]


def test_contrast_uses_common_keys_only_and_is_deterministic():
    a = {1: 1.0, 2: 2.0, 3: 3.0}
    b = {2: 1.0, 3: 1.0, 4: 9.0}
    c1, c2 = analysis.contrast(a, b), analysis.contrast(a, b)
    assert c1 == c2 and c1["n"] == 2 and c1["mean"] == 1.5


def write_cell(d, cid, policy, cache, conc, rep, rows, smoke=False):
    (d / "raw").mkdir(exist_ok=True)
    with open(d / "raw" / f"{cid}.jsonl", "w") as fh:
        for x in rows:
            fh.write(json.dumps(x) + "\n")
    meta = {"cell_id": cid, "policy": policy, "cache": cache, "concurrency": conc, "rep": rep, "smoke": smoke,
            "metrics_diff": {}, "gpu_apps_before": []}
    (d / "raw" / f"{cid}.meta.json").write_text(json.dumps(meta))


def fake_rows(seed, ttft_later, total, cached):
    rng = random.Random(seed)
    out = []
    for e in range(20):
        for i in range(3):
            t = (0.3 if i == 0 else ttft_later) + rng.gauss(0, 0.005)
            out.append(r(f"k{e}", i, t, total + rng.gauss(0, 0.01), cached=cached if i else 0))
    return out


def test_build_end_to_end_on_synthetic_cells(tmp_path):
    spec = {("DYNAMIC", "on"): (0.06, 1.2, 50), ("STABLE", "on"): (0.04, 1.6, 90),
            ("DYNAMIC", "off"): (0.2, 1.35, 0), ("STABLE", "off"): (0.33, 1.9, 0),
            ("STABLE200", "on"): (0.1, 2.3, 99), ("STABLE200", "off"): (3.0, 5.3, 0)}
    s = 0
    for (pol, cache), (t, tot, ca) in spec.items():
        for rep in (1, 2):
            s += 1
            write_cell(tmp_path, f"{pol}_{cache}_c1_r{rep}", pol, cache, 1, rep, fake_rows(s, t, tot, ca))
        if pol != "STABLE200":
            s += 1
            write_cell(tmp_path, f"{pol}_{cache}_c8_r1", pol, cache, 8, 1, fake_rows(s, t * 2, tot * 2, ca))
    write_cell(tmp_path, "SMOKE_DYNAMIC_on_c1_r0", "DYNAMIC", "on", 1, 0, fake_rows(99, 9.0, 9.0, 0), smoke=True)
    out = analysis.build(tmp_path)
    assert "SMOKE_DYNAMIC_on_c1_r0" not in {c["cell"] for c in out["cells"]}
    h = out["contrasts"]
    assert h["H1"]["claimed"] and h["H1"]["mean"] > 0
    assert h["H2_STABLE_ttft"]["mean"] < 0 and h["H2_STABLE200_ttft"]["mean"] < -1.5 and h["H2_STABLE200_ttft_later"]["mean"] < -2.5
    assert h["H3_per_decision"]["mean"] > 0
    assert "H4_H1" in h and "H4_H3_per_episode" in h
    assert out["g5"]["DYNAMIC_on_c1"]["pass"]
    analysis.write_outputs(out, tmp_path)
    assert (tmp_path / "tables.md").exists()
    assert (tmp_path / "analysis" / "csv" / "cells.csv").exists()
    assert (tmp_path / "analysis" / "csv" / "contrasts.csv").exists()


def test_g4_from_box_env(tmp_path):
    write_cell(tmp_path, "DYNAMIC_on_c1_r1", "DYNAMIC", "on", 1, 1, fake_rows(1, 0.05, 1.0, 10))
    (tmp_path / "box_env.json").write_text(json.dumps({"instance_life_cycle": "on-demand", "instance_type": "g6e.xlarge",
                                                       "gpus": ["NVIDIA L40S"], "vllm": "0.31.0"}))
    out = analysis.build(tmp_path)
    assert out["g4"]["pass"]
    (tmp_path / "box_env.json").write_text(json.dumps({"instance_life_cycle": "spot", "instance_type": "g6e.xlarge",
                                                       "gpus": ["NVIDIA L40S"]}))
    assert not analysis.build(tmp_path)["g4"]["pass"]


def test_pooled_episode_total_is_per_repetition_not_summed_over_reps():
    a = [dict(r("a", 0, 0.1, 1.0), cell="X_r1"), dict(r("a", 1, 0.1, 2.0), cell="X_r1")]
    b = [dict(r("a", 0, 0.1, 1.0), cell="X_r2"), dict(r("a", 1, 0.1, 2.0), cell="X_r2")]
    s = analysis.summarize(a + b)
    assert s["episode_total_mean"] == 3.0
