"""TF-CHAIN: teacher-forced replay along each Phase A reference trajectory, where
decision i composes from the *composed* cache of decision i-1 (decision 0 is FULL).
Staleness can compound; the history stays the reference's.

One record per (domain, key, i, method). Resumable: finished records are skipped and
the chain of an unfinished episode is rebuilt from decision 0.

    python scripts/tfchain.py --out results/tfchain.jsonl [--max-i 1]
"""

from __future__ import annotations

import argparse
import json
import time

from common import KV2_RESULTS, RESULTS, canon, load_model, load_tokenizer, parse_calls
from compose import ModuleCache, align, compose, layout
from engine import Engine, Stats

METHODS = {"PC_H": "none", "CB15_H": "cb:0.15", "EPIC128_H": "epic:128"}


def list_changes(names: list[list[str]], c: int, i: int) -> int:
    """Number of list changes j in (c, i]: admissible names differ between j-1 and j."""
    return sum(names[j] != names[j - 1] for j in range(c + 1, i + 1))


def summarize(E, out, ref_ids, allowed):
    text = E.text(out)
    calls, _, err = parse_calls(text)
    div = next((k for k, (a, b) in enumerate(zip(out, ref_ids)) if a != b), None)
    if div is None and len(out) != len(ref_ids):
        div = min(len(out), len(ref_ids))
    return {
        "text": text,
        "canon": canon(calls),
        "names": [c["name"] for c in calls],
        "parse_error": err,
        "no_call": not calls and not err,
        "inadmissible": any(c["name"] not in allowed for c in calls),
        "text_equal": out == ref_ids,
        "first_div": div,
        "n_out": len(out),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", default=str(KV2_RESULTS / "phaseA_episodes.jsonl"))
    ap.add_argument("--out", default=str(RESULTS / "tfchain.jsonl"))
    ap.add_argument("--max-i", type=int, default=10**9)
    ap.add_argument("--max-new", type=int, default=256)
    args = ap.parse_args()
    eps = [json.loads(l) for l in open(args.episodes)]
    done = set()
    try:
        done = {(r["domain"], r["key"], r["i"], r["method"]) for r in map(json.loads, open(args.out))}
    except FileNotFoundError:
        pass

    tok = load_tokenizer()
    E = Engine(load_model(), tok)
    mods = ModuleCache(E)  # unused for scope H; compose() requires one
    t_all = time.time()
    for ep in eps:
        ds = ep["decisions"]
        last = min(len(ds) - 1, args.max_i)
        todo = {m: [i for i in range(1, last + 1) if (ep["domain"], ep["key"], i, m) not in done]
                for m in METHODS}
        if not any(todo.values()):
            continue
        need = max(max(v) for v in todo.values() if v)
        Ls = [layout(tok, d["system"], d["messages"], d["tools"]) for d in ds[: need + 1]]
        names = [[t["name"] for t in d["tools"]] for d in ds]
        kv0, _ = E.prefill_full(Ls[0].ids, args.max_new)
        for m, rep in METHODS.items():
            if not todo[m]:
                continue
            stale, born = kv0, [0] * Ls[0].n  # born[slot] = step it was last computed at all layers
            for i in range(1, max(todo[m]) + 1):
                P, C, d = Ls[i - 1], Ls[i], ds[i]
                allowed = names[i]
                rec = {"domain": ep["domain"], "key": ep["key"], "i": i, "method": m,
                       "episode_ok": ep.get("ok"), "tools": allowed, "prev_tools": names[i - 1],
                       "n_prompt": C.n}
                try:
                    pair = align(P, C)
                except ValueError as exc:
                    pair = None
                    rec.update({"aligned": False, "align_error": str(exc)})
                if pair is None:  # fall back to FULL and restart the chain here
                    st = Stats()
                    kv, lg = E.prefill_full(C.ids, args.max_new, stats=st)
                    nb = [i] * C.n
                    rec.update({"fallback": True, "depth": 0, "cost": C.n})
                else:
                    track: list[int] = []
                    kv, lg, st, n_reused = compose(E, stale, pair, "H", rep, mods, args.max_new, track=track)
                    h0, h1 = pair.h_cur, pair.d_start
                    nb = [i] * C.n
                    nb[h0:h1] = born[P.r_start : P.n]
                    for t in track:
                        nb[t] = i
                    oldest = min(nb[h0:h1])
                    rec.update({
                        "aligned": True, "fallback": False, "h_len": pair.h_len, "d_len": C.n - h1,
                        "n_reused": n_reused, "n_repaired": len(set(track)),
                        "oldest_born": oldest, "depth": list_changes(names, oldest, i),
                        "h_frac_older_than_prev": sum(b < i - 1 for b in nb[h0:h1]) / max(1, h1 - h0),
                        "cost": st.token_layers / E.L,
                    })
                out = E.decode(kv, lg, args.max_new)
                rec.update(summarize(E, out, d["out_ids"], allowed))
                if i in todo[m]:
                    with open(args.out, "a") as fh:
                        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    print(f"{m} {ep['domain']} {ep['key']} i={i} depth={rec['depth']} "
                          f"eq={'=' if rec['text_equal'] else 'x'} t={time.time()-t_all:.0f}s", flush=True)
                stale, born = kv, nb
            del stale
        del kv0


if __name__ == "__main__":
    main()
