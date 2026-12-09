"""KV4 closed-loop cells: ACORN episodes under one adapter condition (REQUEST §3.2).

Each condition is two adapter switches plus ACORN's ``mask_granularity``:

    STEP     the tool list ACORN passes, no name mask            (= KV2 FULL / Phase A)
    STEP_M   the tool list ACORN passes, decode-time name mask
    FULLINV  real inventory + distractors, no name mask
    STABLE   real inventory + distractors, name mask             (= KV2 STABLE at native N)
    HINT     ACORN hint mode (stage tools + "[ACORN] Currently permitted tools" message)

    python scripts/closedloop.py --model 4b --cond STABLE --n 50 --arm far --device cuda

Replaces KV2/KV3's ReuseACORN (KV4 runs no KV-reuse methods). Resumable by (domain, key).
"""

from __future__ import annotations

import argparse
import gzip
import json
import platform
import socket
import subprocess
import sys
import time
import traceback
from pathlib import Path

import torch

from collect import QwenACORN, run_episode
from common import DOMAINS, RESULTS, SOPBENCH, canon, check_vendor, load_model, load_tokenizer, parse_calls, render, sha
from engine import Engine, NameConstraint, Stats

# cond -> (tool list in the prompt, decode-time name mask, ACORN mask_granularity)
CONDS = {
    "STEP": ("step", False, "step"),
    "STEP_M": ("step", True, "step"),
    "FULLINV": ("full", False, "step"),
    "STABLE": ("full", True, "step"),
    "HINT": ("step", False, "hint"),
}
OOM_EXIT = 3


def cell_id(model, cond, n, arm, device) -> str:
    return f"{model}_{cond}_{n}_{arm}_{device}"


class LoggingNameConstraint(NameConstraint):
    """NameConstraint that also records, for every step where the mask changed the greedy
    token, (decode step, the unconstrained argmax token's text)."""

    def __init__(self, tok, allowed):
        super().__init__(tok, allowed)
        self.overridden: list[tuple[int, str]] = []

    def __call__(self, out_ids, logits):
        top = int(torch.argmax(logits))
        choice = super().__call__(out_ids, logits)
        if choice != top:
            self.overridden.append((len(out_ids), self.tok.decode([top], skip_special_tokens=False)))
        return choice


def _lcp(a: list[int], b: list[int]) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


class KV4ACORN(QwenACORN):
    """ACORN model adapter for one KV4 condition. ``prefix_reuse`` reuses the exact KV of
    the longest common token prefix with the previous call (GPU cells); off reproduces
    KV2's full prefill every call (Mac cells)."""

    def __init__(self, engine, cond, model="4b", prefix_reuse=True, max_new=256):
        super().__init__(engine, max_new)
        self.cond = cond
        self.model = model
        self.list_mode, self.mask, _ = CONDS[cond]
        self.prefix_reuse = prefix_reuse
        self.real_names: set[str] = set()
        self.prev = None  # (filled ids: prompt + generated, kv)
        self.prev_prompt: list[int] = []
        self.prompt_log: list[dict] = []

    def prompt_tools(self, tools):
        return self.full_tools if self.list_mode == "full" else tools

    def generate(self, messages, tools, system=None):
        from acorn.models.base import ModelTurn, ToolCall

        E = self.E
        shown = self.prompt_tools(tools)
        text = render(E.tok, system, messages, shown, model=self.model)
        ids = E.tok(text, add_special_tokens=False)["input_ids"]
        st = Stats()
        if self.prefix_reuse and self.prev is not None:
            prev_ids, prev_kv = self.prev
            self.prev = None
            kv, lg, lcp = E.prefill_reuse(prev_kv, prev_ids, ids, self.max_new, stats=st)
            del prev_kv
        else:
            self.prev = None
            kv, lg = E.prefill_full(ids, self.max_new, stats=st)
            lcp = 0
        con = LoggingNameConstraint(E.tok, [t["name"] for t in tools]) if self.mask else None
        out = E.decode(kv, lg, self.max_new, constrain=con, stats=st)
        if self.prefix_reuse:
            self.prev = (ids + out[: kv.n - len(ids)], kv)
        else:
            del kv
        gen = E.text(out)
        calls, plain, err = parse_calls(gen)
        lcp_prompt = _lcp(self.prev_prompt, ids)
        self.prev_prompt = ids
        self.prompt_log.append({"i": len(self.log), "ids": ids, "n_out": len(out)})
        self.log.append({
            "i": len(self.log), "cond": self.cond, "n_prompt": len(ids),
            "lcp": lcp,  # tokens whose KV was reused (prefix reuse)
            "lcp_prompt": lcp_prompt,  # LCP with the previous prompt (KV2's STABLE accounting)
            "computed": len(ids) - lcp,
            "tools": [t["name"] for t in tools], "n_shown": len(shown),
            "shown_sha": sha([t["name"] for t in shown]),
            "masked_steps": con.masked_steps if con else 0,
            "overridden": con.overridden if con else [],
            "unknown_called": [c["name"] for c in calls if c["name"] not in self.real_names],
            "text": gen, "calls": calls, "canon": canon(calls), "parse_error": err,
            "n_out": len(out), "t_prefill": st.t_prefill, "t_decode": st.t_decode,
        })
        return ModelTurn(
            text=plain if calls else gen,
            tool_calls=[ToolCall(name=c["name"], args=c["args"]) for c in calls],
            usage={"input": len(ids), "output": len(out), "total": len(ids) + len(out), "cached": lcp},
        )


def _is_oom(exc: BaseException) -> bool:
    return isinstance(exc, torch.cuda.OutOfMemoryError) or "out of memory" in str(exc).lower()


def run_cell(out_path, domains, rows, make_adapter, inventory_for=None, mask_granularity="step",
             meta=None, after_episode=None) -> int:
    """Run (resumably) every (domain, row) episode into ``out_path``. Returns 0, or
    OOM_EXIT after writing one error record when the device runs out of memory."""
    from benchmarks.amazon_sopbench.pack import load_pack
    from distractors import real_positions

    out_path = Path(out_path)
    done = set()
    if out_path.exists():
        done = {(r["domain"], r["key"]) for r in map(json.loads, out_path.read_text().splitlines())}
    t0 = time.time()
    for d in domains:
        pack = load_pack(SOPBENCH / f"{d}_sop")
        inv = inventory_for(d) if inventory_for else None
        for row in pack.rows[:rows]:
            key = str(row[pack.key_field])
            if (d, key) in done:
                continue
            ad = make_adapter()
            te = time.time()
            rec = {"domain": d, "key": key, **(meta or {})}
            code = 0
            try:
                rec.update(run_episode(d, pack, row, ad, mask_granularity=mask_granularity, inventory=inv))
            except Exception as exc:  # noqa: BLE001 - one row never kills the run, except OOM
                rec.update({"ok": False, "error": repr(exc)[:500], "tb": traceback.format_exc()[-2000:]})
                if _is_oom(exc):
                    code = OOM_EXIT
            rec["decisions"] = ad.log
            rec["inventory_n"] = len(inv) if inv else None
            real = [{"name": x} for x in getattr(ad, "real_names", ())]
            rec["real_positions"] = real_positions(inv, real) if inv else None
            rec["wall_s"] = round(time.time() - te, 2)
            with open(out_path, "a") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if getattr(ad, "prompt_log", None):
                with gzip.open(str(out_path).replace(".jsonl", ".prompts.jsonl.gz"), "at") as fh:
                    for p in ad.prompt_log:
                        fh.write(json.dumps({"domain": d, "key": key, **p}) + "\n")
            print(f"{(meta or {}).get('cell', '')} {d} {key}: ok={rec.get('ok')} calls={len(ad.log)} "
                  f"unknown={len(rec.get('unknown_called', []))} {rec['wall_s']}s total={time.time()-t0:.0f}s",
                  flush=True)
            if after_episode:
                after_episode(out_path)
            if code:
                return code
    return 0


def machine_meta(device: str) -> dict:
    gpu = torch.cuda.get_device_name(0) if device.startswith("cuda") else None
    return {"host": socket.gethostname(), "platform": platform.platform(), "device": device, "gpu": gpu,
            "torch": torch.__version__}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="4b", choices=["4b", "8b"])
    ap.add_argument("--cond", required=True, choices=list(CONDS))
    ap.add_argument("--n", default="native")
    ap.add_argument("--arm", default="far", choices=["far", "near"])
    ap.add_argument("--device", default="mps")
    ap.add_argument("--rows", type=int, default=12)
    ap.add_argument("--domains", default=",".join(DOMAINS))
    ap.add_argument("--prefix-reuse", action=argparse.BooleanOptionalAction, default=None,
                    help="default: on for cuda, off for mps (KV2-identical computation)")
    ap.add_argument("--s3", default=None, help="s3:// prefix to sync the out file to after each episode")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    check_vendor()
    list_mode, _, granularity = CONDS[args.cond]
    arm = args.arm if list_mode == "full" else "na"
    n = args.n if list_mode == "full" else "native"
    cid = cell_id(args.model, args.cond, n, arm, args.device.split(":")[0])
    out = Path(args.out or RESULTS / "cells" / f"{cid}.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    reuse = args.prefix_reuse if args.prefix_reuse is not None else args.device.startswith("cuda")

    inventory_for = None
    if list_mode == "full":
        from distractors import build_inventory, far_pool, near_pool, registry_tools

        def inventory_for(d):
            real = registry_tools(d)
            if n == "native":
                return real
            pool = far_pool(d, [t["name"] for t in real]) if arm == "far" else near_pool(d)
            return build_inventory(real, pool, int(n), d, arm)

    E = Engine(load_model(args.model, device=args.device), load_tokenizer(args.model))
    meta = {"cell": cid, "model": args.model, "cond": args.cond, "n": n, "arm": arm, "prefix_reuse": reuse,
            "machine": machine_meta(args.device)}

    def sync(path):
        if args.s3:
            for p in (path, Path(str(path).replace(".jsonl", ".prompts.jsonl.gz"))):
                if p.exists():
                    subprocess.run(["aws", "s3", "cp", "--only-show-errors", str(p), f"{args.s3.rstrip('/')}/{p.name}"],
                                   check=False)

    code = run_cell(out, args.domains.split(","), args.rows,
                    lambda: KV4ACORN(E, args.cond, model=args.model, prefix_reuse=reuse),
                    inventory_for=inventory_for, mask_granularity=granularity, meta=meta, after_episode=sync)
    sys.exit(code)


if __name__ == "__main__":
    main()
