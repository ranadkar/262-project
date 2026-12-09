"""RV3 frozen analysis (REQUEST §5). Reads results/raw/*.jsonl + .meta.json (smoke cells excluded),
writes results/analysis/summary.json, results/tables.md and one CSV per table in results/analysis/csv/.

    python scripts/analysis.py [results_dir]

Unit of the contrasts is the episode (domain, key). Per episode, a metric is first computed per
cell (mean over the episode's decisions in the stated subset), then averaged over the repetitions
of that cell; the contrast is the mean over episodes of the paired difference, with a 95%
percentile bootstrap interval over episodes (10,000 resamples, seed 20261208). Claimed = the
interval excludes 0.
"""

from __future__ import annotations

import csv
import json
import math
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gates  # noqa: E402

B, SEED = 10_000, 20261208

# metric names looked up in /metrics diffs (first present wins); report says which were used
METRICS = {
    "prefix_queries": ["vllm:prefix_cache_queries_total", "vllm:gpu_prefix_cache_queries_total", "prefix_cache_queries"],
    "prefix_hits": ["vllm:prefix_cache_hits_total", "vllm:gpu_prefix_cache_hits_total", "prefix_cache_hits"],
    "ttft_sum": ["vllm:time_to_first_token_seconds_sum"],
    "ttft_count": ["vllm:time_to_first_token_seconds_count"],
    "prefill_sum": ["vllm:request_prefill_time_seconds_sum"],
    "decode_sum": ["vllm:request_decode_time_seconds_sum"],
    "queue_sum": ["vllm:request_queue_time_seconds_sum"],
    "e2e_sum": ["vllm:e2e_request_latency_seconds_sum"],
    "preemptions": ["vllm:num_preemptions_total"],
    "prompt_tokens": ["vllm:prompt_tokens_total"],
    "generation_tokens": ["vllm:generation_tokens_total"],
}


def pct(xs, q):
    xs = sorted(xs)
    if len(xs) == 1:
        return xs[0]
    k = (len(xs) - 1) * q / 100
    f = math.floor(k)
    c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)


def _block(rows):
    if not rows:
        return {"n": 0}
    tt = [r["ttft_s"] for r in rows]
    to = [r["total_s"] for r in rows]
    cached = [r.get("cached_tokens") for r in rows]
    share = (sum(cached) / sum(r["prompt_tokens"] for r in rows)) if all(c is not None for c in cached) else None
    return {"n": len(rows), "ttft_med": statistics.median(tt), "ttft_p95": pct(tt, 95), "ttft_mean": statistics.fmean(tt),
            "total_med": statistics.median(to), "total_p95": pct(to, 95), "total_mean": statistics.fmean(to),
            "cached_share": share, "prompt_mean": statistics.fmean(r["prompt_tokens"] for r in rows),
            "out_mean": statistics.fmean(r["completion_tokens"] for r in rows)}


def summarize(rows):
    eps = defaultdict(float)
    for r in rows:
        eps[(r.get("cell"), r["domain"], r["key"])] += r["total_s"]  # per repetition (A1 fix)
    return {"all": _block(rows), "first": _block([r for r in rows if r["i"] == 0]),
            "later": _block([r for r in rows if r["i"] > 0]),
            "episodes": len(eps), "episode_total_mean": statistics.fmean(eps.values()),
            "episode_total_med": statistics.median(eps.values())}


def _per_episode(rows, metric):
    by = defaultdict(list)
    for r in rows:
        by[(r["domain"], r["key"])].append(r)
    out = {}
    for k, rs in by.items():
        if metric == "ttft_later":
            xs = [r["ttft_s"] for r in rs if r["i"] > 0]
        elif metric == "ttft_first":
            xs = [r["ttft_s"] for r in rs if r["i"] == 0]
        elif metric == "ttft_mean":
            xs = [r["ttft_s"] for r in rs]
        elif metric == "total_mean":
            xs = [r["total_s"] for r in rs]
        elif metric == "episode_total":
            out[k] = sum(r["total_s"] for r in rs)
            continue
        else:
            raise ValueError(metric)
        if xs:
            out[k] = statistics.fmean(xs)
    return out


def episode_metric(reps, metric):
    """Mean over repetitions of the per-episode metric (episodes present in every repetition)."""
    maps = [_per_episode(rows, metric) for rows in reps]
    keys = set.intersection(*(set(m) for m in maps))
    return {k: statistics.fmean(m[k] for m in maps) for k in keys}


def contrast(a: dict, b: dict) -> dict:
    keys = sorted(set(a) & set(b), key=str)
    d = [a[k] - b[k] for k in keys]
    rng = random.Random(SEED)
    n = len(d)
    boots = sorted(statistics.fmean(d[rng.randrange(n)] for _ in range(n)) for _ in range(B))
    lo, hi = boots[int(0.025 * B)], boots[int(0.975 * B) - 1]
    mean = statistics.fmean(d)
    base = statistics.fmean(b[k] for k in keys)
    return {"n": n, "mean": mean, "lo": lo, "hi": hi, "claimed": lo > 0 or hi < 0,
            "mean_a": statistics.fmean(a[k] for k in keys), "mean_b": base, "rel": mean / base if base else None}


def load(results_dir: Path):
    cells = {}
    for meta_p in sorted((results_dir / "raw").glob("*.meta.json")):
        meta = json.loads(meta_p.read_text())
        rows_p = meta_p.with_name(meta_p.name.replace(".meta.json", ".jsonl"))
        if meta.get("smoke") or not rows_p.exists():
            continue
        rows = [json.loads(x) for x in rows_p.read_text().splitlines() if x.strip()]
        cells[meta["cell_id"]] = (meta, rows)
    return cells


def _metric_name(meta, key):
    names = meta.get("metric_names") or []
    for cand in METRICS[key]:
        for n in names:
            if cand == n or (not cand.startswith("vllm:") and cand in n):
                return n
    return None


def server_metrics(meta):
    tot = meta.get("metrics_diff_totals") or {}
    out, used = {}, {}
    for k in METRICS:
        n = _metric_name(meta, k)
        used[k] = n
        out[k] = tot.get(n) if n else None
    q, h = out["prefix_queries"], out["prefix_hits"]
    out["hit_rate"] = (h / q) if q else (0.0 if q == 0 and h is not None else None)
    c = out["ttft_count"]
    for k in ("ttft", "prefill", "decode", "queue", "e2e"):
        s = out[f"{k}_sum"]
        out[f"{k}_mean"] = (s / c) if (s is not None and c) else None
    return out, used


def build(results_dir: Path) -> dict:
    results_dir = Path(results_dir)
    cells = load(results_dir)
    group = defaultdict(list)  # (policy, cache, conc) -> [rows per rep]
    table, used_names = [], {}
    for cid, (meta, rows) in sorted(cells.items()):
        group[(meta["policy"], meta["cache"], meta["concurrency"])].append((meta["rep"], rows))
        s = summarize(rows)
        sm, used = server_metrics(meta)
        used_names.update({k: v for k, v in used.items() if v})
        table.append({"cell": cid, "policy": meta["policy"], "cache": meta["cache"], "concurrency": meta["concurrency"],
                      "rep": meta["rep"], "summary": s, "server": sm, "wall_s": meta.get("cell_wall_s")})
    reps = {k: [r for _, r in sorted(v, key=lambda x: x[0])] for k, v in group.items()}

    def em(pol, cache, conc, metric):
        return episode_metric(reps[(pol, cache, conc)], metric)

    def have(*keys):
        return all(k in reps for k in keys)

    H = {}
    for conc, tag in ((1, ""), (8, "H4_")):
        if have(("DYNAMIC", "on", conc), ("STABLE", "on", conc)):
            H[tag + ("H1" if conc == 1 else "H1")] = contrast(em("DYNAMIC", "on", conc, "ttft_later"),
                                                              em("STABLE", "on", conc, "ttft_later"))
            H[tag + "H3_per_decision"] = contrast(em("STABLE", "on", conc, "total_mean"), em("DYNAMIC", "on", conc, "total_mean"))
            H[tag + "H3_per_episode"] = contrast(em("STABLE", "on", conc, "episode_total"), em("DYNAMIC", "on", conc, "episode_total"))
        pols = ("DYNAMIC", "STABLE", "STABLE200") if conc == 1 else ("DYNAMIC", "STABLE")
        for pol in pols:
            if have((pol, "on", conc), (pol, "off", conc)):
                H[f"{tag}H2_{pol}_ttft"] = contrast(em(pol, "on", conc, "ttft_mean"), em(pol, "off", conc, "ttft_mean"))
                H[f"{tag}H2_{pol}_ttft_later"] = contrast(em(pol, "on", conc, "ttft_later"), em(pol, "off", conc, "ttft_later"))
                H[f"{tag}H2_{pol}_ttft_first"] = contrast(em(pol, "on", conc, "ttft_first"), em(pol, "off", conc, "ttft_first"))
                H[f"{tag}H2_{pol}_total"] = contrast(em(pol, "on", conc, "total_mean"), em(pol, "off", conc, "total_mean"))
                H[f"{tag}H2_{pol}_episode"] = contrast(em(pol, "on", conc, "episode_total"), em(pol, "off", conc, "episode_total"))
    g5 = {}
    for (pol, cache, conc), rs in reps.items():
        if conc == 1 and len(rs) == 2:
            g5[f"{pol}_{cache}_c1"] = gates.g5(rs[0], rs[1])
    pooled = {}
    for (pol, cache, conc), rs in reps.items():
        pooled[f"{pol}_{cache}_c{conc}"] = summarize([r for rows in rs for r in rows])
    g4 = None
    env_p = results_dir / "box_env.json"
    if env_p.exists():
        env = json.loads(env_p.read_text())
        machine = {"lifecycle": env.get("instance_life_cycle"), "instance_type": env.get("instance_type"),
                   "gpus": env.get("gpus"), "driver": env.get("driver"), "vllm": env.get("vllm"), "torch": env.get("torch")}
        g4 = gates.g4(machine, [m.get("gpu_apps_before", []) for m, _ in cells.values()])
    return {"cells": table, "pooled": pooled, "contrasts": H, "g5": g5, "g4": g4, "metric_names_used": used_names,
            "bootstrap": {"B": B, "seed": SEED, "ci": "95% percentile"}}


def _f(x, k=3):
    return "–" if x is None else f"{x:.{k}f}"


def _rel(x):
    return "–" if x is None else f"{100 * x:+.1f}%"


def _ms(x):
    return "–" if x is None else f"{1000 * x:.0f}"


def write_outputs(out: dict, results_dir: Path):
    results_dir = Path(results_dir)
    a = results_dir / "analysis"
    (a / "csv").mkdir(parents=True, exist_ok=True)
    (a / "summary.json").write_text(json.dumps(out, indent=1, default=str))
    # CSV: one row per cell and decision subset
    with open(a / "csv" / "cells.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["cell", "policy", "cache", "concurrency", "rep", "subset", "n", "ttft_med_s", "ttft_p95_s",
                    "total_med_s", "total_p95_s", "cached_share", "prompt_tokens_mean", "out_tokens_mean",
                    "episode_total_mean_s"])
        for c in out["cells"]:
            for sub in ("all", "first", "later"):
                b = c["summary"][sub]
                if not b.get("n"):
                    continue
                w.writerow([c["cell"], c["policy"], c["cache"], c["concurrency"], c["rep"], sub, b["n"], b["ttft_med"],
                            b["ttft_p95"], b["total_med"], b["total_p95"], b["cached_share"], b["prompt_mean"],
                            b["out_mean"], c["summary"]["episode_total_mean"]])
    with open(a / "csv" / "pooled.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["condition", "subset", "n", "ttft_med_s", "ttft_p95_s", "total_med_s", "total_p95_s", "cached_share",
                    "episode_total_mean_s"])
        for k, s in sorted(out["pooled"].items()):
            for sub in ("all", "first", "later"):
                b = s[sub]
                if b.get("n"):
                    w.writerow([k, sub, b["n"], b["ttft_med"], b["ttft_p95"], b["total_med"], b["total_p95"],
                                b["cached_share"], s["episode_total_mean"]])
    with open(a / "csv" / "server_metrics.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        keys = ["hit_rate", "prefix_queries", "prefix_hits", "ttft_mean", "prefill_mean", "decode_mean", "queue_mean",
                "e2e_mean", "preemptions", "prompt_tokens", "generation_tokens"]
        w.writerow(["cell"] + keys)
        for c in out["cells"]:
            w.writerow([c["cell"]] + [c["server"].get(k) for k in keys])
    with open(a / "csv" / "contrasts.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["contrast", "n_episodes", "mean_diff_s", "ci_lo_s", "ci_hi_s", "claimed", "mean_a_s", "mean_b_s", "rel"])
        for k, c in out["contrasts"].items():
            w.writerow([k, c["n"], c["mean"], c["lo"], c["hi"], c["claimed"], c["mean_a"], c["mean_b"], c["rel"]])

    L = ["# RV3 tables", "", "Generated by scripts/analysis.py from results/raw (smoke cells excluded). Times in ms "
         "unless marked; client-side, localhost. `first` = each episode's first decision (i = 0), `later` = i ≥ 1.", ""]
    L += ["## Per cell (client)", "",
          "| cell | n | TTFT med first | TTFT med later | TTFT p95 later | total med first | total med later | total p95 all | cached share later | s/episode |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for c in out["cells"]:
        s = c["summary"]
        f, l, al = s["first"], s["later"], s["all"]
        L.append(f"| {c['cell']} | {al['n']} | {_ms(f.get('ttft_med'))} | {_ms(l.get('ttft_med'))} | {_ms(l.get('ttft_p95'))} | "
                 f"{_ms(f.get('total_med'))} | {_ms(l.get('total_med'))} | {_ms(al.get('total_p95'))} | "
                 f"{_f(l.get('cached_share'))} | {s['episode_total_mean']:.2f} |")
    L += ["", "## Pooled over repetitions", "",
          "| condition | n | TTFT med all | TTFT p95 all | TTFT med first | TTFT med later | total med all | total p95 all | cached share all | s/episode |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for k, s in sorted(out["pooled"].items()):
        al, f, l = s["all"], s["first"], s["later"]
        L.append(f"| {k} | {al['n']} | {_ms(al['ttft_med'])} | {_ms(al['ttft_p95'])} | {_ms(f.get('ttft_med'))} | "
                 f"{_ms(l.get('ttft_med'))} | {_ms(al['total_med'])} | {_ms(al['total_p95'])} | {_f(al['cached_share'])} | "
                 f"{s['episode_total_mean']:.2f} |")
    L += ["", "## Server /metrics (difference over the timed part of each cell)", "",
          "Names used: " + ", ".join(f"{k} = `{v}`" for k, v in sorted(out["metric_names_used"].items())), "",
          "| cell | hit rate | mean TTFT | mean prefill | mean decode | mean queue | preemptions |", "|---|---|---|---|---|---|---|"]
    for c in out["cells"]:
        m = c["server"]
        L.append(f"| {c['cell']} | {_f(m.get('hit_rate'))} | {_ms(m.get('ttft_mean'))} | {_ms(m.get('prefill_mean'))} | "
                 f"{_ms(m.get('decode_mean'))} | {_ms(m.get('queue_mean'))} | {_f(m.get('preemptions'), 0)} |")
    L += ["", "## Contrasts (paired by episode, mean difference, 95% bootstrap CI)", "",
          "| contrast | episodes | A − B (ms) | CI (ms) | claimed | mean A (ms) | mean B (ms) | relative |", "|---|---|---|---|---|---|---|---|"]
    for k, c in out["contrasts"].items():
        L.append(f"| {k} | {c['n']} | {1000 * c['mean']:+.1f} | [{1000 * c['lo']:+.1f}, {1000 * c['hi']:+.1f}] | "
                 f"{'yes' if c['claimed'] else 'no'} | {1000 * c['mean_a']:.1f} | {1000 * c['mean_b']:.1f} | "
                 f"{_rel(c['rel'])} |")
    L += ["", "## G5 repeatability (median total time per decision, rep 1 vs rep 2, tolerance 10%)", "",
          "| condition | rep 1 (ms) | rep 2 (ms) | rel. diff | pass |", "|---|---|---|---|---|"]
    for k, g in sorted(out["g5"].items()):
        L.append(f"| {k} | {_ms(g['median_a'])} | {_ms(g['median_b'])} | {100 * g['rel_diff']:.1f}% | {'yes' if g['pass'] else 'NO'} |")
    (results_dir / "tables.md").write_text("\n".join(L) + "\n")


def main():
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results"
    out = build(d)
    write_outputs(out, d)
    print("cells", len(out["cells"]), "contrasts", len(out["contrasts"]))


if __name__ == "__main__":
    main()
