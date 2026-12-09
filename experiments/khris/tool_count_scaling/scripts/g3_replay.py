"""Gate G3 (REQUEST §6): the fp32 engine on CUDA reproduces the Mac on KV2's Phase A decisions.

GPU:  python scripts/g3_replay.py --device cuda            → results/g3_cuda.jsonl
Mac:  python scripts/g3_replay.py --device mps --margins   → results/g3_margins_mps.json
Then: python scripts/gates_kv4.py g3

For each logged Phase A model call: re-render the prompt (its sha must equal the logged one),
full prefill + greedy decode, and compare the token ids with the Mac's logged ``out_ids``.
Within an episode it also decodes each call from ``prefill_reuse`` of the previous call
and checks that the text equals the full-prefill text on the same device.
"""

from __future__ import annotations

import argparse
import json

import torch

from common import KV2_RESULTS, RESULTS, load_model, load_tokenizer, render, sha
from engine import Engine
from gates_kv4 import first_divergence

MAX_NEW = 256


def episodes():
    return [json.loads(line) for line in open(KV2_RESULTS / "phaseA_episodes.jsonl")]


def prompt_ids(E, dec):
    ids = E.tok(render(E.tok, dec["system"], dec["messages"], dec["tools"]), add_special_tokens=False)["input_ids"]
    if sha(ids) != dec["prompt_sha"]:
        raise RuntimeError("re-rendered prompt differs from the logged Phase A prompt")
    return ids


def replay(device: str, out_path):
    E = Engine(load_model("4b", device=device), load_tokenizer("4b"))
    done = set()
    if out_path.exists():
        done = {(r["domain"], r["key"], r["i"]) for r in map(json.loads, out_path.read_text().splitlines())}
    for ep in episodes():
        prev = None
        for dec in ep["decisions"]:
            k = (ep["domain"], ep["key"], dec["i"])
            ids = prompt_ids(E, dec)
            kv, lg = E.prefill_full(ids, MAX_NEW)
            out = E.decode(kv, lg, MAX_NEW)
            del kv
            if prev is not None:
                kvr, lgr, lcp = E.prefill_reuse(prev[1], prev[0], ids, MAX_NEW)
                out_r = E.decode(kvr, lgr, MAX_NEW)
                prev = (ids + out_r[: kvr.n - len(ids)], kvr)
            else:
                kvr, lgr = E.prefill_full(ids, MAX_NEW)
                out_r, lcp = E.decode(kvr, lgr, MAX_NEW), 0
                prev = (ids + out_r[: kvr.n - len(ids)], kvr)
            if k in done:
                continue
            row = {"domain": ep["domain"], "key": ep["key"], "i": dec["i"], "n_prompt": len(ids), "lcp": lcp,
                   "div": first_divergence(out, dec["out_ids"]), "reuse_match": out_r == out,
                   "out_ids": out, "device": torch.cuda.get_device_name(0) if device.startswith("cuda") else device}
            with open(out_path, "a") as fh:
                fh.write(json.dumps(row) + "\n")
            print(k, "div", row["div"], "reuse", row["reuse_match"], flush=True)


def margins(device: str, rows_path, out_path):
    """Mac top-2 logit margin at the first token where the GPU output diverged."""
    E = Engine(load_model("4b", device=device), load_tokenizer("4b"))
    rows = {(r["domain"], r["key"], r["i"]): r for r in map(json.loads, open(rows_path)) if r["div"] is not None}
    res = []
    for ep in episodes():
        for dec in ep["decisions"]:
            k = (ep["domain"], ep["key"], dec["i"])
            if k not in rows:
                continue
            j = rows[k]["div"]
            ids = prompt_ids(E, dec) + dec["out_ids"][:j]
            _, lg = E.prefill_full(ids, 1)
            top = torch.topk(lg, 2).values
            res.append({"domain": k[0], "key": k[1], "i": k[2], "token": j, "margin": float(top[0] - top[1])})
            print(k, "margin", res[-1]["margin"], flush=True)
    out_path.write_text(json.dumps(res, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--margins", action="store_true")
    args = ap.parse_args()
    if args.margins:
        margins(args.device, RESULTS / "g3_cuda.jsonl", RESULTS / "g3_margins_mps.json")
    else:
        replay(args.device, RESULTS / "g3_cuda.jsonl")


if __name__ == "__main__":
    main()
