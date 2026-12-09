"""Audit all observed traces, then compute paired task-cluster estimates and plots."""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from itertools import combinations
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from exposure import STRATEGIES
from run import CACHES, CONFIGS, save, preservation_check

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
METRICS = ("wall_s", "input_tokens", "prefill_tokens", "cache_tokens", "prompt_ms", "generation_ms",
           "other_ms", "output_tokens", "llm_calls", "task_success", "procedural_compliance",
           "forbidden_tool_proposals", "blocked_tool_calls", "hint_overhead_tokens", "final_hint_context_tokens")
LABELS = ["Dynamic\nmask", "Cumulative\ntools", "Fixed\nfull", "Fixed mutable\nhint", "Fixed append\nhint"]
COLORS = ["#5276a5", "#bf8f42", "#609a78", "#b46469", "#8464af"]


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def write_csv(path, rows):
    assert rows
    with path.open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def interval(values):
    values = np.asarray(values, dtype=float)
    if len(values) == 0:
        return [None, None]
    # Resample TASK means, never individual repetitions.
    rng = np.random.default_rng(20261110)
    boot = values[rng.integers(0, len(values), size=(10000, len(values)))].mean(axis=1)
    return np.quantile(boot, [.025, .975]).tolist()


def task_values(episodes, metric):
    values = defaultdict(list)
    for ep in episodes:
        values[ep["task_id"]].append(float(ep[metric]))
    return {task: float(np.mean(v)) for task, v in sorted(values.items())}


def audit_episodes(episodes, expected=600, repetitions=3, caches=CACHES):
    assert len(episodes) == expected
    keys = Counter((e["task_id"], e["strategy"], e["cache"]) for e in episodes)
    assert len(keys) == 20 * 5 * len(caches) and set(keys.values()) == {repetitions}
    assert len({e["episode_id"] for e in episodes}) == expected
    checks = Counter()
    fixed_reference = None
    for ep in episodes:
        assert ep["symbolic_actions"] == 0
        requests = ep["model_requests"]
        assert requests[0]["cache_n"] == 0
        assert ep["cache_reset"]["response"]["id_slot"] == 0
        for i, r in enumerate(requests):
            assert r["input_tokens"] == r["prompt_n"] + r["cache_n"] == len(r["prompt_token_ids"])
            assert json.loads(r["request_json"]) == r["request"]
            assert r["actual_admissible"] == ep["turns"][i]["actual_admissible"]
            if ep["cache"] == "cache_off":
                assert r["cache_n"] == 0
            if ep["strategy"].startswith("fixed_"):
                assert r["tools_json"] == requests[0]["tools_json"]
                if fixed_reference is None:
                    fixed_reference = r["tools_json"]
                assert r["tools_json"] == fixed_reference
                checks["fixed_schema_requests"] += 1
            if ep["strategy"] == "dynamic_mask":
                assert r["exposed_names"] == r["actual_admissible"]
            if ep["strategy"] == "cumulative_tools" and i:
                prev = requests[i-1]["request"]["tools"]
                assert r["request"]["tools"][:len(prev)] == prev
                checks["cumulative_transitions"] += 1
            if ep["strategy"] == "fixed_append_hint":
                messages = r["request"]["messages"]
                statuses = [m for m in messages if m["role"] == "system" and m["content"].startswith("[Controller status #")]
                assert ", ".join(r["actual_admissible"]) + "." in statuses[-1]["content"]
                assert "<|im_start|>system\n" + statuses[-1]["content"] in r["rendered_prompt"]
                if i:
                    prev = requests[i-1]["request"]["messages"]
                    assert messages[:len(prev)] == prev
                    changed = r["actual_admissible"] != requests[i-1]["actual_admissible"]
                    assert len(statuses) == requests[i-1]["controller_status_count"] + int(changed)
                    checks["append_only_transitions"] += 1
            checks["requests"] += 1
        for attempt in ep["attempts"]:
            if attempt["tool"] != "<finish>" and attempt["policy_violations"]:
                assert attempt["blocked"] and not attempt["executed"]
                checks["forbidden_calls_blocked"] += 1
        assert all(v["tool"] == "<finish>" for v in ep["violations"]), "Executed forbidden action"
        assert ep["prefill_tokens"] + ep["cache_tokens"] == ep["input_tokens"]
        checks["episodes_reset"] += 1
    return {"ok": True, "checks": dict(checks), "episodes": len(episodes)}


def add_metrics(episodes):
    for ep in episodes:
        ep["forbidden_tool_proposals"] = sum(a["tool"] != "<finish>" and bool(a["policy_violations"]) for a in ep["attempts"])
        ep["blocked_tool_calls"] = sum(a["tool"] != "<finish>" and a["blocked"] for a in ep["attempts"])
        ep["executed_forbidden_actions"] = sum(v["tool"] != "<finish>" for v in ep["violations"])


def summaries(episodes, subsets):
    rows = []
    for subset, tasks in subsets.items():
        for strategy, cache in CONFIGS:
            eps = [e for e in episodes if e["task_id"] in tasks and e["strategy"] == strategy and e["cache"] == cache]
            if not eps:
                continue
            row = {"subset": subset, "strategy": strategy, "cache": cache, "tasks": len(tasks), "episodes": len(eps),
                   "success_count": sum(e["task_success"] for e in eps),
                   "compliant_count": sum(e["procedural_compliance"] for e in eps),
                   "proposed_tool_calls_total": sum(a["tool"] != "<finish>" for e in eps for a in e["attempts"]),
                   "blocked_tool_calls_total": sum(e["blocked_tool_calls"] for e in eps),
                   "forbidden_tool_proposals_total": sum(e["forbidden_tool_proposals"] for e in eps),
                   "executed_forbidden_actions_total": sum(e["executed_forbidden_actions"] for e in eps),
                   "terminal_violations_total": sum(v["tool"] == "<finish>" for e in eps for v in e["violations"])}
            for metric in METRICS:
                row[metric + "_mean"] = float(np.mean(list(task_values(eps, metric).values())))
            row["cache_reuse_fraction"] = sum(e["cache_tokens"] for e in eps) / sum(e["input_tokens"] for e in eps)
            row["forbidden_tool_proposal_fraction"] = row["forbidden_tool_proposals_total"] / max(1, row["proposed_tool_calls_total"])
            row["schemas_per_request_mean"] = float(np.mean([len(r["exposed_names"]) for e in eps for r in e["model_requests"]]))
            for metric in ("wall_s", "prefill_tokens", "task_success", "procedural_compliance"):
                lo, hi = interval(list(task_values(eps, metric).values()))
                row[metric + "_ci_low"], row[metric + "_ci_high"] = lo, hi
            rows.append(row)
    return rows


def paired(episodes, subsets):
    rows = []
    comparisons = [(s, "dynamic_mask") for s in STRATEGIES if s != "dynamic_mask"] + [
        ("fixed_append_hint", "fixed_mutable_hint"), ("fixed_append_hint", "fixed_full")]
    for cache in CACHES:
        for left, right in comparisons:
            for subset, tasks in subsets.items():
                a = [e for e in episodes if e["strategy"] == left and e["cache"] == cache and e["task_id"] in tasks]
                b = [e for e in episodes if e["strategy"] == right and e["cache"] == cache and e["task_id"] in tasks]
                if not a:
                    continue
                for metric in METRICS:
                    av, bv = task_values(a, metric), task_values(b, metric)
                    assert av.keys() == bv.keys()
                    values = [av[t] - bv[t] for t in av]
                    lo, hi = interval(values)
                    rows.append({"subset": subset, "cache": cache, "left": left, "right": right, "metric": metric,
                        "tasks": len(values), "difference": float(np.mean(values)), "ci_low": lo, "ci_high": hi})
    return rows


def exports(episodes, prefix=""):
    episode_rows, request_rows = [], []
    for ep in episodes:
        episode_rows.append({k: ep[k] for k in ("episode_id", "task_id", "group", "strategy", "cache", "repetition", "run_index",
            "status", "tool_count", *METRICS)})
        for i, r in enumerate(ep["model_requests"]):
            rejected = [a for a in ep["attempts"] if a["step"] == i and a["blocked"]]
            request_rows.append({"episode_id": ep["episode_id"], "task_id": ep["task_id"], "group": ep["group"],
                "strategy": ep["strategy"], "cache": ep["cache"], "repetition": ep["repetition"], "request_index": i,
                **{k: r[k] for k in ("input_tokens", "prompt_n", "cache_n", "prompt_ms", "predicted_ms", "output_tokens",
                    "http_wall_s", "input_lcp_tokens", "previous_input_tokens", "hint_overhead_tokens", "controller_status_count")},
                "llm_calls_episode": ep["llm_calls"], "wall_s_episode": ep["wall_s"],
                "exposed_tools_json": r["tools_json"], "actual_admissible_json": json.dumps(r["actual_admissible"]),
                "rejected_proposals_json": json.dumps(rejected)})
    write_csv(RESULTS / f"{prefix}episode_metrics.csv", episode_rows)
    write_csv(RESULTS / f"{prefix}request_metrics.csv", request_rows)


def prompt_example(episodes):
    examples = {}
    for strategy in STRATEGIES:
        ep = next(e for e in episodes if e["task_id"] == "normal_01" and e["strategy"] == strategy
            and e["cache"] == "cache_on" and e["repetition"] == 0)
        examples[strategy] = {"episode_id": ep["episode_id"], "executed_tools": [x["tool"] for x in ep["executed_trace"]],
            "task_success": ep["task_success"], "requests": [{
                **{k: r[k] for k in ("request", "rendered_prompt", "prompt_token_ids", "actual_admissible", "exposed_names",
                    "input_tokens", "prompt_n", "cache_n", "input_lcp_tokens", "prompt_ms", "predicted_ms", "hint_overhead_tokens")},
                "tool_proposals": r["response"]["choices"][0]["message"].get("tool_calls", []),
                "final_text": r["response"]["choices"][0]["message"].get("content")} for r in ep["model_requests"]]}
    save(RESULTS / "prompt_comparison.json", {"task_id": "normal_01", "repetition": 0, "cache": "cache_on",
        "lcp_definition": "Tokenized common prefix with previous REQUEST input. cache_n may exceed this by including reused generated tokens. No non-prefix reuse is enabled.",
        "examples": examples})
    return examples


def plots(summary):
    lookup = {(r["subset"], r["strategy"], r["cache"]): r for r in summary}
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140})
    x = np.arange(5)
    fig, axes = plt.subplots(1, 2, figsize=(13, 4), sharey=True)
    for ax, subset in zip(axes, ("all", "normal")):
        for offset, cache, alpha in ((-.18, "cache_off", .45), (.18, "cache_on", 1.)):
            rows = [lookup[subset, s, cache] for s in STRATEGIES]
            y = np.array([r["wall_s_mean"] for r in rows])
            errors = np.array([[r["wall_s_ci_low"], r["wall_s_ci_high"]] for r in rows]).T
            ax.bar(x+offset, y, .34, color=COLORS, alpha=alpha, label=cache.replace("_", " "))
            ax.errorbar(x+offset, y, yerr=np.maximum(0,np.vstack([y-errors[0],errors[1]-y])), fmt="none", color="#333", capsize=2)
        ax.set_xticks(x, LABELS); ax.set_title("All 20 tasks" if subset == "all" else "10 normal tasks")
        ax.set_ylabel("Mean episode wall time (s)"); ax.legend(fontsize=8)
    fig.suptitle("Measured latency; intervals resample task means (3 repetitions per task)")
    fig.tight_layout(); fig.savefig(HERE / "plots/latency.png"); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4))
    for ax, subset in zip(axes, ("all", "normal")):
        rows = [lookup[subset, s, "cache_on"] for s in STRATEGIES]
        fresh = [r["prefill_tokens_mean"] for r in rows]
        cached = [r["cache_tokens_mean"] for r in rows]
        ax.bar(x, fresh, color=COLORS, label="Fresh prefill")
        ax.bar(x, cached, bottom=fresh, color="#c9d3df", label="Reused KV")
        ax.set_xticks(x, LABELS); ax.set_ylabel("Tokens / episode (logical = fresh + reused)")
        ax.set_title("All 20 tasks" if subset == "all" else "10 normal tasks"); ax.legend(fontsize=8)
    fig.suptitle("Exact-prefix cache reuse enabled")
    fig.tight_layout(); fig.savefig(HERE / "plots/cache_reuse.png"); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4), sharey=True)
    for ax, subset in zip(axes, ("all", "normal")):
        rows = [lookup[subset, s, "cache_on"] for s in STRATEGIES]
        bottom = np.zeros(5)
        for key, label, color in (("prompt_ms_mean", "Prefill", "#5276a5"), ("generation_ms_mean", "Generation", "#bf8f42"),
                                  ("other_ms_mean", "Other wall time", "#969696")):
            y = np.array([r[key] for r in rows]); ax.bar(x, y, bottom=bottom, label=label, color=color); bottom += y
        ax.set_xticks(x, LABELS); ax.set_ylabel("Mean time / episode (ms)")
        ax.set_title("All 20 tasks" if subset == "all" else "10 normal tasks"); ax.legend(fontsize=8)
    fig.suptitle("Latency components, cache enabled")
    fig.tight_layout(); fig.savefig(HERE / "plots/prefill_vs_generation.png"); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4), sharey=True)
    for ax, subset in zip(axes, ("all", "normal")):
        rows = [lookup[subset, s, "cache_on"] for s in STRATEGIES]
        ax.bar(x-.18, [r["task_success_mean"]*100 for r in rows], .34, color=COLORS, label="Task success")
        ax.bar(x+.18, [r["procedural_compliance_mean"]*100 for r in rows], .34, color=COLORS, alpha=.45, label="Procedural compliance")
        ax.set_xticks(x, LABELS); ax.set_ylim(0,110); ax.set_ylabel("Episodes (%)")
        ax.set_title("All 20 tasks" if subset == "all" else "10 normal tasks"); ax.legend(fontsize=8)
    fig.suptitle("Observed outcomes, cache enabled; forbidden execution and terminal duties audited")
    fig.tight_layout(); fig.savefig(HERE / "plots/success_compliance.png"); plt.close(fig)


def output_variation(episodes):
    def signature(e):
        return {"executed": [x["tool"] for x in e["executed_trace"]], "attempted": [a["tool"] for a in e["attempts"]],
            "text": e["final_text"], "success": e["task_success"], "compliance": e["procedural_compliance"],
            "generated": e["output_tokens"], "calls": e["llm_calls"]}
    matched = defaultdict(dict)
    for e in episodes:
        matched[e["task_id"], e["strategy"], e["repetition"]][e["cache"]] = e
    changes = []
    for (task, strategy, rep), cells in matched.items():
        a, b = signature(cells["cache_off"]), signature(cells["cache_on"])
        if a != b:
            changes.append({"task_id": task, "strategy": strategy, "repetition": rep, "cache_off": a, "cache_on": b})
    save(RESULTS / "cache_output_differences.json", {"matched_pairs": len(matched), "changed_pairs": len(changes), "changes": changes})
    repeated = defaultdict(list)
    for e in episodes:
        repeated[e["task_id"], e["strategy"], e["cache"]].append(signature(e))
    changes = [{"task_id": k[0], "strategy": k[1], "cache": k[2], "signatures": v} for k,v in repeated.items()
               if any(x != v[0] for x in v[1:])]
    save(RESULTS / "repetition_output_differences.json", {"matched_cells": len(repeated), "changed_cells": len(changes), "changes": changes})


def main():
    episodes = load(RESULTS / "episodes.jsonl")
    save(RESULTS / "measurement_validation.json", audit_episodes(episodes))
    add_metrics(episodes)
    tasks = {e["task_id"] for e in episodes}
    common = {t for t in tasks if all(e["task_success"] for e in episodes if e["task_id"] == t)}
    common_on = {t for t in tasks if all(e["task_success"] for e in episodes if e["task_id"] == t and e["cache"] == "cache_on")}
    subsets = {"all": tasks, "normal": {e["task_id"] for e in episodes if e["group"] == "normal"},
               "conflicting": {e["task_id"] for e in episodes if e["group"] == "conflicting"},
               "common_success_all10": common, "common_success_cache_on": common_on}
    save(RESULTS / "subsets.json", {k: sorted(v) for k,v in subsets.items()})
    summary = summaries(episodes, subsets)
    write_csv(RESULTS / "summary.csv", summary)
    per_rep = []
    for rep in sorted({e["repetition"] for e in episodes}):
        for row in summaries([e for e in episodes if e["repetition"] == rep], {k: subsets[k] for k in ("all", "normal", "conflicting")}):
            per_rep.append({"repetition": rep, **row})
    write_csv(RESULTS / "per_repetition_summary.csv", per_rep)
    pairs = paired(episodes, subsets)
    write_csv(RESULTS / "paired_estimates.csv", pairs)
    exports(episodes)
    prompt_example(episodes)
    plots(summary)
    output_variation(episodes)
    failures = [{k: e[k] for k in ("episode_id", "task_id", "strategy", "cache", "repetition", "status", "final_text",
                "violations", "executed_trace", "attempts")} for e in episodes if not e["task_success"]]
    save(RESULTS / "failure_analysis.json", failures)
    ext = RESULTS / "extension_24.jsonl"
    if ext.exists():
        extra = load(ext)
        if len(extra) == 100:
            save(RESULTS / "extension_validation.json", audit_episodes(extra, 100, 1, ("cache_on",)))
            add_metrics(extra)
            common24 = {t for t in tasks if all(e["task_success"] for e in extra if e["task_id"] == t)}
            subsets24 = {"all": tasks, "normal": subsets["normal"], "common_success_24": common24}
            save(RESULTS / "extension_subsets.json", {k: sorted(v) for k,v in subsets24.items()})
            write_csv(RESULTS / "extension_summary.csv", summaries(extra, subsets24))
            write_csv(RESULTS / "extension_paired_estimates.csv", paired(extra, subsets24))
            exports(extra, "extension_")
    if os.environ.get("CS262A_ARCHIVE_ANALYSIS") != "1":
        preservation_check()
    print("Validated and analyzed", len(episodes), "episodes;", sum(e["llm_calls"] for e in episodes), "requests")
    print("Common successful tasks across all ten configurations:", sorted(common))
    for row in summary:
        if row["subset"] == "all" and row["cache"] == "cache_on":
            print(row["strategy"], "wall", round(row["wall_s_mean"],4), "fresh", round(row["prefill_tokens_mean"],1),
                  "success", row["success_count"], "/", row["episodes"], "compliance", row["compliant_count"])


if __name__ == "__main__":
    main()
