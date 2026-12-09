"""POST-HOC checks, written after seeing results/summary.json (not pre-registered).

    python scripts/posthoc.py   -> results/posthoc.json, results/posthoc.md

P1  TF-CHAIN - TF-EXACT paired on the *same* decisions, split by chain depth. The
    pre-registered depth contrast compares different decisions, and depth >= 2 only
    occurs at i >= 2, so it is confounded with decision difficulty.
P2  The same paired difference on all decisions and on the non-clean ones (FULL made no
    valid call, mostly final-answer turns), which the clean subset leaves out.
P3  Delta_prop and Delta_comp by domain, and pooled without aircraft_inspection.
P4  Trajectory identity: how many OWN-EXACT episodes reproduce the reference token for
    token, and how many OWN-CHAIN episodes reproduce OWN-EXACT.
P5  Failure modes pooled over the 3 methods (never submit vs submit wrong).
"""

from __future__ import annotations

import json
from collections import defaultdict

from analysis import METHODS, boot, category, fmt, fmt_ci, jl, valid_full
from common import KV2_RESULTS, RESULTS


def paired(diffs, ms, keys):
    """Mean over methods of the per-method pooled mean difference; cluster bootstrap."""
    def stat(s):
        vals = []
        for m in ms:
            xs = [x for k in s for x in diffs[m].get(k, [])]
            if not xs:
                return None
            vals.append(sum(xs) / len(xs))
        return sum(vals) / len(vals)

    n = {m: sum(len(v) for v in diffs[m].values()) for m in ms}
    if not all(n.values()):
        return {"n": n, "point": None, "ci": None}
    return {"n": n, "point": round(stat(keys), 4), "ci": boot(keys, stat)}


def main():
    A = jl(KV2_RESULTS / "phaseA_episodes.jsonl")
    Bk = {(r["domain"], r["key"], r["i"]): r for r in jl(KV2_RESULTS / "phaseB_decisions.jsonl") if r.get("aligned")}
    T = jl(RESULTS / "tfchain.jsonl")
    ref = {(e["domain"], e["key"]): e for e in A}
    keys = sorted(ref)
    out = {"label": "POST-HOC (not pre-registered)"}

    # P1, P2
    subsets = {"clean_depth_le1": lambda t, f: valid_full(f) and t["depth"] <= 1,
               "clean_depth_ge2": lambda t, f: valid_full(f) and t["depth"] >= 2,
               "all": lambda t, f: True,
               "nonclean": lambda t, f: not valid_full(f)}
    p1 = {}
    for name, keep in subsets.items():
        diffs = {m: defaultdict(list) for m in METHODS}
        for t in T:
            r = Bk[(t["domain"], t["key"], t["i"])]
            f = r["conds"]["FULL"]
            if keep(t, f):
                ch = int(category(t, f) == "match")
                ex = int(category(r["conds"][t["method"]], f) == "match")
                diffs[t["method"]][(t["domain"], t["key"])].append(ch - ex)
        p1[name] = {m: paired(diffs, [m], keys) for m in METHODS}
        p1[name]["pooled"] = paired(diffs, METHODS, keys)
    out["P1_P2_tfchain_minus_tfexact"] = p1

    # P3, P4, P5
    succ = {"ref": {k: int(bool(e.get("ok"))) for k, e in ref.items()}}
    eps = {}
    oc_src = {"PC_H": KV2_RESULTS / "phaseC_PC_H.jsonl", "CB15_H": KV2_RESULTS / "phaseC_CB15_H.jsonl",
              "EPIC128_H": RESULTS / "ownchain_EPIC128_H.jsonl"}
    for m in METHODS:
        eps[(m, "OE")] = {(e["domain"], e["key"]): e for e in jl(RESULTS / f"ownexact_{m}.jsonl")}
        eps[(m, "OC")] = {(e["domain"], e["key"]): e for e in jl(oc_src[m])}
        for c in ("OE", "OC"):
            succ[(m, c)] = {k: int(bool(e.get("ok"))) for k, e in eps[(m, c)].items()}

    domains = sorted({k[0] for k in keys})
    p3 = {}
    for dm in domains:
        dk = [k for k in keys if k[0] == dm]
        p3[dm] = {"ref": sum(succ["ref"][k] for k in dk), "n": len(dk)}
        for m in METHODS:
            p3[dm][m] = {"OWN-EXACT": sum(succ[(m, "OE")][k] for k in dk),
                         "OWN-CHAIN": sum(succ[(m, "OC")][k] for k in dk)}
    nk = [k for k in keys if k[0] != "aircraft_inspection"]

    def dstat(which):
        def stat(s):
            v = []
            for m in METHODS:
                a, b = (succ["ref"], succ[(m, "OE")]) if which == "prop" else (succ[(m, "OE")], succ[(m, "OC")])
                v.append(sum(a[k] - b[k] for k in s) / len(s))
            return sum(v) / len(v)
        return stat

    p3["pooled_without_aircraft"] = {w: {"point": round(dstat(w)(nk), 4), "ci": boot(nk, dstat(w)), "n": len(nk)}
                                     for w in ("prop", "comp")}
    out["P3_by_domain"] = p3

    def same_traj(a, b):
        return len(a["decisions"]) == len(b["decisions"]) and all(
            x["text"] == y["text"] for x, y in zip(a["decisions"], b["decisions"]))

    def first_div(a, b):
        return next((i for i, (x, y) in enumerate(zip(a["decisions"], b["decisions"])) if x["text"] != y["text"]),
                    min(len(a["decisions"]), len(b["decisions"])))

    p4, p5 = {}, {"OWN-EXACT": {"never_submit": 0, "submit_wrong": 0},
                  "OWN-CHAIN": {"never_submit": 0, "submit_wrong": 0}, "episodes_per_cell": 180}
    for m in METHODS:
        oe, oc = eps[(m, "OE")], eps[(m, "OC")]
        p4[m] = {
            "OWN-EXACT_identical_to_ref": sum(same_traj(oe[k], ref[k]) for k in keys),
            "OWN-CHAIN_identical_to_OWN-EXACT": sum(same_traj(oc[k], oe[k]) for k in keys),
            "OWN-EXACT_first_div_vs_ref": sorted(first_div(oe[k], ref[k]) for k in keys if not same_traj(oe[k], ref[k])),
            "OWN-CHAIN_first_div_vs_OWN-EXACT": sorted(first_div(oc[k], oe[k]) for k in keys
                                                       if not same_traj(oc[k], oe[k])),
        }
        for c, d in (("OWN-EXACT", oe), ("OWN-CHAIN", oc)):
            p5[c]["never_submit"] += sum((not e.get("ok")) and not e.get("submitted") for e in d.values())
            p5[c]["submit_wrong"] += sum((not e.get("ok")) and bool(e.get("submitted")) for e in d.values())
    out["P4_trajectory_identity"] = p4
    out["P5_failure_modes_pooled"] = p5

    json.dump(out, open(RESULTS / "posthoc.json", "w"), indent=2)
    write_md(out)
    print(open(RESULTS / "posthoc.md").read())


def write_md(out):
    L = ["# KV3 post-hoc checks (NOT pre-registered; written after seeing summary.json)", "",
         "## P1/P2: TF-CHAIN − TF-EXACT call match, paired on the same decisions", "",
         "| Subset | PC_H | CB15_H | EPIC128_H | pooled |", "|---|---|---|---|---|"]
    for name, row in out["P1_P2_tfchain_minus_tfexact"].items():
        cells = []
        for m in [*METHODS, "pooled"]:
            r = row[m]
            n = sum(r["n"].values()) if m == "pooled" else r["n"][m]
            cells.append(f"{r['point']:+.3f} {fmt_ci(r['ci'])} (n={n})" if r["point"] is not None else "n/a (n=0)")
        L.append(f"| {name} | " + " | ".join(cells) + " |")
    L += ["", "## P3: success by domain (reference / OWN-EXACT / OWN-CHAIN)", "",
          "| Domain | ref | PC_H OE / OC | CB15_H OE / OC | EPIC128_H OE / OC |", "|---|---|---|---|---|"]
    for dm, r in out["P3_by_domain"].items():
        if dm == "pooled_without_aircraft":
            continue
        L.append(f"| {dm} | {fmt(r['ref'], r['n'])} | " + " | ".join(
            f"{r[m]['OWN-EXACT']} / {r[m]['OWN-CHAIN']}" for m in METHODS) + " |")
    pw = out["P3_by_domain"]["pooled_without_aircraft"]
    L += ["", f"Pooled over methods, without aircraft_inspection (n={pw['prop']['n']} episodes): "
          f"Δ_prop {pw['prop']['point']:+.3f} {fmt_ci(pw['prop']['ci'])}, "
          f"Δ_comp {pw['comp']['point']:+.3f} {fmt_ci(pw['comp']['ci'])}", "",
          "## P4: trajectory identity (of 60 episodes)", "",
          "| Method | OWN-EXACT ≡ ref | OWN-CHAIN ≡ OWN-EXACT | first divergence step (OE vs ref) | (OC vs OE) |",
          "|---|---|---|---|---|"]
    for m, r in out["P4_trajectory_identity"].items():
        L.append(f"| {m} | {r['OWN-EXACT_identical_to_ref']} | {r['OWN-CHAIN_identical_to_OWN-EXACT']} | "
                 f"{r['OWN-EXACT_first_div_vs_ref']} | {r['OWN-CHAIN_first_div_vs_OWN-EXACT']} |")
    p5 = out["P5_failure_modes_pooled"]
    L += ["", "## P5: failures pooled over 3 methods (180 episodes per cell)", "",
          f"OWN-EXACT: never submit {p5['OWN-EXACT']['never_submit']}, submit wrong {p5['OWN-EXACT']['submit_wrong']}. "
          f"OWN-CHAIN: never submit {p5['OWN-CHAIN']['never_submit']}, submit wrong {p5['OWN-CHAIN']['submit_wrong']}.", ""]
    open(RESULTS / "posthoc.md", "w").write("\n".join(L))


if __name__ == "__main__":
    main()
