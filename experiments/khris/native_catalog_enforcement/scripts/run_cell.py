"""Run one cell (model x arm x catalog) on a set of episodes with Qwen3 through KV5's engine.

    python -I -B scripts/run_cell.py --model 4b --arm BLOCK --catalog native --set dev \
        [--ids bank:transfer_funds#0,...] [--device mps] [--tag pilot]

Output (resumable by episode; finished episodes are skipped):
    results/<tag>/<cell>.episodes.jsonl      one record per episode
    results/<tag>/<cell>.decisions.jsonl.gz  one record per decision (raw output included)
    results/<tag>/<cell>.status.json         progress, pid, machine
Cell id: <model>_<arm>_<catalog>_<device>. The test set is refused unless --allow-test is given.
"""
import argparse
import gzip
import json
import os
import platform
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
import warnings  # noqa: E402

warnings.simplefilter("ignore")

import arms as A  # noqa: E402
import common  # noqa: E402
import loop as L  # noqa: E402
import sopenv as E  # noqa: E402


def episode_list(set_name, ids):
    cfg = json.loads((P.KV6 / "configs" / "episodes.json").read_text())
    out = []
    for d, labs in cfg[set_name].items():
        for lab, lst in labs.items():
            out += [(d, i) for i in lst]
    if ids:
        want = [tuple(x.split(":", 1)) for x in ids.split(",")]
        bad = [w for w in want if w not in out]
        if bad:
            raise SystemExit(f"not in the {set_name} set: {bad}")
        out = want
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="4b", choices=["4b", "8b"])
    ap.add_argument("--arm", required=True, choices=A.ARMS)
    ap.add_argument("--catalog", required=True, choices=["native", "pooled"])
    ap.add_argument("--set", default="dev", choices=["dev", "test"])
    ap.add_argument("--allow-test", action="store_true")
    ap.add_argument("--ids", default=None)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--tag", default="pilot")
    ap.add_argument("--max-new", type=int, default=1024)
    ap.add_argument("--no-prefix-reuse", action="store_true")
    args = ap.parse_args()
    if args.set == "test" and not args.allow_test:
        raise SystemExit("test-set episodes need --allow-test (REQUEST §3.6: not before the gates and the planner's go)")
    eps = episode_list(args.set, args.ids)
    outdir = P.KV6 / "results" / args.tag
    outdir.mkdir(parents=True, exist_ok=True)
    cell = f"{args.model}_{args.arm}_{args.catalog}_{args.device}"
    ep_path = outdir / f"{cell}.episodes.jsonl"
    dec_path = outdir / f"{cell}.decisions.jsonl.gz"
    st_path = outdir / f"{cell}.status.json"
    done = set()
    if ep_path.exists():
        for line in ep_path.read_text().splitlines():
            r = json.loads(line)
            done.add((r["domain"], r["id"]))
    todo = [e for e in eps if e not in done]
    machine = {"host": socket.gethostname(), "platform": platform.platform(), "device": args.device,
               "python": sys.version.split()[0]}
    status = {"cell": cell, "pid": os.getpid(), "n_total": len(eps), "n_done": len(done), "state": "loading",
              "machine": machine, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    st_path.write_text(json.dumps(status, indent=1))
    if not todo:
        status["state"] = "done"
        st_path.write_text(json.dumps(status, indent=1))
        return
    import torch

    from engine import Engine

    tok = common.load_tokenizer(args.model)
    model = common.load_model(args.model, "float32", args.device)
    eng = Engine(model, tok)
    pol = L.ModelPolicy(eng, tok, args.model, max_new=args.max_new, prefix_reuse=not args.no_prefix_reuse)
    import transformers

    meta = {"model": common.MODELS[args.model], "dtype": "float32", "torch": torch.__version__,
            "transformers": transformers.__version__, "machine": machine, "max_new": args.max_new,
            "prefix_reuse": not args.no_prefix_reuse, "decoding": "greedy",
            "gpu": torch.cuda.get_device_name(0) if args.device.startswith("cuda") else None,
            "cuda": torch.version.cuda if args.device.startswith("cuda") else None}
    for d, i in todo:
        status.update(state="running", current=f"{d}:{i}")
        st_path.write_text(json.dumps(status, indent=1))
        t0 = time.time()
        if args.device.startswith("cuda"):
            torch.cuda.reset_peak_memory_stats()
        ep, dec = L.run_episode(d, E.task_by_id(d, i), args.arm, args.catalog, pol)
        ep.update(model=args.model, cell=cell, seconds=time.time() - t0, meta=meta)
        if args.device == "mps":
            ep["mps_driver_gb"] = round(torch.mps.driver_allocated_memory() / 2**30, 2)
        elif args.device.startswith("cuda"):
            ep["cuda_peak_allocated_gb"] = round(torch.cuda.max_memory_allocated() / 2**30, 2)
            ep["cuda_peak_reserved_gb"] = round(torch.cuda.max_memory_reserved() / 2**30, 2)
        with gzip.open(dec_path, "at") as f:
            for r in dec:
                f.write(json.dumps(dict(r, domain=d, id=i), default=str) + "\n")
        with ep_path.open("a") as f:
            f.write(json.dumps(ep, default=str) + "\n")
        status["n_done"] += 1
        status["last"] = {"id": f"{d}:{i}", "S": ep["S"], "error": ep["error"], "seconds": round(ep["seconds"], 1)}
        st_path.write_text(json.dumps(status, indent=1))
    status["state"] = "done"
    status["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    st_path.write_text(json.dumps(status, indent=1))


if __name__ == "__main__":
    main()
