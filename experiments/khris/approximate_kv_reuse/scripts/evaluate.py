"""Phase B: replay every decision t>=1 of every Phase A episode under all conditions.

Resumable: (domain, key, i) already in the output are skipped (the episode's earlier
FULL caches are recomputed as needed).

    python scripts/evaluate.py --out results/phaseB_decisions.jsonl
"""

from __future__ import annotations

import argparse
import json
import random
import time

import torch

from common import RESULTS, SEED, canon, load_model, load_tokenizer, parse_calls
from compose import ModuleCache, align, compose, layout, lcp
from engine import Engine, NameConstraint, Stats

COMPOSED = [
    ("PC_H", "H", "none"),
    ("EPIC16_H", "H", "epic:16"),
    ("EPIC128_H", "H", "epic:128"),
    ("CB15_H", "H", "cb:0.15"),
    ("PC_TH", "TH", "none"),
    ("EPIC16_TH", "TH", "epic:16"),
    ("CB15_TH", "TH", "cb:0.15"),
]


def summarize(E, out, ref_out, logits, ref_logits, allowed):
    text = E.text(out)
    calls, plain, err = parse_calls(text)
    div = next((i for i, (a, b) in enumerate(zip(out, ref_out)) if a != b), None)
    if div is None and len(out) != len(ref_out):
        div = min(len(out), len(ref_out))
    lp = torch.log_softmax(logits, -1)
    lr = torch.log_softmax(ref_logits, -1)
    kl = float((lr.exp() * (lr - lp)).sum())
    return {
        "text": text,
        "canon": canon(calls),
        "names": [c["name"] for c in calls],
        "parse_error": err,
        "no_call": not calls and not err,
        "inadmissible": any(c["name"] not in allowed for c in calls),
        "text_equal": out == ref_out,
        "first_div": div,
        "kl_first": kl,
        "top1_equal": int(torch.argmax(logits)) == int(torch.argmax(ref_logits)),
        "n_out": len(out),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", default=str(RESULTS / "phaseA_episodes.jsonl"))
    ap.add_argument("--out", default=str(RESULTS / "phaseB_decisions.jsonl"))
    ap.add_argument("--max-new", type=int, default=256)
    args = ap.parse_args()
    eps = [json.loads(l) for l in open(args.episodes)]
    done = set()
    try:
        done = {(r["domain"], r["key"], r["i"]) for r in map(json.loads, open(args.out))}
    except FileNotFoundError:
        pass

    tok = load_tokenizer()
    E = Engine(load_model(), tok)
    rng = random.Random(SEED)
    mods = ModuleCache(E)
    t_all = time.time()
    for ep in eps:
        ds = ep["decisions"]
        if len(ds) < 2:
            continue
        todo = [i for i in range(1, len(ds)) if (ep["domain"], ep["key"], i) not in done]
        if not todo:
            continue
        stale = None
        prevL = None
        prev_stable = None
        for i, d in enumerate(ds):
            if i > max(todo):
                break
            L = layout(tok, d["system"], d["messages"], d["tools"])
            allowed = [t["name"] for t in d["tools"]]
            st_full = Stats()
            kv, lg_full = E.prefill_full(L.ids, args.max_new, stats=st_full)
            n_prompt = L.n
            full_out = E.decode(kv, lg_full, args.max_new, stats=st_full)
            stable_ids = layout(tok, d["system"], d["messages"], d["all_tools"]).ids if d["all_tools"] else None
            if i in todo:
                rec = {"domain": ep["domain"], "key": ep["key"], "i": i, "episode_ok": ep.get("ok"),
                       "n_prompt": n_prompt, "n_tools": len(allowed), "tools": allowed,
                       "prev_tools": [t["name"] for t in ds[i - 1]["tools"]],
                       "full_equal_phaseA": full_out == d["out_ids"], "conds": {}}
                rec["conds"]["FULL"] = {**summarize(E, full_out, full_out, lg_full, lg_full, allowed),
                                        "cost": n_prompt, "t_prefill": st_full.t_prefill}
                rec["conds"]["PREFIX"] = {"cost": n_prompt - lcp(prevL.ids, L.ids), "same_as": "FULL"}
                try:
                    pair = align(prevL, L)
                    rec["aligned"] = True
                    rec["h_len"], rec["d_len"] = pair.h_len, L.n - pair.d_start
                    rec["t_len"] = L.r_start - L.s_end
                except ValueError as exc:
                    pair = None
                    rec["aligned"] = False
                    rec["align_error"] = str(exc)
                # STABLE: full inventory + name mask
                if stable_ids is not None:
                    st = Stats()
                    kvs, lgs = E.prefill_full(stable_ids, args.max_new, stats=st)
                    con = NameConstraint(tok, allowed)
                    o = E.decode(kvs, lgs, args.max_new, constrain=con, stats=st)
                    del kvs
                    rec["conds"]["STABLE"] = {**summarize(E, o, full_out, lgs, lg_full, allowed),
                                              "cost": len(stable_ids) - lcp(prev_stable, stable_ids),
                                              "n_prompt": len(stable_ids), "masked_steps": con.masked_steps}
                # SHUF noise band
                if len(allowed) >= 2:
                    perm = list(d["tools"])
                    while [t["name"] for t in perm] == allowed:
                        rng.shuffle(perm)
                    Ls = layout(tok, d["system"], d["messages"], perm)
                    kvh, lgh = E.prefill_full(Ls.ids, args.max_new)
                    o = E.decode(kvh, lgh, args.max_new)
                    del kvh
                    rec["conds"]["SHUF"] = {**summarize(E, o, full_out, lgh, lg_full, allowed), "cost": Ls.n}
                if pair is not None:
                    for name, scope, rep in COMPOSED:
                        kvc, lgc, st, n_reused = compose(E, stale, pair, scope, rep, mods, args.max_new)
                        o = E.decode(kvc, lgc, args.max_new, stats=st)
                        del kvc
                        rec["conds"][name] = {**summarize(E, o, full_out, lgc, lg_full, allowed),
                                              "cost": st.token_layers / E.L, "n_reused": n_reused,
                                              "t_prefill": st.t_prefill}
                rec["module_token_layers_cum"] = mods.token_layers
                with open(args.out, "a") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                c = rec["conds"]
                print(f"{ep['domain']} {ep['key']} i={i} n={n_prompt} tools={len(allowed)} "
                      + " ".join(f"{k}={'=' if v.get('text_equal') else 'x'}" for k, v in c.items() if "text_equal" in v)
                      + f" t={time.time()-t_all:.0f}s", flush=True)
            # this decision's FULL prompt cache is the next decision's stale cache
            stale, prevL, prev_stable = kv, L, stable_ids


if __name__ == "__main__":
    main()
