"""Aggregate Phase A/B records into results/summary.json and print tables.

    python scripts/analysis.py
"""

from __future__ import annotations

import json
import math
import random
from collections import Counter, defaultdict

from common import RESULTS, SEED, load_tokenizer
from compose import layout

ORDER = ["STABLE", "SHUF", "PC_H", "EPIC16_H", "EPIC128_H", "CB15_H", "PC_TH", "EPIC16_TH", "CB15_TH"]
COST_ORDER = ["FULL", "PREFIX", "STABLE", "PC_H", "EPIC16_H", "EPIC128_H", "CB15_H", "PC_TH", "EPIC16_TH", "CB15_TH"]


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(c - h, 4), round(c + h, 4)]


def cluster_boot(groups: dict, B=5000, seed=SEED):
    """groups: episode -> list of 0/1. Percentile CI of the pooled rate."""
    keys = list(groups)
    if not keys:
        return [None, None]
    rng = random.Random(seed)
    vals = []
    for _ in range(B):
        k = n = 0
        for _ in keys:
            g = groups[keys[rng.randrange(len(keys))]]
            k += sum(g)
            n += len(g)
        vals.append(k / n if n else 0)
    vals.sort()
    return [round(vals[int(0.025 * B)], 4), round(vals[int(0.975 * B) - 1], 4)]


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


def main():
    A = [json.loads(l) for l in open(RESULTS / "phaseA_episodes.jsonl")]
    B = [json.loads(l) for l in open(RESULTS / "phaseB_decisions.jsonl")]
    out = {"phaseA": {}, "phaseB": {}, "cost": {}, "by_domain": {}}

    # Phase A
    dom = defaultdict(list)
    for e in A:
        dom[e["domain"]].append(e)
    out["phaseA"] = {
        d: {
            "episodes": len(es),
            "task_success": sum(bool(e.get("ok")) for e in es),
            "errors": sum("error" in e for e in es),
            "model_calls": sum(len(e["decisions"]) for e in es),
            "proc_clean": sum(bool((e.get("audit") or {}).get("proc_clean")) for e in es),
            "list_changes": sum(
                [t["name"] for t in e["decisions"][i]["tools"]] != [t["name"] for t in e["decisions"][i - 1]["tools"]]
                for e in es for i in range(1, len(e["decisions"]))
            ),
            "mean_admissible": round(
                sum(len(x["tools"]) for e in es for x in e["decisions"]) / max(1, sum(len(e["decisions"]) for e in es)), 2
            ),
        }
        for d, es in dom.items()
    }

    # Phase B fidelity
    aligned = [r for r in B if r.get("aligned")]
    out["phaseB"]["decisions"] = len(B)
    out["phaseB"]["aligned"] = len(aligned)
    out["phaseB"]["align_errors"] = Counter(r.get("align_error") for r in B if not r.get("aligned"))
    out["phaseB"]["full_equal_phaseA"] = sum(r["full_equal_phaseA"] for r in B)
    out["phaseB"]["list_changed"] = sum(r["tools"] != r["prev_tools"] for r in aligned)
    fid = {}
    for c in ORDER:
        rows = [r for r in aligned if c in r["conds"]]
        n = len(rows)
        cats = Counter(category(r["conds"][c], r["conds"]["FULL"]) for r in rows)
        k = cats["match"]
        groups = defaultdict(list)
        for r in rows:
            groups[(r["domain"], r["key"])].append(int(category(r["conds"][c], r["conds"]["FULL"]) == "match"))
        changed = [r for r in rows if r["tools"] != r["prev_tools"]]
        kc = sum(category(r["conds"][c], r["conds"]["FULL"]) == "match" for r in changed)
        kls = sorted(r["conds"][c]["kl_first"] for r in rows)
        fid[c] = {
            "n": n,
            "call_match": k,
            "rate": round(k / n, 4) if n else None,
            "wilson": wilson(k, n),
            "cluster_boot": cluster_boot(groups),
            "text_equal": sum(r["conds"][c]["text_equal"] for r in rows),
            "top1_equal": sum(r["conds"][c]["top1_equal"] for r in rows),
            "kl_first_median": kls[n // 2] if n else None,
            "categories": dict(cats),
            "changed_list_n": len(changed),
            "changed_list_rate": round(kc / len(changed), 4) if changed else None,
        }
    out["phaseB"]["fidelity"] = fid

    # Post-hoc (not pre-registered): FULL itself often writes no call or an inadmissible
    # one, so also report (a) each condition's own valid-call rate and (b) call match on
    # the decisions where FULL made a valid admissible call, split by list change.
    def valid(c):
        return not (c["parse_error"] or c["no_call"] or c["inadmissible"])

    clean = [r for r in aligned if valid(r["conds"]["FULL"])]
    post = {"full_valid_n": len(clean)}
    for c in ["FULL", *ORDER]:
        rows = [r for r in aligned if c in r["conds"]]
        cr = [r for r in clean if c in r["conds"]]
        v = sum(valid(r["conds"][c]) for r in rows)
        m = [category(r["conds"][c], r["conds"]["FULL"]) == "match" for r in cr]
        ch = [x for x, r in zip(m, cr) if r["tools"] != r["prev_tools"]]
        same = [x for x, r in zip(m, cr) if r["tools"] == r["prev_tools"]]
        groups = defaultdict(list)
        for x, r in zip(m, cr):
            groups[(r["domain"], r["key"])].append(int(x))
        post[c] = {
            "valid_rate": round(v / len(rows), 4), "valid_wilson": wilson(v, len(rows)),
            "clean_n": len(cr), "clean_match": sum(m), "clean_rate": round(sum(m) / len(cr), 4),
            "clean_wilson": wilson(sum(m), len(cr)), "clean_cluster_boot": cluster_boot(groups),
            "clean_changed": [sum(ch), len(ch)], "clean_same_list": [sum(same), len(same)],
            "clean_categories": dict(Counter(category(r["conds"][c], r["conds"]["FULL"]) for r in cr)),
        }
    out["phaseB"]["posthoc"] = post

    # per domain match rates
    for d in dom:
        rows = [r for r in aligned if r["domain"] == d]
        out["by_domain"][d] = {
            "n": len(rows),
            **{
                c: round(
                    sum(category(r["conds"][c], r["conds"]["FULL"]) == "match" for r in rows if c in r["conds"])
                    / max(1, sum(c in r["conds"] for r in rows)),
                    3,
                )
                for c in ORDER
            },
        }

    # cost per decision (aligned decisions with every condition present)
    full_rows = [r for r in aligned if all(c in r["conds"] for c in COST_ORDER)]
    per = {}
    for c in COST_ORDER:
        vals = [r["conds"][c]["cost"] for r in full_rows]
        per[c] = round(sum(vals) / len(vals), 1) if vals else None
    out["cost"]["per_decision_mean_tokeq"] = per
    out["cost"]["n"] = len(full_rows)
    out["cost"]["segments_mean"] = {
        k: round(sum(r[k] for r in aligned) / len(aligned), 1) for k in ("n_prompt", "t_len", "h_len", "d_len")
    } if aligned else {}
    s_lens = [r["n_prompt"] - r["t_len"] - r["h_len"] - r["d_len"] for r in aligned]
    out["cost"]["segments_mean"]["s_len"] = round(sum(s_lens) / len(s_lens), 1) if s_lens else None

    # episode totals including the first call (needs the first prompts' lengths)
    tok = load_tokenizer()
    by_ep = defaultdict(list)
    for r in B:
        by_ep[(r["domain"], r["key"])].append(r)
    tot = defaultdict(float)
    n_ep = 0
    for e in A:
        rs = by_ep.get((e["domain"], e["key"]))
        ds = e["decisions"]
        if not rs or len(rs) != len(ds) - 1 or not all(r.get("aligned") and all(c in r["conds"] for c in COST_ORDER) for r in rs):
            continue
        n_ep += 1
        n0 = ds[0]["n_prompt"]
        n0_stable = layout(tok, ds[0]["system"], ds[0]["messages"], ds[0]["all_tools"]).n
        for c in COST_ORDER:
            first = n0_stable if c == "STABLE" else n0
            tot[c] += first + sum(r["conds"][c]["cost"] for r in rs)
    out["cost"]["episode_total_mean_tokeq"] = {c: round(tot[c] / n_ep, 1) for c in COST_ORDER} if n_ep else {}
    out["cost"]["episodes_counted"] = n_ep
    out["cost"]["module_token_layers_onetime"] = max((r.get("module_token_layers_cum", 0) for r in B), default=0)

    # Phase C (exploratory): closed loop, cache chained across calls
    refA = {(e["domain"], e["key"]): e for e in A}
    out["phaseC"] = {}
    for mode in ["STABLE", "PC_H", "EPIC16_H", "CB15_H"]:
        p = RESULTS / f"phaseC_{mode}.jsonl"
        if not p.exists():
            continue
        C = [json.loads(l) for l in open(p)]
        same_traj = div_at = 0
        ok_pairs = Counter()
        for e in C:
            a = refA[(e["domain"], e["key"])]
            ok_pairs[(bool(a.get("ok")), bool(e.get("ok")))] += 1
            ca = [d["canon"] for d in a["decisions"]]
            cc = [d["canon"] for d in e["decisions"]]
            if ca == cc:
                same_traj += 1
            else:
                div_at += next((i for i, (x, y) in enumerate(zip(ca, cc)) if x != y), min(len(ca), len(cc)))
        ds = [d for e in C for d in e["decisions"]]
        succ = sum(bool(e.get("ok")) for e in C)
        out["phaseC"][mode] = {
            "episodes": len(C),
            "errors": sum("error" in e for e in C),
            "task_success": succ,
            "task_success_wilson": wilson(succ, len(C)),
            "phaseA_success_same_rows": sum(bool(refA[(e["domain"], e["key"])].get("ok")) for e in C),
            "success_pairs_A_C": {f"{k[0]}->{k[1]}": v for k, v in ok_pairs.items()},
            "by_domain": {d: sum(bool(e.get("ok")) for e in C if e["domain"] == d) for d in dom},
            "same_trajectory_as_A": same_traj,
            "mean_first_divergence": round(div_at / max(1, len(C) - same_traj), 2),
            "model_calls": len(ds),
            "reused_calls": sum(d["used"] == mode for d in ds),
            "fallback_full_calls": sum(d["used"] == "FULL" and d["i"] > 0 for d in ds),
            "valid_call_rate": round(sum(bool(d["calls"]) and not d["parse_error"]
                                         and all(c["name"] in d["tools"] for c in d["calls"]) for d in ds) / max(1, len(ds)), 4),
            "episode_cost_mean_tokeq": round(sum(d["cost"] for d in ds) / max(1, len(C)), 1),
            "blocked": sum(e.get("blocked") or 0 for e in C),
        }

    json.dump(out, open(RESULTS / "summary.json", "w"), indent=2, default=str)

    print("Phase A:", json.dumps(out["phaseA"], indent=1))
    print(f"\nPhase B: {len(B)} decisions, {len(aligned)} aligned, FULL==PhaseA {out['phaseB']['full_equal_phaseA']}")
    print(f"{'cond':10s} {'n':>4s} {'match':>6s} {'rate':>6s} {'wilson':>16s} {'cluster':>16s} {'chg_rate':>8s} cats")
    for c, v in fid.items():
        print(f"{c:10s} {v['n']:4d} {v['call_match']:6d} {v['rate'] if v['rate'] is not None else '-':>6} "
              f"{str(v['wilson']):>16s} {str(v['cluster_boot']):>16s} {str(v['changed_list_rate']):>8s} {v['categories']}")
    print(f"\npost-hoc: FULL valid on {len(clean)} decisions")
    for c, v in post.items():
        if c != "full_valid_n":
            print(f"{c:10s} valid {v['valid_rate']:.3f}  clean {v['clean_match']}/{v['clean_n']}={v['clean_rate']:.3f} "
                  f"{v['clean_cluster_boot']} changed {v['clean_changed']} same {v['clean_same_list']}")
    print("\ncost per decision:", per)
    print("episode totals:", out["cost"]["episode_total_mean_tokeq"], "episodes", n_ep)
    print("segments:", out["cost"]["segments_mean"])
    print("by domain:", json.dumps(out["by_domain"], indent=1))
    for mode, v in out["phaseC"].items():
        print(f"\nPhase C {mode}:", json.dumps(v))


if __name__ == "__main__":
    main()
