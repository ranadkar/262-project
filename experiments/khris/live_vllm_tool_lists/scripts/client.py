"""RV3 streaming client for a vLLM OpenAI-compatible server (stdlib only).

One request = one logged decision: POST /v1/completions with the logged prompt token ids,
greedy, streaming, ``min_tokens = max_tokens = n_out`` and ``ignore_eos`` (KV4's forcing),
``stream_options.include_usage`` so the last chunk carries prompt/completion/cached tokens.

Closed loop: ``concurrency`` client threads share a queue of episodes in input order; a thread
takes the next episode and sends its decisions in order, each after the previous reply has
fully streamed; then takes the next episode. Concurrency 1 = one episode at a time.

Times (time.perf_counter, relative to the cell's t0): t_send just before the request is written,
t_first at the first streamed chunk carrying a choice (the first generated token), t_end at
``data: [DONE]``. ttft_s = t_first - t_send, total_s = t_end - t_send.
"""

from __future__ import annotations

import http.client
import json
import threading
import time
import urllib.parse
import urllib.request

TIMEOUT_S = 600


def _conn(base_url: str) -> http.client.HTTPConnection:
    u = urllib.parse.urlparse(base_url)
    return http.client.HTTPConnection(u.hostname, u.port, timeout=TIMEOUT_S)


def wait_healthy(base_url: str, timeout: float = 900) -> bool:
    t = time.time()
    while time.time() - t < timeout:
        try:
            with urllib.request.urlopen(base_url + "/health", timeout=5) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(1)
    return False


def get_metrics(base_url: str) -> str:
    with urllib.request.urlopen(base_url + "/metrics", timeout=30) as r:
        return r.read().decode()


def body(model: str, ids: list[int], n_out: int) -> dict:
    return {"model": model, "prompt": ids, "max_tokens": n_out, "min_tokens": n_out, "ignore_eos": True,
            "temperature": 0.0, "stream": True, "stream_options": {"include_usage": True}}


def one_request(conn: http.client.HTTPConnection, model: str, ids: list[int], n_out: int, t0: float) -> dict:
    out = {"t_send": None, "t_first": None, "t_end": None, "ttft_s": None, "total_s": None, "prompt_tokens": None,
           "completion_tokens": None, "cached_tokens": None, "n_chunks": 0, "status": None, "error": None}
    payload = json.dumps(body(model, ids, n_out)).encode()
    ts = time.perf_counter()
    out["t_send"] = ts - t0
    try:
        conn.request("POST", "/v1/completions", body=payload, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        out["status"] = resp.status
        if resp.status != 200:
            out["error"] = f"HTTP {resp.status}: {resp.read()[:300]!r}"
            return out
        while True:
            line = resp.readline()
            if not line:
                break
            line = line.strip()
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            now = time.perf_counter()
            if data == b"[DONE]":
                out["t_end"] = now - t0
                break
            chunk = json.loads(data)
            if chunk.get("choices"):
                out["n_chunks"] += 1
                if out["t_first"] is None:
                    out["t_first"] = now - t0
            u = chunk.get("usage")
            if u:
                out["prompt_tokens"] = u.get("prompt_tokens")
                out["completion_tokens"] = u.get("completion_tokens")
                det = u.get("prompt_tokens_details") or {}
                out["cached_tokens"] = det.get("cached_tokens") if det else None
        resp.read()
        if out["t_end"] is None:
            out["error"] = "stream ended without [DONE]"
            out["t_end"] = time.perf_counter() - t0
        if out["t_first"] is None:
            out["error"] = out["error"] or "no token chunk"
        else:
            out["ttft_s"] = out["t_first"] - out["t_send"]
        out["total_s"] = out["t_end"] - out["t_send"]
    except Exception as e:  # recorded, not raised: the gates fail the cell
        out["error"] = f"{type(e).__name__}: {e}"
        try:
            conn.close()
        except Exception:
            pass
    return out


def run_requests(base_url: str, model: str, episodes: list[dict], concurrency: int, t0: float | None = None) -> list[dict]:
    t0 = time.perf_counter() if t0 is None else t0
    queue = list(episodes)
    lock = threading.Lock()
    rows: list[dict] = []

    def worker(cid: int):
        conn = _conn(base_url)
        while True:
            with lock:
                if not queue:
                    break
                ep = queue.pop(0)
            for d in ep["decisions"]:
                res = one_request(conn, model, d["ids"], d["n_out"], t0)
                if res["error"]:
                    conn = _conn(base_url)
                row = {"client": cid, "domain": ep["domain"], "key": ep["key"], "ep_index": ep["ep_index"],
                       "domain_first": ep["domain_first"], "i": d["i"], "n_ids": len(d["ids"]),
                       "n_prompt_logged": d["n_prompt_logged"], "n_out": d["n_out"], **res}
                with lock:
                    rows.append(row)
        conn.close()

    threads = [threading.Thread(target=worker, args=(c,), daemon=True) for c in range(concurrency)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    rows.sort(key=lambda r: r["t_send"])
    return rows


def warmup(base_url: str, model: str) -> dict:
    """One unrelated request (synthetic ids, not from any episode), 16 output tokens."""
    conn = _conn(base_url)
    ids = list(range(1000, 1000 + 2048))
    r = one_request(conn, model, ids, 16, time.perf_counter())
    conn.close()
    return r
