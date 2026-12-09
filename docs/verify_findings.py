"""Recompute the headline aggregates from saved episode measurements."""

import csv
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean


ROOT = Path(__file__).resolve().parents[1]
RAJ = ROOT / "experiments/raj"
SPECULATION = ROOT / "related/raj/contract_guided_speculation/results"
MEANS = ("wall_s", "llm_calls", "input_tokens", "output_tokens", "prefill_tokens", "cache_tokens")


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def number(value):
    if value in (True, "True"):
        return 1
    if value in (False, "False"):
        return 0
    return float(value)


def compare(label, episodes, summaries, dimensions, counts):
    print(f"\n{label}")
    groups = defaultdict(list)
    for episode in episodes:
        groups[tuple(episode[key] for key in dimensions)].append(episode)
    summary_groups = {tuple(row[key] for key in dimensions): row for row in summaries}
    assert groups.keys() == summary_groups.keys(), label
    for condition, summary in summary_groups.items():
        group = groups[condition]
        repeats = Counter(row["task_id"] for row in group)
        assert len(set(repeats.values())) == 1, (label, condition, repeats)
        assert len(group) == int(summary["episodes"]), (label, condition)
        checks = {output: sum(number(row[field]) for row in group)
                  for field, output in counts.items()}
        checks.update({f"{field}_mean": mean(number(row[field]) for row in group)
                       for field in MEANS if field in group[0] and f"{field}_mean" in summary})
        for field in ("tasks", "unique_tasks"):
            if field in summary:
                checks[field] = len(repeats)
        for metric, value in checks.items():
            assert math.isclose(value, float(summary[metric]), abs_tol=1e-10), (
                label, condition, metric, value, summary[metric])
        per_task = next(iter(repeats.values()))
        result = ", ".join(f"{key}={value:.6g}" for key, value in checks.items())
        print(f"  {' / '.join(condition)} ({len(repeats)} tasks × {per_task}): {result}")


def subset(path, name):
    return [row for row in read_csv(path) if row["subset"] == name]


def main():
    refund = RAJ / "refund_benchmark"
    refund_episodes = read_csv(refund / "results/episode_metrics.csv")
    refund_summary = read_csv(refund / "summary.csv")
    for name in ("all", "normal"):
        compare(f"Refund controllers, {name}",
                [row for row in refund_episodes if name == "all" or row["group"] == name],
                [row for row in refund_summary if row["group"] == name], ("condition",),
                {"task_success": "task_success", "procedural_compliance": "compliant",
                 "executed_violation_events": "executed_violations"})

    kv = refund / "experiment2/results"
    episodes = read_csv(kv / "episode_metrics.csv")
    for name in ("all", "normal"):
        compare(f"Refund KV and mask-only, {name}",
                [row for row in episodes if name == "all" or row["group"] == name],
                subset(kv / "summary.csv", name), ("condition", "cache"),
                {"task_success": "task_success_count", "procedural_compliance": "compliant_count",
                 "executed_violation_events": "executed_violations"})

    exposure = RAJ / "cache_friendly_exposure/results"
    exposure_counts = {"task_success": "success_count", "procedural_compliance": "compliant_count",
                       "forbidden_tool_proposals": "forbidden_tool_proposals_total"}
    for prefix in ("", "extension_"):
        episodes = read_csv(exposure / f"{prefix}episode_metrics.csv")
        for name in ("all", "normal"):
            compare(f"Refund exposure, {'24' if prefix else '8'} tools, {name}",
                    [row for row in episodes if name == "all" or row["group"] == name],
                    subset(exposure / f"{prefix}summary.csv", name), ("strategy", "cache"), exposure_counts)

    service = RAJ / "sopbench_cache_exposure/results"
    service_counts = {"official_success": "official_success_count", "workflow_complete": "complete_count",
                      "correct_completed_compliant": "correct_completed_compliant_count",
                      "procedural_compliance": "compliant_count",
                      "executed_prohibited_calls": "executed_prohibited_total"}
    control = read_csv(service / "control_episode_metrics.csv")
    control_tasks = {row["task_id"] for row in control}
    primary = read_csv(service / "episode_metrics.csv")
    compare("Customer Service primary", primary, subset(service / "summary.csv", "all"),
            ("strategy", "cache"), service_counts)
    compare("Customer Service cache disabled", control, subset(service / "control_summary.csv", "all_control"),
            ("strategy", "cache"), service_counts)
    compare("Customer Service matched cache enabled", [row for row in primary if row["task_id"] in control_tasks],
            subset(service / "matched_cached_control_summary.csv", "all_control"),
            ("strategy", "cache"), service_counts)

    adaptive = RAJ / "adaptive_tool_exposure/results"
    episodes = read_csv(adaptive / "episode_metrics.csv")
    for table_subset, cache in (("all", "cache_on"), ("cache_off_control", "cache_off")):
        compare(f"Know Your Business adaptive, {cache}", [row for row in episodes if row["cache"] == cache],
                subset(adaptive / "summary.csv", table_subset), ("strategy",),
                {"official_success": "official_success_count", "workflow_complete": "workflow_complete_count",
                 "workflow_success": "workflow_success_count", "procedural_compliance": "procedural_compliance_count",
                 "executed_policy_violations": "executed_policy_violations"})

    ablation = RAJ / "adaptive_ablation/results"
    ablation_counts = {"official_success": "official_successes", "workflow_success": "correct_compliant_completions",
                       "workflow_complete": "workflow_completions", "procedural_compliance": "safety_clean"}
    episodes = read_csv(ablation / "episode_metrics.csv")
    compare("Know Your Business schedule ablation", [row for row in episodes if row["phase"] == "primary"],
            subset(ablation / "summary.csv", "all"), ("strategy",), ablation_counts)
    followup = [row for row in episodes if row["phase"] in ("variation_followup", "variation_balance")]
    compare("Know Your Business divergent-task follow-up", followup,
            subset(ablation / "summary.csv", "screen_divergence_followup"), ("strategy",), ablation_counts)
    pairs = [row for row in read_csv(ablation / "behavioral_equivalence.csv")
             if (row["strategy_a"], row["strategy_b"]) == ("contract_adaptive", "turn_schedule")]
    assert len(pairs) == 120
    assert all(row[key] == "True" for row in pairs
               for key in ("requests_equal", "schemas_equal", "modes_equal", "trace_equal"))
    print("  Contract adaptive and turn schedule match on all 120 primary request and trace pairs.")

    episodes = read_csv(SPECULATION / "episode_metrics.csv")
    compare("Speculation pilot and extension", episodes, read_csv(SPECULATION / "summary.csv"),
            ("workflow", "read_latency_ms", "condition"),
            {"task_success": "success_count", "procedural_compliance": "compliant_count",
             "issued_policy_violations": "issued_violations_total",
             "committed_policy_violations": "committed_violations_total"})
    assert len(episodes) == 480 and all(row["behavior_preserved"] == "True" for row in episodes)
    assert not any(number(row["physical_read_calls"]) for row in episodes if row["workflow"] == "original")


if __name__ == "__main__":
    main()
