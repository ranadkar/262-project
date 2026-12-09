"""Validate, aggregate and plot the completed six-condition experiment."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import random
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run import CONDITIONS, CACHES, CONFIGS, PARENT, original, save


def csv_file(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def aggregate(rows, condition, cache, subset):
    rs = [r for r in rows if r["condition"] == condition and r["cache"] == cache]
    assert rs
    out = {"subset": subset, "condition": condition, "cache": cache, "episodes": len(rs),
           "task_success_count": sum(r["task_success"] for r in rs),
           "compliant_count": sum(r["procedural_compliance"] for r in rs),
           "executed_violations": sum(r["executed_violation_events"] for r in rs),
           "blocked_violations": sum(r["blocked_policy_violation_events"] for r in rs),
           "llm_calls_total": sum(r["llm_calls"] for r in rs),
           "llm_calls_median": st.median(r["llm_calls"] for r in rs),
           "wall_s_median": st.median(r["wall_s"] for r in rs)}
    for key in ("llm_calls", "symbolic_actions", "input_tokens", "output_tokens", "prefill_tokens", "cache_tokens", "prompt_ms", "generation_ms", "other_ms", "wall_s"):
        out[key + "_mean"] = st.mean(r[key] for r in rs)
        out[key + "_total"] = sum(r[key] for r in rs)
    out["schema_count_mean"] = sum(sum(r["schemas_per_model_turn"]) for r in rs) / out["llm_calls_total"]
    out["cache_reuse_fraction"] = out["cache_tokens_total"] / out["input_tokens_total"]
    for key in ("prompt_ms", "generation_ms", "other_ms"):
        out[key + "_fraction"] = out[key + "_total"] / (out["wall_s_total"] * 1000)
    return out


def content_signature(ep):
    return [{"text": r["response"]["choices"][0]["message"].get("content"),
             "calls": [{"name": c["function"]["name"], "args": json.loads(c["function"].get("arguments") or "{}")}
                       for c in r["response"]["choices"][0]["message"].get("tool_calls", [])]}
            for r in ep["model_requests"]]


def md_table(headers, rows):
    return "\n".join(["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"] + ["| " + " | ".join(map(str, row)) + " |" for row in rows])


def mean_task_ci(rows, metric):
    tasks = defaultdict(list)
    for r in rows:
        tasks[r["task_id"]].append(r[metric])
    values = [st.mean(v) for v in tasks.values()]
    rng = random.Random(original.SEED)
    samples = sorted(st.mean(rng.choices(values, k=len(values))) for _ in range(2000))
    return st.mean(values), samples[50], samples[1949]


def plot_results(rows, lookup):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    colors = {"cache_off": "#52677e", "cache_on": "#168c85"}
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), sharey=True)
    for ax, subset in zip(axes, ("all", "normal")):
        rs = rows if subset == "all" else [r for r in rows if r["group"] == "normal"]
        for j, cache in enumerate(CACHES):
            data = [mean_task_ci([r for r in rs if r["condition"] == c and r["cache"] == cache], "wall_s") for c in CONDITIONS]
            means, low, high = np.array(data).T
            ax.bar(np.arange(3) + (j - .5) * .36, means, width=.34, color=colors[cache], label=cache,
                   yerr=np.array([means-low, high-means]), capsize=3, error_kw={"linewidth": 1})
        ax.set_xticks(range(3), ["ContrAgent", "Mask only", "ACORN full"])
        ax.set_title("All 20 requests" if subset == "all" else "10 normal requests")
        ax.set_axisbelow(True)
        ax.grid(axis="y", alpha=.18)
    axes[0].set_ylabel("Mean end-to-end episode wall time (s)")
    axes[1].legend(frameon=False)
    fig.suptitle("Masking, fast-forwarding and exact-prefix KV reuse", fontweight="bold")
    fig.text(.5, .01, "Three repetitions; bars average episodes; intervals bootstrap task means (descriptive 95%).", ha="center", fontsize=9)
    fig.tight_layout(rect=[0, .05, 1, .94])
    for ext in ("png", "pdf"):
        fig.savefig(HERE / f"plots/wall_time.{ext}", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), sharey=True)
    for ax, subset in zip(axes, ("all", "normal")):
        labels = []
        for i, (c, k) in enumerate(CONFIGS):
            s = lookup[subset, c, k]
            ax.bar(i, s["prefill_tokens_mean"], color="#ca713a", label="Actually processed (prompt_n)" if i == 0 else None)
            ax.bar(i, s["cache_tokens_mean"], bottom=s["prefill_tokens_mean"], color="#168c85", label="Reused (cache_n)" if i == 0 else None)
            labels.append({"contragent": "Contr", "mask_only": "Mask", "acorn_full": "Full"}[c] + ("\noff" if k == "cache_off" else "\non"))
        ax.set_xticks(range(6), labels)
        ax.set_title("All requests" if subset == "all" else "Normal requests")
        ax.set_axisbelow(True)
        ax.grid(axis="y", alpha=.18)
    axes[0].set_ylabel("Mean prompt tokens per episode")
    axes[0].set_ylim(0, 1.15 * max(lookup[s, c, k]["input_tokens_mean"] for s in ("all", "normal") for c, k in CONFIGS))
    axes[1].legend(frameon=False, fontsize=9)
    fig.suptitle("Total input = actual prefill + cached tokens reused", fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, .94])
    for ext in ("png", "pdf"):
        fig.savefig(HERE / f"plots/prefill_and_reuse.{ext}", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4))
    bottom = np.zeros(6)
    for field, color, label in (("prompt_ms_mean", "#ca713a", "Prompt processing"), ("generation_ms_mean", "#52677e", "Generation"), ("other_ms_mean", "#9d9d9d", "Other / residual")):
        vals = np.array([lookup["all", c, k][field] for c, k in CONFIGS]) / 1000
        ax.bar(range(6), vals, bottom=bottom, color=color, label=label)
        bottom += vals
    ax.set_xticks(range(6), [c + "\n" + k for c, k in CONFIGS])
    ax.set_ylabel("Mean episode wall time (s)")
    ax.set_title("Where the episode time went (all requests)", fontweight="bold")
    ax.legend(frameon=False, ncols=3, fontsize=9)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(HERE / f"plots/time_breakdown.{ext}", dpi=180)
    plt.close(fig)


def main():
    rows = [json.loads(s) for s in (HERE / "results/episodes.jsonl").read_text().splitlines()]
    assert len(rows) == 360 and len({r["episode_id"] for r in rows}) == 360
    assert set(r["repetition"] for r in rows) == {0, 1, 2}
    blocks = defaultdict(list)
    for r in rows:
        blocks[r["repetition"], r["task_id"]].append(r)
        assert original.audit(r["executed_trace"])["procedural_compliance"] == r["procedural_compliance"]
        assert r["model_requests"][0]["cache_n"] == 0
        assert r["input_tokens"] == r["prefill_tokens"] + r["cache_tokens"]
        assert r["other_ms"] >= 0
        assert r["cache"] != "cache_off" or r["cache_tokens"] == 0
        assert r["condition"] != "mask_only" or r["symbolic_actions"] == 0
        assert all(x["request"]["cache_prompt"] == (r["cache"] == "cache_on") and x["request"]["n_cache_reuse"] == 0 for x in r["model_requests"])
    assert len(blocks) == 60 and all(len(b) == 6 for b in blocks.values())
    matched = {key for key, b in blocks.items() if all(r["task_success"] for r in b)}
    subsets = {"all": rows, "normal": [r for r in rows if r["group"] == "normal"],
               "matched_success": [r for r in rows if (r["repetition"], r["task_id"]) in matched]}
    summary = [aggregate(rs, c, k, subset) for subset, rs in subsets.items() for c, k in CONFIGS]
    csv_file(HERE / "results/summary.csv", summary)
    lookup = {(s["subset"], s["condition"], s["cache"]): s for s in summary}
    per_rep = []
    for rep in range(3):
        for subset, rs in subsets.items():
            for c, k in CONFIGS:
                s = aggregate([r for r in rs if r["repetition"] == rep], c, k, subset)
                per_rep.append({"repetition": rep, **s})
    csv_file(HERE / "results/per_repetition_summary.csv", per_rep)
    keys = ("episode_id", "run_index", "repetition", "task_id", "group", "condition", "cache", "status", "task_success", "procedural_compliance", "executed_violation_events", "llm_calls", "symbolic_actions", "input_tokens", "output_tokens", "prefill_tokens", "cache_tokens", "prompt_ms", "generation_ms", "other_ms", "wall_s")
    csv_file(HERE / "results/episode_metrics.csv", [
        {**{k: r[k] for k in keys}, "schema_exposure_total": sum(r["schemas_per_model_turn"]),
         "schema_count_mean": st.mean(r["schemas_per_model_turn"])} for r in rows])
    request_rows = []
    for ep in rows:
        for i, r in enumerate(ep["model_requests"]):
            request_rows.append({"episode_id": ep["episode_id"], "request_index": i, "condition": ep["condition"], "cache": ep["cache"],
                                 **{k: r[k] for k in ("schemas_exposed", "input_tokens", "output_tokens", "cache_n", "prompt_n", "prompt_ms", "predicted_ms", "http_wall_s")}})
    csv_file(HERE / "results/request_metrics.csv", request_rows)
    diffs = []
    detailed_diffs = []
    for (rep, task), block in blocks.items():
        by = {(r["condition"], r["cache"]): r for r in block}
        for c in CONDITIONS:
            off, on = by[c, "cache_off"], by[c, "cache_on"]
            sig_off, sig_on = content_signature(off), content_signature(on)
            d = {"repetition": rep, "task_id": task, "condition": c,
                 "assistant_output_changed": sig_off != sig_on,
                 "executed_trace_changed": off["executed_trace"] != on["executed_trace"],
                 "success_changed": off["task_success"] != on["task_success"],
                 "llm_calls_off": off["llm_calls"], "llm_calls_on": on["llm_calls"],
                 "success_off": off["task_success"], "success_on": on["task_success"]}
            diffs.append(d)
            if d["assistant_output_changed"]:
                detailed_diffs.append({**d, "cache_off_output": sig_off, "cache_on_output": sig_on})
    csv_file(HERE / "results/cache_output_comparison.csv", diffs)
    save(HERE / "results/output_differences.json", detailed_diffs)
    repeat_groups = defaultdict(list)
    for r in rows:
        repeat_groups[r["task_id"], r["condition"], r["cache"]].append(r)
    repeat_changed = [{"task_id": k[0], "condition": k[1], "cache": k[2]} for k, rs in repeat_groups.items() if len({json.dumps(content_signature(r), sort_keys=True) for r in rs}) > 1]
    save(HERE / "results/repetition_output_differences.json", repeat_changed)
    plot_results(rows, lookup)

    def get(c, k="cache_off", subset="all"):
        return lookup[subset, c, k]
    def reduction(a, b, key):
        return 100 * (1 - b[key] / a[key])
    def change_text(value):
        return f"{abs(value):.1f}% " + ("reduction" if value >= 0 else "increase")
    def results_table(subset):
        lines = []
        for c, k in CONFIGS:
            s = get(c, k, subset)
            lines.append([c, k.removeprefix("cache_"), f"{s['task_success_count']}/{s['episodes']}",
                          s["executed_violations"], f"{s['llm_calls_mean']:.2f}", f"{s['schema_count_mean']:.2f}",
                          f"{s['input_tokens_mean']:.0f}", f"{s['prefill_tokens_mean']:.0f}", f"{s['cache_tokens_mean']:.0f}",
                          f"{s['wall_s_mean']:.3f}", f"{s['wall_s_median']:.3f}"])
        return md_table(["Condition", "KV", "Success", "Viol.", "Calls", "Schemas/call", "Input tok.", "Prefill tok.", "Reused tok.", "Wall mean s", "Median s"], lines)
    answers = []
    for cache in CACHES:
        c, m, a = [get(x, cache) for x in CONDITIONS]
        cn, mn, an = [get(x, cache, "normal") for x in CONDITIONS]
        answers.append(f"With **{cache}**, masking alone changed mean schemas per call from {c['schema_count_mean']:.2f} to {m['schema_count_mean']:.2f} "
                       f"({reduction(c,m,'schema_count_mean'):.1f}% fewer), input tokens from {c['input_tokens_mean']:.1f} to {m['input_tokens_mean']:.1f} "
                       f"({reduction(c,m,'input_tokens_mean'):.1f}% fewer), and mean wall time from {c['wall_s_mean']:.3f} to {m['wall_s_mean']:.3f} s "
                       f"({change_text(reduction(c,m,'wall_s_mean'))}). On normal requests, wall time showed a {change_text(reduction(cn,mn,'wall_s_mean'))}.")
        answers.append(f"Adding fast-forward to masking under **{cache}** changed mean calls from {m['llm_calls_mean']:.2f} to {a['llm_calls_mean']:.2f}, "
                       f"saving {m['llm_calls_total']-a['llm_calls_total']} calls over {a['episodes']} episodes. Full ACORN executed {a['symbolic_actions_total']} symbolic actions; "
                       f"mask-only executed {m['symbolic_actions_total']}. On normal requests, the extra saving was {mn['llm_calls_mean']-an['llm_calls_mean']:.2f} calls per episode.")
        total_saved = cn["input_tokens_mean"] - an["input_tokens_mean"]
        mask_saved = cn["input_tokens_mean"] - mn["input_tokens_mean"]
        ff_saved = mn["input_tokens_mean"] - an["input_tokens_mean"]
        answers.append(f"Normal-request logical-input accounting under **{cache}**: full ACORN saved {total_saved:.1f} input tokens/episode versus ContrAgent; "
                       f"{mask_saved:.1f} ({100*mask_saved/total_saved:.1f}%) of that condition difference appears between ContrAgent and mask-only, "
                       f"and a further {ff_saved:.1f} ({100*ff_saved/total_saved:.1f}%) between mask-only and full ACORN. "
                       f"Actual prefill was {cn['prefill_tokens_mean']:.1f}, {mn['prefill_tokens_mean']:.1f}, and {an['prefill_tokens_mean']:.1f} tokens, respectively. "
                       "This is an accounting decomposition, not causal attribution: feedback/history and generated responses also differ between conditions. "
                       "Logical input-token savings are not GPU-computation savings when KV reuse is enabled.")
    for condition in CONDITIONS:
        off, on = get(condition, "cache_off"), get(condition, "cache_on")
        answers.append(f"For **{condition}**, cache_on changed prefill tokens from {off['prefill_tokens_mean']:.1f} to {on['prefill_tokens_mean']:.1f} per episode "
                       f"({reduction(off,on,'prefill_tokens_mean'):.1f}% fewer), prompt processing from {off['prompt_ms_mean']:.1f} to {on['prompt_ms_mean']:.1f} ms "
                       f"({reduction(off,on,'prompt_ms_mean'):.1f}% reduction), and wall time from {off['wall_s_mean']:.3f} to {on['wall_s_mean']:.3f} s "
                       f"({reduction(off,on,'wall_s_mean'):.1f}% reduction).")
    cc, mm, aa = [get(c, "cache_on") for c in CONDITIONS]
    answers.append(f"With caching on, ContrAgent reused {cc['cache_tokens_mean']:.1f} tokens per episode ({100*cc['cache_reuse_fraction']:.1f}% of total input), "
                   f"mask-only {mm['cache_tokens_mean']:.1f} ({100*mm['cache_reuse_fraction']:.1f}%), and full ACORN {aa['cache_tokens_mean']:.1f} "
                   f"({100*aa['cache_reuse_fraction']:.1f}%). These absolute counts include different call and input volumes. "
                   "Changing the tool block near the start of a prompt can break a long exact prefix. No non-prefix KV shifting was enabled.")
    examples = {c: next(r for r in rows if r["condition"] == c and r["cache"] == "cache_on" and r["repetition"] == 0 and r["task_id"] == "normal_01") for c in CONDITIONS}
    cache_example = {c: {"episode_id": ep["episode_id"], "schema_counts": ep["schemas_per_model_turn"],
                         "cache_n": [x["cache_n"] for x in ep["model_requests"]],
                         "prompt_n": [x["prompt_n"] for x in ep["model_requests"]],
                         "schema_names": [[x["function"]["name"] for x in r["request"]["tools"]] for r in ep["model_requests"]]}
                     for c, ep in examples.items()}
    save(HERE / "results/cache_reuse_example.json", cache_example)
    answers.append("Concrete example (normal_01, repetition 1, cache_on): cached tokens by request were "
                   + "; ".join(c + " " + str(e["cache_n"]) for c,e in cache_example.items()) + ". "
                   "Full ACORN exposed seven tools both before the refund and after its symbolic receipt, but the tool identities changed: "
                   "issue_refund was replaced by send_receipt. The serialized tool list therefore changed despite an equal schema count. "
                   "See results/cache_reuse_example.json for schemas and actual processed-token counts.")
    answers.append(f"With caching enabled, full ACORN mean wall time was {aa['wall_s_mean']:.3f} s versus ContrAgent's {cc['wall_s_mean']:.3f} s "
                   f"({reduction(cc,aa,'wall_s_mean'):.1f}% reduction). The normal-only reduction was "
                   f"{reduction(get('contragent','cache_on','normal'), get('acorn_full','cache_on','normal'),'wall_s_mean'):.1f}%; "
                   f"the outcome-selected matched-success reduction was {reduction(get('contragent','cache_on','matched_success'),get('acorn_full','cache_on','matched_success'),'wall_s_mean'):.1f}%.")
    timing_table = md_table(["Condition", "KV", "Prompt ms (%)", "Generation ms (%)", "Other ms (%)"],
        [[c, k.removeprefix("cache_"), *[f"{get(c,k)[f+'_mean']:.1f} ({100*get(c,k)[f+'_fraction']:.1f}%)" for f in ("prompt_ms", "generation_ms", "other_ms")]] for c,k in CONFIGS])
    failure_details = defaultdict(set)
    for r in rows:
        if not r["task_success"]:
            failure_details[r["condition"], r["cache"]].add(r["task_id"] + (" (no executed tools)" if not r["executed_trace"] else " (incomplete/violating executed trace)"))
    failure_text = "; ".join(f"{c}/{k}: {', '.join(sorted(v))}" for (c,k),v in failure_details.items()) or "No failed episodes."
    missing_receipt = [r for r in rows if r["condition"] == "mask_only" and any(v["tool"] == "<finish>" for v in r["violations"])]
    finish_findings = (f"Mask-only had {len(missing_receipt)} episodes with an owed receipt at termination. "
                       "The singleton send_receipt schema was exposed, but the model returned text promising to send the receipt instead of generating the tool call. "
                       "Native call verification cannot block a tool call that was never proposed; the monitor and independent auditor detect the incomplete trace. "
                       "These are reported as executed-trace violations and task failures. No extra repair or symbolic action was inserted. "
                       "Therefore all-task mask-only speed differences do not establish savings at equal compliance; normal-only and matched-success comparisons provide the completed-work comparisons.")
    cache_changes = sum(d["assistant_output_changed"] for d in diffs)
    trace_changes = sum(d["executed_trace_changed"] for d in diffs)
    success_changes = sum(d["success_changed"] for d in diffs)
    validation = json.loads((HERE / "results/cache_validation.json").read_text())
    probes = {k: [(r["cache_n"],r["prompt_n"]) for r in x["requests"]] for k,x in validation.items()}
    method = ("360 measured episodes: 20 fixed requests x three agent conditions x two cache settings x three repetitions; 60 episodes per configuration. "
              "The 10 normal requests contribute 30 episodes per configuration. Each block contains all six configurations for the same request and repetition. "
              "A six-row balanced Latin square rotates order; every configuration occupies each position 10 times. Requests are sequential in one warmed server slot. "
              "All original Experiment 1 model settings, eight no-argument tools, four shared contracts, instructions, step limits and independent audit are reused. "
              "Model: Qwen3-4B-Instruct-2507 GGUF Q4_K_M; temperature 0; seed 20261027; maximum 384 output tokens/request and 12 loop steps. "
              "The common loop differs from Experiment 1 only in controller selection (loop_diff.patch). Native ACORN control_mode='mask' supplies admissible schemas "
              "and verifies every proposed call, including the singleton receipt, without fast-forward; control_mode='full' also schedules symbolic actions. "
              "ACORN's cache=False refers to its symbolic probe cache and is independent of the llama.cpp KV switch.")
    cache_method = ("The pinned llama.cpp commit is 19ff817fb25e9a1b838b1d7f9f4325f7bf9779c4. Server flags: --parallel 1 --cache-prompt --cache-reuse 0 "
                    "--cache-ram 0 --no-cache-idle-slots --slot-save-path <experiment2/slot_cache>. Each request sets cache_prompt=false/true, id_slot=0 and n_cache_reuse=0. "
                    "The separate RAM prompt store is disabled; the current slot retains exact-prefix KV between calls within an episode. "
                    "POST /slots/0?action=erase runs before every episode; its response and duration are recorded. Every measured first request was asserted to have cache_n=0. "
                    f"Preflight (reused, processed) counts were cache_off {probes['cache_off']} and cache_on {probes['cache_on']} for cold, repeated, extended and reset requests. "
                    "Six successful agent warmups, one per configuration, preceded timing. Preflight and warmups are excluded from the 360 episodes. "
                    "All 21 tests passed, including the original exhaustive 1,365-trace equivalence test and new mask-only and loop-preservation tests.")
    measurement = ("Input tokens are the complete logical prompt reported in usage.prompt_tokens. Actual prefill uses timings.prompt_n; reuse uses timings.cache_n. "
                   "Every request was checked for input_tokens = prompt_n + cache_n. Output tokens use completion_tokens. Prompt time is prompt_ms, generation time is predicted_ms. "
                   "Episode wall includes controller construction, routing, model HTTP calls, tools and finalization; it excludes slot erase, auditing and JSONL writes. "
                   "Other time is wall minus prompt and generation time, so it includes unpartitioned server/request work, transport and controller work; it is not a direct CPU profile. "
                   "Exposed schema means are weighted over actual model requests; symbolic actions make no model request and have zero exposed schemas. "
                   "Task success requires normal termination, successful verification, exactly one refund, receipt and independent procedural compliance. Empty traces can be compliant yet fail the task.")
    differences = (f"Across {len(diffs)} matched cache-off/cache-on episode pairs, assistant text/tool-call content changed in {cache_changes}, "
                   f"executed traces changed in {trace_changes}, and task success changed in {success_changes}. Random response and tool-call IDs were excluded from comparison. "
                   f"Across the three repetitions, {len(repeat_changed)} of {len(repeat_groups)} task/condition/cache cells had differing assistant content. "
                   "See results/cache_output_comparison.csv and results/output_differences.json for the exact changed outputs and request-level raw responses in episodes.jsonl. "
                   "Cache reuse can alter floating-point evaluation paths even under greedy decoding; changes are recorded rather than assumed absent. Failures: " + failure_text)
    limits = ("Small synthetic task and one quantized 4B model on one WSL GPU; tools are deterministic, essentially instantaneous and have no arguments. "
              "Three greedy repetitions characterize timing variation and are not 60 independent prompt samples. Error bars bootstrap prompt means across repetitions and are descriptive. "
              "GPU clocks and host background activity were not locked. Prompt schemas change with policy state; exact-prefix caching cannot reuse later unchanged spans after an earlier mismatch. "
              "The mask/full comparison also changes conversation history because symbolic tool observations enter as [auto] user messages, as in Experiment 1. "
              "ContrAgent feedback wording differs from ACORN feedback. Native controller initialization follows Experiment 1: ACORN reuses a compiled library while ContrAgent loads the small YAML per session. "
              "The original loop's finish handling is preserved: ContrAgent calls guard_finish; ACORN finalizes its native monitor. A mask-only text response while a receipt remains owed is not repaired by a hidden symbolic action and is scored as a violation. "
              "Matched-success results condition on outcomes in all six configurations for each task/repetition and can introduce selection bias. These results are not a claim about arbitrary procedures or model quality.")
    md = "# Experiment 2: masking, fast-forwarding and KV reuse\n\n"
    md += (f"Full ACORN had the lowest mean wall time with cache off and on. Masking alone reduced logical input, but with caching enabled it was "
           f"{100*(mm['wall_s_mean']/cc['wall_s_mean']-1):.1f}% slower than ContrAgent as changing tool lists limited exact-prefix reuse. "
           "Fast-forward removed one model call per completed normal workflow. Mask-only also exposed a finish-handling limitation: six episodes ended with an owed receipt.\n\n")
    md += method + "\n\n## All tasks\n\n" + results_table("all")
    md += "\n\nMeans are per episode unless noted. Violations are executed trace event counts; schemas/call is per model request. Input = prefill + reused before display rounding; unrounded values are in the CSV.\n\n## Normal requests\n\n" + results_table("normal")
    md += f"\n\n## Matched successful episodes (outcome-selected)\n\nAll six configurations succeeded in {len(matched)} of 60 task/repetition blocks. "
    md += "This subset uses the same selected blocks in every cell; it is outcome-selected, not a randomized comparison.\n\n" + results_table("matched_success")
    md += "\n\n## Answers\n\n" + "\n\n".join(answers)
    md += "\n\n## Time decomposition\n\n" + timing_table + "\n\n" + measurement
    md += "\n\n## Cache validation and implementation\n\n" + cache_method
    md += "\n\n## Output and outcome differences\n\n" + finish_findings + "\n\n" + differences
    md += "\n\n## Plots\n\n![Episode wall time](plots/wall_time.png)\n\n![Actual prefill and reused tokens](plots/prefill_and_reuse.png)\n\n![Time breakdown](plots/time_breakdown.png)"
    md += "\n\n## Limitations and next direction\n\n" + limits
    md += " Next, compare state-dependent tool exposure with a stable tool-schema prefix or fixed superset plus admissibility hints, retaining native verification; "
    md += "measure the token/cache trade-off at 8 versus 24 tools. The optional 24-tool extension was deferred to keep this experiment focused on the six required configurations."
    md += "\n\n## Reproduction and evidence\n\nSee README.md. All original Experiment 1 files were hashed before the run and verified unchanged afterwards. "
    md += "Raw JSONL retains every request/response and timing. Scalar exports are results/episode_metrics.csv and results/request_metrics.csv. "
    md += "Source inspection: [ACORN SDK](../../../../dependencies/sources/ACORN/docs/SDK.md), [native routing](../../../../dependencies/sources/ACORN/acorn/control.py), "
    md += "[benchmark adapter](../../../../dependencies/sources/ACORN/benchmarks/amazon_sopbench/customer_service.py), and [pinned server documentation](https://github.com/ggml-org/llama.cpp/blob/19ff817fb25e9a1b838b1d7f9f4325f7bf9779c4/tools/server/README.md).\n"
    (HERE / "report.md").write_text(md)

    meeting_table = md_table(["Agent", "KV", "Success", "Calls", "Wall s", "Prefill/reused", "Prompt ms"],
        [[c, k.removeprefix("cache_"), f"{get(c,k)['task_success_count']}/60", f"{get(c,k)['llm_calls_mean']:.2f}",
          f"{get(c,k)['wall_s_mean']:.3f}", f"{get(c,k)['prefill_tokens_mean']:.0f}/{get(c,k)['cache_tokens_mean']:.0f}", f"{get(c,k)['prompt_ms_mean']:.1f}"] for c,k in CONFIGS])
    meeting = "# Experiment 2: meeting brief\n\n**Question:** How much inference work does masking save versus fast-forwarding, and does exact-prefix KV reuse change the comparison?\n\n"
    meeting += "**Method:** Same local Qwen3-4B Q4_K_M, eight tools, policy, independent audit and 20 requests as Experiment 1. Three repetitions of all six configurations (360 episodes); native mask-only mode, one warm slot, rotated order, verified cache reset before every episode.\n\n" + meeting_table
    meeting += "\n\nAll values except success are means per episode. Prefill is actual processed tokens; reused tokens are separate from input volume.\n\n**Key findings**\n\n"
    offc, offm, offa = [get(c) for c in CONDITIONS]
    meeting += f"- Masking alone reduced input tokens by {reduction(offc,offm,'input_tokens_mean'):.1f}% and schemas per call from {offc['schema_count_mean']:.2f} to {offm['schema_count_mean']:.2f}; it was {reduction(offc,offm,'wall_s_mean'):.1f}% faster with cache off but {100*(mm['wall_s_mean']/cc['wall_s_mean']-1):.1f}% slower with cache on.\n"
    meeting += f"- Fast-forward saved {offm['llm_calls_total']-offa['llm_calls_total']} additional calls across 60 cache-off episodes ({offm['llm_calls_mean']-offa['llm_calls_mean']:.2f}/episode); mask-only executed zero symbolic actions.\n"
    meeting += f"- With caching on, reuse was {100*cc['cache_reuse_fraction']:.1f}% of logical input for ContrAgent, {100*mm['cache_reuse_fraction']:.1f}% for mask-only and {100*aa['cache_reuse_fraction']:.1f}% for full ACORN. Prompt processing time fell {reduction(offc,cc,'prompt_ms_mean'):.1f}%, {reduction(offm,mm,'prompt_ms_mean'):.1f}% and {reduction(offa,aa,'prompt_ms_mean'):.1f}%, respectively.\n"
    meeting += f"- Full ACORN's cache-on mean wall time was {aa['wall_s_mean']:.3f} s versus {cc['wall_s_mean']:.3f} s for ContrAgent ({reduction(cc,aa,'wall_s_mean'):.1f}% reduction); normal-only reduction {reduction(get('contragent','cache_on','normal'),get('acorn_full','cache_on','normal'),'wall_s_mean'):.1f}%. Cache setting changed assistant content in {cache_changes}/{len(diffs)} matched pairs and success in {success_changes}.\n"
    meeting += f"\n**Compliance:** executed violations per configuration: " + "; ".join(f"{c}/{k.removeprefix('cache_')} {get(c,k)['executed_violations']}" for c,k in CONFIGS) + ". "
    meeting += f"Mask-only terminated with an owed receipt in {len(missing_receipt)} episodes; it promised the action in text instead of calling the singleton tool. The original loop was preserved, so no hidden fast-forward repaired this. Compare normal and matched-success subsets for completed work.\n"
    meeting += f"\n**Limitations:** one synthetic workflow, one small quantized model, three greedy timing repetitions; uncontrolled GPU/background activity. All-task means include early failures. The matched-success subset ({len(matched)} blocks) is outcome-selected. Native feedback and symbolic history differ.\n\n"
    meeting += "**Next:** test stable schema prefixes versus changing masked schemas, then repeat at 24 tools.\n\n[Wall-time plot](plots/wall_time.png) · [Prefill/reuse plot](plots/prefill_and_reuse.png) · [Full report](report.md)\n"
    (HERE / "meeting.md").write_text(meeting)
    save(HERE / "results/analysis.json", {"measured_episodes": len(rows), "matched_success_blocks": len(matched), "summaries": summary,
                                          "cache_output_changed_pairs": cache_changes, "cache_trace_changed_pairs": trace_changes,
                                          "cache_success_changed_pairs": success_changes, "repetition_changed_cells": len(repeat_changed)})
    if os.environ.get("CS262A_ARCHIVE_ANALYSIS") != "1":
        for filename, expected in json.loads((HERE / "results/original_artifact_hashes.json").read_text()).items():
            assert hashlib.sha256((PARENT / filename).read_bytes()).hexdigest() == expected, filename
        save(HERE / "results/preservation_check.json", {"all_original_files_unchanged": True,
             "checked_files": len(json.loads((HERE / "results/original_artifact_hashes.json").read_text()))})
    print(results_table("all"))
    print("Matched-success blocks:", len(matched), "Cache-output differences:", cache_changes, "Success differences:", success_changes)


if __name__ == "__main__":
    main()
