"""Streaming client against the fake OpenAI-compatible server (no GPU)."""

import contextlib
import json
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

import client

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def fake(*extra):
    port = free_port()
    p = subprocess.Popen([sys.executable, str(SCRIPTS / "fake_server.py"), "--port", str(port), *extra])
    url = f"http://127.0.0.1:{port}"
    try:
        assert client.wait_healthy(url, timeout=20)
        yield url
    finally:
        p.terminate()
        p.wait(10)


def eps(n_ep=2, n_dec=3, plen=64, n_out=5, shared=0):
    out = []
    for e in range(n_ep):
        decs = []
        for i in range(n_dec):
            ids = list(range(shared)) + [100000 + e * 1000 + i * 10 + j for j in range(plen)]
            decs.append({"i": i, "ids": ids, "n_out": n_out, "n_prompt_logged": len(ids)})
        out.append({"domain": "d", "key": f"k{e}", "ep_index": e, "domain_first": e == 0, "decisions": decs})
    return out


def test_concurrency_one_rows_complete_and_serial():
    with fake("--token-ms", "2") as url:
        rows = client.run_requests(url, "m", eps(), concurrency=1)
    assert len(rows) == 6
    for r in rows:
        assert r["error"] is None and r["status"] == 200
        assert 0 < r["ttft_s"] <= r["total_s"]
        assert r["prompt_tokens"] == r["n_ids"] == r["n_prompt_logged"]
        assert r["completion_tokens"] == r["n_out"] == 5
        assert r["n_chunks"] >= 1
    rows.sort(key=lambda r: r["t_send"])
    for a, b in zip(rows, rows[1:]):
        assert b["t_send"] >= a["t_end"]
    assert [(r["key"], r["i"]) for r in rows] == [("k0", 0), ("k0", 1), ("k0", 2), ("k1", 0), ("k1", 1), ("k1", 2)]


def test_closed_loop_concurrency_reaches_c_and_keeps_episode_order():
    with fake("--token-ms", "5") as url:
        rows = client.run_requests(url, "m", eps(n_ep=6, n_dec=3, n_out=6), concurrency=3)
    assert len(rows) == 18
    events = sorted([(r["t_send"], 1) for r in rows] + [(r["t_end"], -1) for r in rows])
    cur = peak = 0
    for _, d in events:
        cur += d
        peak = max(peak, cur)
    assert peak == 3
    for k in {r["key"] for r in rows}:
        mine = sorted((r for r in rows if r["key"] == k), key=lambda r: r["t_send"])
        assert [r["i"] for r in mine] == [0, 1, 2]
        assert len({r["client"] for r in mine}) == 1
        for a, b in zip(mine, mine[1:]):
            assert b["t_send"] >= a["t_end"]


def test_ttft_reflects_uncached_prefill_and_cached_tokens_reported():
    e = eps(n_ep=2, n_dec=1, plen=16, shared=512)
    with fake("--cache", "on", "--prefill-ms-per-token", "0.5") as url:
        rows = client.run_requests(url, "m", e, concurrency=1)
    a, b = rows
    assert a["cached_tokens"] == 0
    assert b["cached_tokens"] == 512
    assert b["ttft_s"] < a["ttft_s"] - 0.1


def test_cache_off_reports_zero_cached():
    e = eps(n_ep=2, n_dec=1, plen=16, shared=512)
    with fake("--cache", "off") as url:
        rows = client.run_requests(url, "m", e, concurrency=1)
    assert [r["cached_tokens"] for r in rows] == [0, 0]


def test_cached_tokens_none_when_server_does_not_report():
    with fake("--no-details") as url:
        rows = client.run_requests(url, "m", eps(1, 1), concurrency=1)
    assert rows[0]["cached_tokens"] is None


def test_metrics_and_warmup():
    with fake("--cache", "on") as url:
        r = client.warmup(url, "m")
        assert r["error"] is None and r["completion_tokens"] == 16
        txt = client.get_metrics(url)
    assert "vllm:prefix_cache_queries_total" in txt


def test_http_error_is_recorded_not_raised():
    with fake("--fail-every", "2") as url:
        rows = client.run_requests(url, "m", eps(1, 2), concurrency=1)
    assert rows[0]["error"] is None
    assert rows[1]["error"] is not None
