"""Gates G1-G3 (REQUEST.md §6). Exit 1 on any failure.

    python scripts/gates.py --episodes results/phaseA_episodes.jsonl --out results/gates.json
"""

from __future__ import annotations

import argparse
import json
import sys

import torch

from common import RESULTS, load_model, load_tokenizer
from compose import ModuleCache, align, compose, layout
from engine import Engine


def pairs_from(episodes, k):
    out = []
    for ep in episodes:
        ds = ep["decisions"]
        for i in range(1, len(ds)):
            if [t["name"] for t in ds[i]["tools"]] != [t["name"] for t in ds[i - 1]["tools"]]:
                out.append((ds[i - 1], ds[i]))
                break
        if len(out) >= k:
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", default=str(RESULTS / "phaseA_episodes.jsonl"))
    ap.add_argument("--out", default=str(RESULTS / "gates.json"))
    args = ap.parse_args()
    eps = [json.loads(l) for l in open(args.episodes)]
    # one changed-list pair per domain where possible
    by_dom = {}
    for ep in eps:
        by_dom.setdefault(ep["domain"], []).append(ep)
    pairs = []
    for d, es in by_dom.items():
        pairs += pairs_from(es, 1)
    pairs = pairs[:3]

    tok = load_tokenizer()
    m = load_model()
    E = Engine(m, tok)
    res = {"G1": [], "G2": [], "G3": []}
    ok = True

    # G1: engine vs HF logits + greedy text
    for _, d in pairs:
        L = layout(tok, d["system"], d["messages"], d["tools"])
        kv, lg = E.prefill_full(L.ids)
        out = E.decode(kv, lg)
        with torch.no_grad():
            ref = m(torch.tensor([L.ids], device=E.dev)).logits[0, -1].float()
            g = m.generate(torch.tensor([L.ids], device=E.dev), max_new_tokens=256, do_sample=False)
        hf_out = g[0, len(L.ids):].tolist()
        diff = float((ref - lg).abs().max())
        same = E.text(out) == E.text(hf_out)
        rec_same = out == d["out_ids"]
        res["G1"].append({"n": L.n, "max_abs_logit": diff, "text_equal_hf": same, "equal_phaseA": rec_same})
        ok &= diff < 1e-2 and same and rec_same

    # G2: rotation identity
    L = layout(tok, pairs[0][1]["system"], pairs[0][1]["messages"], pairs[0][1]["tools"])
    seq = torch.tensor(L.ids[:64])
    for delta in (7, 300, 2048):
        kv1 = E.new_kv(64)
        E.compute(kv1, torch.arange(64), seq)
        kv2 = E.new_kv(64 + delta)
        # same tokens, same context, positions shifted by delta: place them at slots delta..
        # with nothing visible before them (mask by slot index would expose empty slots), so
        # compute with a custom-position forward via rotary on the stored keys instead:
        k_rot = E.rotate(kv1.K[:, :, :64], delta)
        # direct: k at positions p+delta from layer-0 projection
        layer = E.layers[0]
        with torch.no_grad():
            h = m.model.embed_tokens(seq.to(E.dev)[None])[0]
            x = layer.input_layernorm(h)
            k = layer.self_attn.k_norm(layer.self_attn.k_proj(x).view(64, E.kvh, E.d))
            cos, sin = E.cos_sin(torch.arange(delta, delta + 64))
            from engine import rotate_half

            k = (k * cos[:, None] + rotate_half(k) * sin[:, None]).transpose(0, 1)
        diff = float((k_rot[0] - k).abs().max())
        res["G2"].append({"delta": delta, "layer0_max_abs": diff})
        ok &= diff < 1e-3
        del kv2

    # G3: exact composition checks
    mods = ModuleCache(E)
    for prev_d, cur_d in pairs:
        P = layout(tok, prev_d["system"], prev_d["messages"], prev_d["tools"])
        C = layout(tok, cur_d["system"], cur_d["messages"], cur_d["tools"])
        pair = align(P, C)
        stale, _ = E.prefill_full(P.ids)
        kv, lg = E.prefill_full(C.ids)
        full_out = E.decode(kv, lg)
        for scope, rep in (("H", "cb_all"), ("H", f"epic:{pair.h_len}")):
            kv2, lg2, st, _ = compose(E, stale, pair, scope, rep, mods)
            o2 = E.decode(kv2, lg2)
            res["G3"].append({"case": f"{scope}/{rep.split(':')[0]}", "equal": o2 == full_out,
                              "max_abs_logit": float((lg2 - lg).abs().max())})
            ok &= o2 == full_out
        # unchanged list: stale cache of C itself minus its last 5 tokens
        Ct = layout(tok, cur_d["system"], cur_d["messages"], cur_d["tools"])
        Ct.ids = C.ids[:-5]
        p2 = align(Ct, C)
        stale2, _ = E.prefill_full(Ct.ids)
        for scope, rep in (("H", "none"), ("H", "epic:16"), ("H", "cb:0.15")):
            kv3, lg3, _, _ = compose(E, stale2, p2, scope, rep, mods)
            o3 = E.decode(kv3, lg3)
            res["G3"].append({"case": f"same-list {scope}/{rep}", "equal": o3 == full_out,
                              "max_abs_logit": float((lg3 - lg).abs().max())})
            ok &= o3 == full_out
    res["pass"] = bool(ok)
    json.dump(res, open(args.out, "w"), indent=2)
    print(json.dumps(res, indent=2))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
