"""KV3 analysis (REQUEST.md §3-§4) -> results/summary.json and results/tables.md.

    python scripts/analysis.py

Inputs: KV2 Phase A (reference), Phase B (TF-EXACT, FULL per decision), Phase C (OWN-CHAIN
PC_H / CB15_H), all read-only; KV3 tfchain.jsonl, ownexact_<m>.jsonl,
ownchain_EPIC128_H.jsonl. Missing KV3 files are skipped (cells reported as n/a).
Empty cells are reported as "n/a (n=0)", never 0.
"""

from __future__ import annotations

import json
import math
import random
from collections import Counter, defaultdict

from common import KV2_RESULTS, RESULTS, SEED

METHODS = ["PC_H", "CB15_H", "EPIC128_H"]
DEGEN = {"no_call", "inadmissible_name", "parse_error"}
B_RESAMPLES = 5000
DEPTH_BINS = ["0", "1", "2", "3", ">=4"]
STEP_BINS = ["1", "2", "3", "4", ">=5"]


# -- statistics -----------------------------------------------------------------------


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(c - h, 4), round(c + h, 4)]


def rate(k, n):
    return round(k / n, 4) if n else None


def fmt(k, n):
    """Display a proportion; empty cells are 'n/a (n=0)'."""
    return f"{k}/{n} = {k / n:.3f}" if n else "n/a (n=0)"


def fmt_ci(ci):
    return f"[{ci[0]:+.3f}, {ci[1]:+.3f}]" if ci else "n/a"


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p for discordant counts b, c."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2**n
    return round(min(1.0, 2 * tail), 4)


def boot(keys, stat, B=B_RESAMPLES, seed=SEED):
    """Cluster bootstrap over episode keys; ``stat(sample_keys)`` -> float or None."""
    rng = random.Random(seed)
    vals = []
    for _ in range(B):
        s = [keys[rng.randrange(len(keys))] for _ in keys]
        v = stat(s)
        if v is not None:
            vals.append(v)
    if not vals:
        return None
    vals.sort()  # same percentile rule as KV2's cluster_boot
    return [round(vals[int(0.025 * len(vals))], 4), round(vals[int(0.975 * len(vals)) - 1], 4)]


def pooled_rate_ci(groups):
    """groups: episode -> list of 0/1. Cluster-bootstrap CI of the pooled rate."""
    keys = [k for k, v in groups.items() if v]
    if not keys:
        return None

    def stat(s):
        n = sum(len(groups[k]) for k in s)
        return sum(sum(groups[k]) for k in s) / n if n else None

    return boot(keys, stat)


# -- categories -------------------------------------------------------------------------


def category(c, full):
    if c["canon"] == full["canon"]:
        return "match"
    if c["parse_error"]:
        return "parse_error"
    if c["no_call"]:
        return "no_call"
    if c["inadmissible"]:
        return "inadmissible_name"
    if c["names"] == full["names"]:
        return "same_name_diff_args"
    return "diff_admissible_name"


def valid_full(f):
    return not (f["parse_error"] or f["no_call"] or f["inadmissible"])


def tool_names(d):
    return [t["name"] if isinstance(t, dict) else t for t in d["tools"]]


def own_valid(d):
    return bool(d["calls"]) and not d["parse_error"] and all(c["name"] in tool_names(d) for c in d["calls"])


def jl(p):
    return [json.loads(l) for l in open(p)] if p.exists() else None


# -- per-decision (TF) cells ------------------------------------------------------------


def bin_of(v, bins):
    top = bins[-1]
    lim = int(top[2:])
    return top if v >= lim else str(v)


def tf_cell(rows):
    """rows: list of (ep_key, cat, clean, extra) for one method and cell."""
    out = {}
    for name, sub in (("all", rows), ("clean", [r for r in rows if r[2]])):
        n = len(sub)
        cats = Counter(r[1] for r in sub)
        k = cats["match"]
        deg = sum(cats[c] for c in DEGEN)
        groups = defaultdict(list)
        for r in sub:
            groups[r[0]].append(int(r[1] == "match"))
        out[name] = {
            "n": n, "match": k, "rate": rate(k, n), "wilson": wilson(k, n),
            "cluster_boot": pooled_rate_ci(groups),
            "degenerate": deg, "degenerate_share": rate(deg, n),
            "mismatch": n - k, "degenerate_of_mismatch": rate(deg, n - k),
            "categories": dict(cats),
        }
    return out


def binned(rows, key, bins):
    """Clean-subset match rate by bin of extra[key]."""
    out = {}
    for b in bins:
        sub = [r for r in rows if r[2] and bin_of(r[3][key], bins) == b]
        k = sum(r[1] == "match" for r in sub)
        groups = defaultdict(list)
        for r in sub:
            groups[r[0]].append(int(r[1] == "match"))
        out[b] = {"n": len(sub), "match": k, "rate": rate(k, len(sub)), "wilson": wilson(k, len(sub)),
                  "cluster_boot": pooled_rate_ci(groups)}
    return out


def depth_contrast(rows):
    """rate(depth>=2) - rate(depth<=1), clean subset, cluster bootstrap over episodes."""
    g = defaultdict(lambda: ([], []))
    for r in rows:
        if r[2]:
            g[r[0]][0 if r[3]["depth"] <= 1 else 1].append(int(r[1] == "match"))
    keys = list(g)

    def stat(s):
        lo = [x for k in s for x in g[k][0]]
        hi = [x for k in s for x in g[k][1]]
        return (sum(hi) / len(hi) - sum(lo) / len(lo)) if lo and hi else None

    lo = [x for k in keys for x in g[k][0]]
    hi = [x for k in keys for x in g[k][1]]
    point = (sum(hi) / len(hi) - sum(lo) / len(lo)) if lo and hi else None
    return {"n_le1": len(lo), "n_ge2": len(hi), "diff": None if point is None else round(point, 4),
            "ci": boot(keys, stat) if keys else None}


# -- per-episode (OWN) cells ------------------------------------------------------------


def own_cell(eps, ref):
    n = len(eps)
    succ = sum(bool(e.get("ok")) for e in eps)
    later = [d for e in eps for d in e["decisions"][1:]]
    v = sum(own_valid(d) for d in later)
    trans = Counter()
    for e in eps:
        a = ref[(e["domain"], e["key"])]
        trans[f"{'T' if a.get('ok') else 'F'}->{'T' if e.get('ok') else 'F'}"] += 1
    is_closed = "used" in (eps[0]["decisions"][0] if eps and eps[0]["decisions"] else {})
    cost = [sum(d["cost"] for d in e["decisions"]) if is_closed else sum(d["n_prompt"] for d in e["decisions"])
            for e in eps]
    harness = [sum(d.get("harness_cost", 0) for d in e["decisions"]) for e in eps]
    return {
        "episodes": n, "errors": sum("error" in e for e in eps),
        "success": succ, "success_display": fmt(succ, n), "wilson": wilson(succ, n),
        "transitions_vs_ref": dict(trans),
        "mcnemar_p_vs_ref": mcnemar_exact(trans["T->F"], trans["F->T"]),
        "valid_after_first": v, "later_calls": len(later), "valid_rate": rate(v, len(later)),
        "own_degenerate_rate": rate(len(later) - v, len(later)),
        "blocked": sum(e.get("blocked") or 0 for e in eps),
        "model_calls": sum(len(e["decisions"]) for e in eps),
        "calls_per_episode": round(sum(len(e["decisions"]) for e in eps) / n, 2) if n else None,
        "never_submit": sum((not e.get("ok")) and not e.get("submitted") for e in eps),
        "submit_wrong": sum((not e.get("ok")) and bool(e.get("submitted")) for e in eps),
        "proc_clean": sum(bool((e.get("audit") or {}).get("proc_clean")) for e in eps),
        "cost_per_episode": round(sum(cost) / n, 1) if n else None,
        "harness_cost_per_episode": round(sum(harness) / n, 1) if n else None,
        "reuse_calls": sum(d.get("used") not in (None, "FULL") for e in eps for d in e["decisions"]),
        "fallback_full_calls": sum(d.get("used") == "FULL" and d["i"] > 0 for e in eps for d in e["decisions"]),
        "by_domain": {dm: fmt(sum(bool(e.get("ok")) for e in eps if e["domain"] == dm),
                              sum(e["domain"] == dm for e in eps))
                      for dm in sorted({e["domain"] for e in eps})},
    }


def decide(prop, comp, tf):
    if not prop or not comp:
        return "n/a"
    pos = lambda ci: ci[0] > 0  # noqa: E731
    has0 = lambda ci: ci[0] <= 0 <= ci[1]  # noqa: E731
    if pos(prop) and pos(comp):
        return "both contribute"
    if pos(prop) and has0(comp):
        return "H-prop supported"
    if pos(comp) and has0(prop) and tf and tf[1] < 0:
        return "H-comp supported"
    if has0(prop) and has0(comp):
        return "cannot separate at n=60"
    return "other: report as observed, claim neither"


# -- main -------------------------------------------------------------------------------


def main():
    A = jl(KV2_RESULTS / "phaseA_episodes.jsonl")
    B = jl(KV2_RESULTS / "phaseB_decisions.jsonl")
    T = jl(RESULTS / "tfchain.jsonl") or []
    ref = {(e["domain"], e["key"]): e for e in A}
    Bk = {(r["domain"], r["key"], r["i"]): r for r in B if r.get("aligned")}
    out = {"tf": {}, "own": {}, "attribution": {}, "notes": []}

    # TF cells
    tf_rows = {}
    for m in METHODS:
        ex, ch = [], []
        for k, r in Bk.items():
            f = r["conds"]["FULL"]
            c = r["conds"][m]
            all_h = m == "EPIC128_H" and r["h_len"] <= 128
            changed = r["tools"] != r["prev_tools"]
            ex.append(((k[0], k[1]), category(c, f), valid_full(f),
                       {"depth": 0 if all_h else int(changed), "i": k[2]}))
        for t in T:
            if t["method"] != m:
                continue
            r = Bk[(t["domain"], t["key"], t["i"])]
            f = r["conds"]["FULL"]
            ch.append(((t["domain"], t["key"]), category(t, f), valid_full(f), {"depth": t["depth"], "i": t["i"]}))
        tf_rows[m] = (ex, ch)
        cell = {"TF-EXACT": tf_cell(ex), "TF-CHAIN": tf_cell(ch)}
        cell["TF-CHAIN_complete"] = len(ch) == len(ex)
        cell["TF-CHAIN_fallbacks"] = sum(t.get("fallback", False) for t in T if t["method"] == m)
        cell["TF-CHAIN_cost_per_decision"] = (round(sum(t["cost"] for t in T if t["method"] == m) / len(ch), 1)
                                              if ch else None)
        cell["TF-EXACT_cost_per_decision"] = round(sum(r["conds"][m]["cost"] for r in Bk.values()) / len(Bk), 1)
        cell["TF-CHAIN_by_depth"] = binned(ch, "depth", DEPTH_BINS)
        cell["TF-EXACT_by_depth"] = binned(ex, "depth", DEPTH_BINS)
        cell["TF-CHAIN_by_step"] = binned(ch, "i", STEP_BINS)
        cell["TF-EXACT_by_step"] = binned(ex, "i", STEP_BINS)
        cell["TF-CHAIN_depth_contrast"] = depth_contrast(ch)
        out["tf"][m] = cell

    # paired TF-CHAIN - TF-EXACT clean-match difference, per method and pooled
    diffs = {m: defaultdict(list) for m in METHODS}
    for m in METHODS:
        ex = {(r[0], r[3]["i"]): r for r in tf_rows[m][0]}
        for r in tf_rows[m][1]:
            e = ex[(r[0], r[3]["i"])]
            if r[2]:
                diffs[m][r[0]].append(int(r[1] == "match") - int(e[1] == "match"))
    tf_keys = sorted({k for m in METHODS for k in diffs[m]})

    def tf_stat(ms):
        def stat(s):
            vals = []
            for m in ms:
                xs = [x for k in s for x in diffs[m].get(k, [])]
                if not xs:
                    return None
                vals.append(sum(xs) / len(xs))
            return sum(vals) / len(vals)
        return stat

    tf_diff = {}
    for name, ms in [*((m, [m]) for m in METHODS), ("pooled", METHODS)]:
        ok = all(diffs[m] for m in ms)
        tf_diff[name] = {"point": round(tf_stat(ms)(tf_keys), 4) if ok else None,
                         "ci": boot(tf_keys, tf_stat(ms)) if ok else None}
    out["tf_chain_minus_exact_clean"] = tf_diff

    # OWN cells
    out["own"]["reference"] = own_cell(A, ref)
    oc_src = {"PC_H": KV2_RESULTS / "phaseC_PC_H.jsonl", "CB15_H": KV2_RESULTS / "phaseC_CB15_H.jsonl",
              "EPIC128_H": RESULTS / "ownchain_EPIC128_H.jsonl"}
    own = {}
    for m in METHODS:
        oe = jl(RESULTS / f"ownexact_{m}.jsonl")
        oc = jl(oc_src[m])
        own[m] = {"OWN-EXACT": oe, "OWN-CHAIN": oc}
        out["own"][m] = {c: (own_cell(v, ref) if v else {"episodes": 0, "success_display": "n/a (n=0)"})
                         for c, v in own[m].items()}

    # attribution: paired bootstrap over episodes
    succ = {"ref": {k: int(bool(e.get("ok"))) for k, e in ref.items()}}
    for m in METHODS:
        for c, v in own[m].items():
            succ[(m, c)] = {(e["domain"], e["key"]): int(bool(e.get("ok"))) for e in (v or [])}
    ready = [m for m in METHODS if len(succ[(m, "OWN-EXACT")]) == 60 and len(succ[(m, "OWN-CHAIN")]) == 60]
    keys = sorted(ref)

    def dstat(ms, which):
        def stat(s):
            vals = []
            for m in ms:
                oe, oc = succ[(m, "OWN-EXACT")], succ[(m, "OWN-CHAIN")]
                if which == "prop":
                    vals.append(sum(succ["ref"][k] - oe[k] for k in s) / len(s))
                else:
                    vals.append(sum(oe[k] - oc[k] for k in s) / len(s))
            return sum(vals) / len(vals)
        return stat

    for name, ms in [*((m, [m]) for m in METHODS), ("pooled", METHODS)]:
        if not all(m in ready for m in ms):
            out["attribution"][name] = {"status": "n/a (cells incomplete)"}
            continue
        prop = {"point": round(dstat(ms, "prop")(keys), 4), "ci": boot(keys, dstat(ms, "prop"))}
        comp = {"point": round(dstat(ms, "comp")(keys), 4), "ci": boot(keys, dstat(ms, "comp"))}
        out["attribution"][name] = {"delta_prop": prop, "delta_comp": comp,
                                    "tf_chain_minus_exact_clean": tf_diff[name],
                                    "decision": decide(prop["ci"], comp["ci"], tf_diff[name]["ci"])}

    json.dump(out, open(RESULTS / "summary.json", "w"), indent=2, default=str)
    write_tables(out)
    print(open(RESULTS / "tables.md").read())


def write_tables(out):
    L = []
    r = out["own"]["reference"]
    L.append(f"Reference (Phase A, FULL): success {r['success_display']}, Wilson {r['wilson']}, "
             f"own degenerate {r['own_degenerate_rate']}, cost/episode {r['cost_per_episode']}\n")
    L.append("### 2×2 per method\n")
    L.append("| Method | Cell | Task success [Wilson] | McNemar p vs ref (T→F / F→T) | Clean call match [cluster CI] "
             "| Degenerate: of all decisions; of mismatches · clean: of mismatches | Own degenerate rate after 1st call "
             "| Cost (per decision or per episode) |")
    L.append("|---|---|---|---|---|---|---|---|")
    for m in METHODS:
        t = out["tf"][m]
        for c in ("TF-EXACT", "TF-CHAIN"):
            a, cl = t[c]["all"], t[c]["clean"]
            ds = "n/a (n=0)" if not a["n"] else (f"{fmt(a['degenerate'], a['n'])}; {fmt(a['degenerate'], a['mismatch'])}"
                                                 f" · clean {fmt(cl['degenerate'], cl['mismatch'])}")
            cost = t[c + "_cost_per_decision"]
            L.append(f"| {m} | {c} | — (replay) | — | {fmt(cl['match'], cl['n'])} {cl['cluster_boot'] or ''} | "
                     f"{ds} | — | {'n/a (n=0)' if cost is None else f'{cost} / decision'} |")
        for c in ("OWN-EXACT", "OWN-CHAIN"):
            o = out["own"][m][c]
            if not o.get("episodes"):
                L.append(f"| {m} | {c} | n/a (n=0) | | | | | |")
                continue
            tr = o["transitions_vs_ref"]
            extra = f" (+{o['harness_cost_per_episode']} harness)" if o.get("harness_cost_per_episode") else ""
            L.append(f"| {m} | {c} | {o['success_display']} {o['wilson']} | {o['mcnemar_p_vs_ref']} "
                     f"({tr.get('T->F', 0)} / {tr.get('F->T', 0)}) | — | — | {o['own_degenerate_rate']} | "
                     f"{o['cost_per_episode']} / episode{extra} |")
    L.append("\n### Attribution (success-rate differences, paired bootstrap over 60 episodes)\n")
    L.append("| Method | Δ_prop = ref − OWN-EXACT | Δ_comp = OWN-EXACT − OWN-CHAIN | TF-CHAIN − TF-EXACT (clean match) | Decision |")
    L.append("|---|---|---|---|---|")
    for name, a in out["attribution"].items():
        if "decision" not in a:
            L.append(f"| {name} | {a['status']} | | | |")
            continue
        p, c, t = a["delta_prop"], a["delta_comp"], a["tf_chain_minus_exact_clean"]
        L.append(f"| {name} | {p['point']:+.3f} {fmt_ci(p['ci'])} | {c['point']:+.3f} {fmt_ci(c['ci'])} | "
                 f"{'n/a' if t['point'] is None else format(t['point'], '+.3f')} {fmt_ci(t['ci'])} | {a['decision']} |")
    L.append("\n### TF-CHAIN clean match by staleness depth (TF-EXACT in parentheses)\n")
    L.append("| Method | " + " | ".join(f"depth {b}" for b in DEPTH_BINS) + " | depth≥2 − depth≤1 [CI] |")
    L.append("|---|" + "---|" * (len(DEPTH_BINS) + 1))
    for m in METHODS:
        t = out["tf"][m]
        cells = []
        for b in DEPTH_BINS:
            c, e = t["TF-CHAIN_by_depth"][b], t["TF-EXACT_by_depth"][b]
            cells.append(f"{fmt(c['match'], c['n'])} ({fmt(e['match'], e['n'])})")
        dc = t["TF-CHAIN_depth_contrast"]
        cells.append("n/a" if dc["diff"] is None else f"{dc['diff']:+.3f} {fmt_ci(dc['ci'])}")
        L.append(f"| {m} | " + " | ".join(cells) + " |")
    L.append("\n### TF-CHAIN clean match by step index (TF-EXACT in parentheses)\n")
    L.append("| Method | " + " | ".join(f"i={b}" for b in STEP_BINS) + " |")
    L.append("|---|" + "---|" * len(STEP_BINS))
    for m in METHODS:
        t = out["tf"][m]
        L.append(f"| {m} | " + " | ".join(
            f"{fmt(t['TF-CHAIN_by_step'][b]['match'], t['TF-CHAIN_by_step'][b]['n'])} "
            f"({fmt(t['TF-EXACT_by_step'][b]['match'], t['TF-EXACT_by_step'][b]['n'])})" for b in STEP_BINS) + " |")
    L.append("\n### OWN cells: failure detail\n")
    L.append("| Method | Cell | never submit | submit wrong | blocked | calls/episode | proc_clean | fallbacks | by domain |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    rr = out["own"]["reference"]
    L.append(f"| — | reference | {rr['never_submit']} | {rr['submit_wrong']} | {rr['blocked']} | "
             f"{rr['calls_per_episode']} | {rr['proc_clean']} | — | {rr['by_domain']} |")
    for m in METHODS:
        for c in ("OWN-EXACT", "OWN-CHAIN"):
            o = out["own"][m][c]
            if o.get("episodes"):
                L.append(f"| {m} | {c} | {o['never_submit']} | {o['submit_wrong']} | {o['blocked']} | "
                         f"{o['calls_per_episode']} | {o['proc_clean']} | {o['fallback_full_calls']} | {o['by_domain']} |")
    open(RESULTS / "tables.md", "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
