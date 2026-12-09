"""Write results/inventory_<arm>.json: per domain and N, the inventory names, where the real
tools land, and the rendered prompt size (4B tokenizer, one fixed user message)."""

from __future__ import annotations

import argparse
import json

from common import DOMAINS, RESULTS, load_tokenizer, render
from distractors import build_inventory, far_pool, real_positions, registry_tools

GRID = [25, 50, 100, 200]
MSG = [{"role": "user", "content": "Process the item."}]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="far", choices=["far", "near"])
    args = ap.parse_args()
    tok = load_tokenizer()

    def ntok(tools):
        return len(tok(render(tok, None, MSG, tools), add_special_tokens=False)["input_ids"])

    out = {}
    for d in DOMAINS:
        real = registry_tools(d)
        if args.arm == "far":
            pool = far_pool(d, [t["name"] for t in real])
        else:
            from distractors import near_pool

            pool = near_pool(d)
        rows = {"native": {"n": len(real), "names": [t["name"] for t in real], "prompt_tokens": ntok(real)}}
        grid = GRID if args.arm == "far" else [g for g in GRID if g <= 50]
        for n in grid:
            inv = build_inventory(real, pool, n, d, args.arm)
            rows[str(n)] = {
                "n": n,
                "names": [t["name"] for t in inv],
                "real_positions": real_positions(inv, real),
                "sources": {s: sum(t.get("source") == s for t in inv) for s in ("sopbench", "bfcl", "near")},
                "prompt_tokens": ntok(inv),
            }
        out[d] = rows
        print(d, {k: v["prompt_tokens"] for k, v in rows.items()}, flush=True)
    (RESULTS / f"inventory_{args.arm}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
