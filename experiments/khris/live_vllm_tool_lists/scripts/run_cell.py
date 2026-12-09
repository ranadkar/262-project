"""Run one RV3 cell: fresh server -> health -> one warm-up request -> /metrics -> timed replay ->
/metrics -> stop server -> gates G1-G3.

    python scripts/run_cell.py --cell-id DYNAMIC_on_c1_r1 --policy DYNAMIC --cache on --concurrency 1 --rep 1

Writes <out>/raw/<cell>.jsonl (one row per request), .meta.json, .gates.json, .metrics_before.txt,
.metrics_after.txt and .server.log. Exit 0 = gates pass, 2 = a gate failed, 1 = infrastructure error.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shlex
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import client  # noqa: E402
import gates  # noqa: E402
import promparse  # noqa: E402
import workload  # noqa: E402

HITS = ["vllm:prefix_cache_hits_total", "prefix_cache_hits"]


def load_server_config() -> dict:
    return json.loads((ROOT / "configs" / "server.json").read_text())


def load_cells() -> list[dict]:
    return json.loads((ROOT / "configs" / "cells.json").read_text())["cells"]


def server_command(cfg: dict, cache: str, port: int) -> list[str]:
    return ([os.path.expanduser(cfg["bin"]), "serve", os.path.expanduser(cfg["model_path"]),
             "--served-model-name", cfg["served_model_name"], "--host", cfg["host"], "--port", str(port)]
            + cfg["args"] + (cfg["cache_on"] if cache == "on" else cfg["cache_off"]))


def gpu_apps() -> list[str]:
    r = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
                       capture_output=True, text=True, timeout=60)
    return [x.strip() for x in r.stdout.splitlines() if x.strip()]


def wait_gpu_free(timeout=120) -> list[str]:
    t = time.time()
    apps = gpu_apps()
    while apps and time.time() - t < timeout:
        time.sleep(2)
        apps = gpu_apps()
    return apps


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def stop_server(p: subprocess.Popen):
    if p.poll() is not None:
        return
    try:
        os.killpg(p.pid, signal.SIGINT)
        p.wait(90)
    except Exception:
        try:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait(30)
        except Exception:
            pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cell-id", required=True)
    ap.add_argument("--policy", required=True, choices=list(workload.POLICIES))
    ap.add_argument("--cache", required=True, choices=["on", "off"])
    ap.add_argument("--concurrency", type=int, required=True)
    ap.add_argument("--rep", type=int, required=True)
    ap.add_argument("--limit", type=int, default=None, help="first N episodes (smoke only)")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--out-dir", default=str(ROOT / "results"))
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--server-cmd", default=None, help="test override: template with {port} and {cache}")
    ap.add_argument("--no-gpu-check", action="store_true")
    a = ap.parse_args()
    if a.limit and not a.smoke:
        ap.error("--limit is for smoke cells only")

    raw = Path(a.out_dir) / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    stem = raw / a.cell_id
    cfg = load_server_config()
    port = a.port or free_port()
    cmd = (shlex.split(a.server_cmd.format(port=port, cache=a.cache)) if a.server_cmd
           else server_command(cfg, a.cache, port))
    env = dict(os.environ, **({} if a.server_cmd else cfg.get("env", {})))
    model = cfg["served_model_name"]
    url = f"http://127.0.0.1:{port}"
    episodes = workload.load_episodes(a.policy, limit=a.limit)
    meta = {"cell_id": a.cell_id, "policy": a.policy, "kv4_cell": workload.POLICIES[a.policy], "cache": a.cache,
            "concurrency": a.concurrency, "rep": a.rep, "smoke": a.smoke, "episodes": len(episodes),
            "decisions": sum(len(e["decisions"]) for e in episodes), "server_cmd": cmd,
            "server_env": {k: env[k] for k in cfg.get("env", {}) if k in env}, "host": platform.node(),
            "model_id": cfg["model_id"], "revision": cfg["revision"], "seed": 20261208}
    meta["gpu_apps_before"] = [] if a.no_gpu_check else wait_gpu_free()
    meta["t_server_start_utc"] = datetime.now(timezone.utc).isoformat()
    log = open(f"{stem}.server.log", "w")
    p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    try:
        t = time.time()
        if not client.wait_healthy(url, timeout=900):
            meta["error"] = f"server not healthy (exit {p.poll()})"
            (Path(f"{stem}.meta.json")).write_text(json.dumps(meta, indent=1))
            print("SERVER_NOT_HEALTHY", a.cell_id, flush=True)
            return 1
        meta["server_ready_s"] = time.time() - t
        meta["warmup"] = client.warmup(url, model)
        before = client.get_metrics(url)
        Path(f"{stem}.metrics_before.txt").write_text(before)
        meta["t_cell_start_utc"] = datetime.now(timezone.utc).isoformat()
        t0 = time.perf_counter()
        rows = client.run_requests(url, model, episodes, a.concurrency, t0=t0)
        meta["cell_wall_s"] = time.perf_counter() - t0
        meta["t_cell_end_utc"] = datetime.now(timezone.utc).isoformat()
        time.sleep(1.0)  # let the engine publish the last request's metrics
        after = client.get_metrics(url)
        Path(f"{stem}.metrics_after.txt").write_text(after)
    finally:
        stop_server(p)
        log.close()
    with open(f"{stem}.jsonl", "w") as fh:
        for r in rows:
            fh.write(json.dumps({"cell": a.cell_id, **r}) + "\n")
    pb, pa = promparse.parse(before), promparse.parse(after)
    d = promparse.diff(pb, pa)
    names = promparse.names(pa)
    meta["metric_names"] = names
    meta["metrics_diff_totals"] = {n: promparse.total(d, n) for n in names if not n.endswith("_bucket")}
    hits_name = promparse.pick(names, HITS)
    hits = promparse.total(d, hits_name) if hits_name else None
    meta["hits_metric"] = hits_name
    Path(f"{stem}.meta.json").write_text(json.dumps(meta, indent=1))
    g = {"G1": gates.g1(rows), "G2": gates.g2(rows), "G3": gates.g3(rows, a.cache, hits)}
    g["pass"] = all(v["pass"] for v in g.values())
    Path(f"{stem}.gates.json").write_text(json.dumps(g, indent=1))
    print(("GATES_PASS" if g["pass"] else "GATE_FAIL"), a.cell_id, json.dumps({k: v["pass"] for k, v in g.items() if k != "pass"}),
          f"rows={len(rows)} wall={meta['cell_wall_s']:.1f}s", flush=True)
    return 0 if g["pass"] else 2


if __name__ == "__main__":
    sys.exit(main())
