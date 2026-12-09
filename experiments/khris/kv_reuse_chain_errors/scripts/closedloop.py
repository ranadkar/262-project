"""Closed-loop ACORN episodes where every model call after the first reuses a cache.

Copied from KV2 Phase C. KV3 adds ``--stale``:
  chain  (OWN-CHAIN, KV2 behaviour) reuse the previous call's composed cache;
  exact  (OWN-EXACT) reuse an exact FULL prefill of the model's own previous prompt,
         recomputed by the harness each step (its cost is logged as ``harness_cost``,
         never inside ``cost``).

    python scripts/closedloop.py --mode EPIC128_H --stale exact --out results/ownexact_EPIC128_H.jsonl
Modes: STABLE (full inventory + name mask), PC_H, EPIC16_H, EPIC128_H, CB15_H,
EXACT_H (cb_all, exact composition; gate G3 only).
"""

from __future__ import annotations

import argparse
import json
import time
import traceback

from collect import QwenACORN, run_episode
from common import DOMAINS, RESULTS, SOPBENCH, canon, check_vendor, load_model, load_tokenizer, parse_calls
from compose import ModuleCache, align, compose, layout, lcp
from engine import Engine, NameConstraint, Stats

MODES = {"PC_H": ("H", "none"), "EPIC16_H": ("H", "epic:16"), "CB15_H": ("H", "cb:0.15"),
         "EPIC128_H": ("H", "epic:128"), "EXACT_H": ("H", "cb_all")}


class ReuseACORN(QwenACORN):
    def __init__(self, engine, mode, max_new=256, stale="chain"):
        super().__init__(engine, max_new)
        self.mode = mode
        self.stale = stale
        self.prev = None  # (layout, kv)
        self.mods = ModuleCache(engine)

    def generate(self, messages, tools, system=None):
        from acorn.models.base import ModelTurn, ToolCall

        E = self.E
        st = Stats()
        used = "FULL"
        harness = 0
        if self.mode == "STABLE":
            L = layout(E.tok, system, messages, self.full_tools)
            kv, lg = E.prefill_full(L.ids, self.max_new, stats=st)
            cost = L.n - (lcp(self.prev[0].ids, L.ids) if self.prev else 0)
            con = NameConstraint(E.tok, [t["name"] for t in tools])
            out = E.decode(kv, lg, self.max_new, constrain=con, stats=st)
            used = "STABLE"
        else:
            L = layout(E.tok, system, messages, tools)
            pair = None
            if self.prev is not None:
                try:
                    pair = align(self.prev[0], L)
                except ValueError:
                    pair = None
            if pair is None:
                kv, lg = E.prefill_full(L.ids, self.max_new, stats=st)
                cost = L.n
            else:
                scope, rep = MODES[self.mode]
                stale = self.prev[1]
                if self.stale == "exact":
                    stale, _ = E.prefill_full(self.prev[0].ids, self.max_new)
                    harness = self.prev[0].n
                kv, lg, st, _ = compose(E, stale, pair, scope, rep, self.mods, self.max_new)
                del stale
                cost = st.token_layers / E.L
                used = self.mode
            out = E.decode(kv, lg, self.max_new, stats=st)
        self.prev = (L, None if self.stale == "exact" else kv)
        gen = E.text(out)
        calls, plain, err = parse_calls(gen)
        self.log.append({
            "i": len(self.log), "used": used, "cost": cost, "harness_cost": harness, "n_prompt": L.n,
            "tools": [t["name"] for t in tools], "text": gen, "calls": calls, "canon": canon(calls),
            "parse_error": err, "t_prefill": st.t_prefill, "t_decode": st.t_decode,
        })
        return ModelTurn(
            text=plain if calls else gen,
            tool_calls=[ToolCall(name=c["name"], args=c["args"]) for c in calls],
            usage={"input": L.n, "output": len(out), "total": L.n + len(out), "cached": 0},
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["STABLE", *MODES])
    ap.add_argument("--rows", type=int, default=12)
    ap.add_argument("--domains", default=",".join(DOMAINS))
    ap.add_argument("--stale", default="chain", choices=["chain", "exact"])
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    out_path = args.out or str(RESULTS / f"own{args.stale}_{args.mode}.jsonl")
    check_vendor()
    from benchmarks.amazon_sopbench.pack import load_pack

    done = set()
    try:
        done = {(r["domain"], r["key"]) for r in map(json.loads, open(out_path))}
    except FileNotFoundError:
        pass
    E = Engine(load_model(), load_tokenizer())
    t0 = time.time()
    for d in args.domains.split(","):
        pack = load_pack(SOPBENCH / f"{d}_sop")
        for row in pack.rows[: args.rows]:
            key = str(row[pack.key_field])
            if (d, key) in done:
                continue
            ad = ReuseACORN(E, args.mode, stale=args.stale)
            te = time.time()
            rec = {"domain": d, "key": key, "mode": args.mode, "stale": args.stale}
            try:
                rec.update(run_episode(d, pack, row, ad))
            except Exception as exc:  # noqa: BLE001
                rec.update({"ok": False, "error": repr(exc)[:500], "tb": traceback.format_exc()[-2000:]})
            rec["decisions"] = ad.log
            rec["wall_s"] = round(time.time() - te, 2)
            with open(out_path, "a") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"{args.mode}/{args.stale} {d} {key}: ok={rec.get('ok')} calls={len(ad.log)} "
                  f"blocked={rec.get('blocked')} {rec['wall_s']}s total={time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
