"""KV4 latency replay through vLLM (REQUEST §4, cost item 2). Runs in its own venv (~/kvllm)
on an on-demand GPU machine.

    python replay_vllm.py --model 4b --cells 4b_STEP_M_native_na_cuda,4b_STABLE_50_far_cuda \
        --concurrency 1 --out results/latency_4b_c1.jsonl

Replays each cell's recorded prompt token ids (``results/cells/<cell>.prompts.jsonl.gz``)
with the recorded output length forced. Warm-up on synthetic prompts, then the prefix cache
is reset so every cell pays its own cold prefills. Concurrency 1: episodes in order, one
request at a time. Concurrency k: k episodes interleaved, each still sequential.
"""

from __future__ import annotations

import argparse
import gzip
import json
import platform
import time
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def driver_version() -> str | None:
    """NVIDIA driver version from nvidia-smi, or None if unavailable."""
    import subprocess

    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip().splitlines()[0] if r.returncode == 0 and r.stdout.strip() else None


def request_params(n_out: int) -> dict:
    return {"max_tokens": n_out, "min_tokens": n_out, "temperature": 0.0, "ignore_eos": True}


def schedule(episodes: "OrderedDict[tuple, list[dict]]", concurrency: int) -> list[list[dict]]:
    """Waves of requests. Each wave holds at most ``concurrency`` requests, never two from the
    same episode; an episode's decisions stay in order; finished episodes are replaced by the
    next ones in input order."""
    queue = [(k, list(v)) for k, v in episodes.items()]
    active, waves = [], []
    while queue or active:
        while queue and len(active) < concurrency:
            active.append(queue.pop(0))
        wave = []
        for (domain, key), decs in active:
            d = decs.pop(0)
            wave.append({"domain": domain, "key": key, **d})
        waves.append(wave)
        active = [(k, v) for k, v in active if v]
    return waves


def load_cell(cell: str) -> "OrderedDict[tuple, list[dict]]":
    eps = OrderedDict()
    with gzip.open(ROOT / "results" / "cells" / f"{cell}.prompts.jsonl.gz", "rt") as fh:
        for line in fh:
            r = json.loads(line)
            eps.setdefault((r["domain"], r["key"]), []).append({"i": r["i"], "ids": r["ids"], "n_out": r["n_out"]})
    for v in eps.values():
        v.sort(key=lambda d: d["i"])
    return eps


def main():
    import sys

    import torch
    import vllm
    from vllm import LLM, SamplingParams
    from vllm.inputs import TokensPrompt

    sys.path.insert(0, str(ROOT / "scripts"))
    from common import HF_CACHE, MODELS

    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="4b", choices=list(MODELS))
    ap.add_argument("--cells", required=True)
    ap.add_argument("--concurrency", type=int, default=1)
    ap.add_argument("--max-model-len", type=int, default=40960)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    mid, rev = MODELS[args.model]
    llm = LLM(model=mid, revision=rev, download_dir=str(HF_CACHE), dtype="bfloat16", enable_prefix_caching=True,
              max_model_len=args.max_model_len, gpu_memory_utilization=0.9, seed=20261101)
    out = open(args.out, "a")
    out.write(json.dumps({"meta": True, "vllm": vllm.__version__, "torch": torch.__version__,
                          "gpu": torch.cuda.get_device_name(0), "driver": driver_version(), "host": platform.node(), "model": mid,
                          "revision": rev, "concurrency": args.concurrency, "dtype": "bfloat16"}) + "\n")
    warm = [TokensPrompt(prompt_token_ids=list(range(1000, 1000 + n))) for n in (256, 1024, 4096)] * 4
    llm.generate(warm, SamplingParams(**request_params(16)), use_tqdm=False)
    for cell in args.cells.split(","):
        llm.reset_prefix_cache()
        for wave in schedule(load_cell(cell), args.concurrency):
            prompts = [TokensPrompt(prompt_token_ids=r["ids"]) for r in wave]
            params = [SamplingParams(**request_params(r["n_out"])) for r in wave]
            t = time.perf_counter()
            res = llm.generate(prompts, params, use_tqdm=False)
            wall = time.perf_counter() - t
            for r, o in zip(wave, res):
                m = getattr(o, "metrics", None)
                ttft = (m.first_token_time - m.arrival_time) if m is not None and getattr(m, "first_token_time", None) else None
                out.write(json.dumps({"cell": cell, "domain": r["domain"], "key": r["key"], "i": r["i"],
                                      "prompt_len": len(r["ids"]), "n_out": r["n_out"], "wave_s": wall,
                                      "wave_size": len(wave), "ttft_s": ttft,
                                      "cached_tokens": getattr(o, "num_cached_tokens", None)}) + "\n")
        out.flush()
        print("done", cell, flush=True)


if __name__ == "__main__":
    main()
