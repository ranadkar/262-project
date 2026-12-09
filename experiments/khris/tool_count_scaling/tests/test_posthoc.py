"""Post-hoc latency views (labelled post-hoc; not in REQUEST.md)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import posthoc  # noqa: E402


def _row(cell, key, i, n_out, prompt, cached, s):
    return {"cell": cell, "domain": "d", "key": key, "i": i, "prompt_len": prompt, "n_out": n_out,
            "wave_s": s, "wave_size": 1, "ttft_s": None, "cached_tokens": cached}


def test_fit_recovers_per_token_costs():
    # wave_s = 0.01 * n_out + 0.0001 * uncached exactly
    rows = [_row("c", "k", i, n, p, c, 0.01 * n + 0.0001 * (p - c))
            for i, (n, p, c) in enumerate([(10, 1000, 0), (50, 1000, 900), (100, 5000, 1000), (20, 3000, 2900)])]
    f = posthoc.fit(rows)
    assert abs(f["ms_per_out_token"] - 10.0) < 1e-6
    assert abs(f["ms_per_uncached_prompt_token"] - 0.1) < 1e-6
    assert abs(f["base_s"]) < 1e-9


def test_cell_views_sum_per_episode_and_normalise_by_output():
    rows = [_row("A", "e1", 0, 100, 2000, 0, 1.0), _row("A", "e1", 1, 100, 2100, 2000, 1.0),
            _row("A", "e2", 0, 200, 2000, 1900, 3.0)]
    v = posthoc.cell_views(rows)["A"]
    assert v["decisions"] == 3 and v["episodes"] == 2
    assert v["episode_s"] == 2.5            # (1+1 + 3) / 2
    assert abs(v["ms_per_out_token"] - 5000 / 400) < 1e-9   # total s / total out tokens
    assert v["uncached_per_decision"] == (2000 + 100 + 100) / 3


def test_load_skips_meta(tmp_path):
    p = tmp_path / "latency_4b_c1.jsonl"
    p.write_text(json.dumps({"meta": True, "gpu": "x"}) + "\n" + json.dumps(_row("A", "e", 0, 1, 1, 0, 1.0)) + "\n")
    meta, rows = posthoc.load(p)
    assert meta["gpu"] == "x" and len(rows) == 1
