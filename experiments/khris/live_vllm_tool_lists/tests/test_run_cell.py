"""run_cell end to end with the fake server standing in for `vllm serve` (no GPU)."""

import json
import shlex
import subprocess
import sys
from pathlib import Path

import run_cell

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
FAKE = f"{shlex.quote(sys.executable)} {shlex.quote(str(SCRIPTS / 'fake_server.py'))} --port {{port}} --cache {{cache}} --token-ms 0.2"


def test_server_command_from_config_has_cache_flags():
    cfg = run_cell.load_server_config()
    on = run_cell.server_command(cfg, "on", 8123)
    off = run_cell.server_command(cfg, "off", 8123)
    assert "--enable-prefix-caching" in on and "--no-enable-prefix-caching" not in on
    assert "--no-enable-prefix-caching" in off and "--enable-prefix-caching" not in off
    for c in (on, off):
        assert "--enable-prompt-tokens-details" in c and "bfloat16" in c and "8123" in c


def run(tmp_path, cache, policy="DYNAMIC", limit="2", conc="1"):
    cid = f"SMOKE_{policy}_{cache}_c{conc}_r0"
    p = subprocess.run([sys.executable, str(SCRIPTS / "run_cell.py"), "--cell-id", cid, "--policy", policy,
                        "--cache", cache, "--concurrency", conc, "--rep", "0", "--limit", limit, "--smoke",
                        "--out-dir", str(tmp_path), "--server-cmd", FAKE, "--no-gpu-check"],
                       capture_output=True, text=True, timeout=300)
    return cid, p


def test_cell_with_fake_server_writes_rows_meta_and_passing_gates(tmp_path):
    cid, p = run(tmp_path, "on")
    assert p.returncode == 0, p.stdout + p.stderr
    rows = [json.loads(x) for x in (tmp_path / "raw" / f"{cid}.jsonl").read_text().splitlines()]
    import workload
    assert len(rows) == sum(len(e["decisions"]) for e in workload.load_episodes("DYNAMIC", limit=2))
    meta = json.loads((tmp_path / "raw" / f"{cid}.meta.json").read_text())
    assert meta["cache"] == "on" and meta["smoke"] is True
    assert meta["warmup"]["error"] is None
    assert "vllm:prefix_cache_queries_total" in meta["metric_names"]
    assert meta["metrics_diff_totals"]["vllm:prefix_cache_queries_total"] > 0
    g = json.loads((tmp_path / "raw" / f"{cid}.gates.json").read_text())
    assert g["G1"]["pass"] and g["G2"]["pass"] and g["G3"]["pass"] and g["pass"]
    assert (tmp_path / "raw" / f"{cid}.metrics_before.txt").exists()


def test_cache_off_cell_passes_g3(tmp_path):
    cid, p = run(tmp_path, "off", limit="1")
    assert p.returncode == 0, p.stdout + p.stderr
    g = json.loads((tmp_path / "raw" / f"{cid}.gates.json").read_text())
    assert g["G3"]["applies"] and g["G3"]["pass"]


def test_gate_failure_returns_exit_2(tmp_path):
    bad = FAKE + " --wrong-completion"
    cid = "SMOKE_DYNAMIC_on_c1_r0"
    p = subprocess.run([sys.executable, str(SCRIPTS / "run_cell.py"), "--cell-id", cid, "--policy", "DYNAMIC",
                        "--cache", "on", "--concurrency", "1", "--rep", "0", "--limit", "1", "--smoke",
                        "--out-dir", str(tmp_path), "--server-cmd", bad, "--no-gpu-check"],
                       capture_output=True, text=True, timeout=300)
    assert p.returncode == 2
    g = json.loads((tmp_path / "raw" / f"{cid}.gates.json").read_text())
    assert not g["G2"]["pass"] and not g["pass"]


def test_cells_config_order_matches_brief():
    cells = run_cell.load_cells()
    ids = [c["cell_id"] for c in cells if not c.get("smoke")]
    assert ids[:8] == ["DYNAMIC_on_c1_r1", "STABLE_on_c1_r1", "DYNAMIC_off_c1_r1", "STABLE_off_c1_r1",
                       "DYNAMIC_on_c1_r2", "STABLE_on_c1_r2", "DYNAMIC_off_c1_r2", "STABLE_off_c1_r2"]
    assert ids[8:12] == ["STABLE200_on_c1_r1", "STABLE200_off_c1_r1", "STABLE200_on_c1_r2", "STABLE200_off_c1_r2"]
    assert ids[12:] == ["DYNAMIC_on_c8_r1", "STABLE_on_c8_r1", "DYNAMIC_off_c8_r1", "STABLE_off_c8_r1"]
