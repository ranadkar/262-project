"""Tiny fake of vLLM's OpenAI-compatible streaming server, for tests only (stdlib).

Prefix cache simulated with 16-token blocks (a request hits the longest run of complete cached
blocks, at most len-1 tokens). Delay before the first token = base + prefill_ms * uncached tokens.
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BLOCK = 16


class State:
    def __init__(self, a):
        self.a = a
        self.lock = threading.Lock()
        self.blocks: set = set()
        self.queries = self.hits = 0.0
        self.ttft_sum = self.ttft_n = 0.0
        self.n_req = 0


def cached_len(st: State, ids: list[int]) -> int:
    n = 0
    for b in range(0, len(ids) - 1, BLOCK):
        if b + BLOCK > len(ids) - 1:
            break
        if tuple(ids[: b + BLOCK]) in st.blocks:
            n = b + BLOCK
        else:
            break
    return n


def make_handler(st: State):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _send(self, code, text, ctype="text/plain"):
            b = text.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/health":
                self._send(200, "")
            elif self.path == "/metrics":
                lab = '{engine="0",model_name="m"}'
                self._send(200, "\n".join([
                    "# TYPE vllm:prefix_cache_queries_total counter",
                    f"vllm:prefix_cache_queries_total{lab} {st.queries}",
                    f"vllm:prefix_cache_hits_total{lab} {st.hits}",
                    f"vllm:time_to_first_token_seconds_sum{lab} {st.ttft_sum}",
                    f"vllm:time_to_first_token_seconds_count{lab} {st.ttft_n}", ""]))
            else:
                self._send(404, "")

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(n))
            a = st.a
            with st.lock:
                st.n_req += 1
                fail = a.fail_every and st.n_req % a.fail_every == 0
            if fail:
                self._send(500, "injected failure")
                return
            ids, n_out = req["prompt"], req["max_tokens"]
            t0 = time.perf_counter()
            with st.lock:
                hit = cached_len(st, ids) if a.cache == "on" else 0
                st.queries += len(ids)
                st.hits += hit
            time.sleep((a.base_ms + a.prefill_ms_per_token * (len(ids) - hit)) / 1000)
            if a.cache == "on":
                with st.lock:
                    for b in range(BLOCK, len(ids) + 1, BLOCK):
                        st.blocks.add(tuple(ids[:b]))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()

            def emit(obj):
                s = obj if isinstance(obj, str) else json.dumps(obj)
                data = f"data: {s}\n\n".encode()
                self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
                self.wfile.flush()

            for k in range(n_out):
                if k:
                    time.sleep(a.token_ms / 1000)
                emit({"choices": [{"index": 0, "text": f"t{k}", "finish_reason": "length" if k == n_out - 1 else None}]})
                if k == 0:
                    with st.lock:
                        st.ttft_sum += time.perf_counter() - t0
                        st.ttft_n += 1
            usage = {"prompt_tokens": len(ids), "completion_tokens": n_out - (1 if a.wrong_completion else 0),
                     "total_tokens": len(ids) + n_out}
            if not a.no_details:
                usage["prompt_tokens_details"] = {"cached_tokens": hit}
            emit({"choices": [], "usage": usage})
            emit("[DONE]")
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()

    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--cache", default="on", choices=["on", "off"])
    ap.add_argument("--base-ms", type=float, default=5.0)
    ap.add_argument("--prefill-ms-per-token", type=float, default=0.01)
    ap.add_argument("--token-ms", type=float, default=1.0)
    ap.add_argument("--no-details", action="store_true")
    ap.add_argument("--wrong-completion", action="store_true")
    ap.add_argument("--fail-every", type=int, default=0)
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(State(a)))
    srv.daemon_threads = True
    srv.serve_forever()


if __name__ == "__main__":
    main()
