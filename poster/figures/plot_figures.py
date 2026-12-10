"""Regenerate the standalone poster figures from saved benchmark artifacts."""

import argparse
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path
import runpy
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np


OUTPUT = Path(__file__).resolve().parent
ROOT = OUTPUT.parents[1]
REFUND = ROOT / "experiments/raj/cache_friendly_exposure"
CUSTOMER = ROOT / "experiments/raj/sopbench_cache_exposure/results"
TOOL_COUNT = ROOT / "experiments/khris/tool_count_scaling"
REUSE = ROOT / "experiments/khris/approximate_kv_reuse/results"
NAVY = "#17384c"
TEAL = "#087f82"
INK = "#20313b"
MUTED = "#506470"
GRID = "#d1dee3"
PALE = "#eef6f7"
WIDTH = 7.2


def load_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def load_jsonl(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def save(fig, name):
    for suffix, options in (
        ("pdf", {"metadata": {"CreationDate": None, "ModDate": None}}),
        ("png", {"dpi": 320}),
    ):
        path = OUTPUT / f"{name}.{suffix}"
        fig.savefig(path, facecolor="white", **options)
        print(path.relative_to(ROOT))
    plt.close(fig)


def heading(fig, title, subtitle):
    fig.text(0.05, 0.945, title, color=NAVY, fontsize=17, weight="bold", va="top")
    fig.text(0.05, 0.868, subtitle, color=MUTED, fontsize=10.5, va="top")


def flat_band(fig, left, bottom, width, height, color):
    fig.patches.append(Rectangle((left, bottom), width, height, transform=fig.transFigure,
                                 facecolor=color, edgecolor="none", zorder=-1))


def abbreviated_names(names, selected):
    shown = []
    for name in names:
        if name in selected:
            shown.append(name)
        elif not shown or shown[-1] != "…":
            shown.append("…")
    return ", ".join(shown)


def latest_hint(request):
    hints = [
        m["content"] for m in request["request"]["messages"]
        if m["role"] == "system" and m["content"].startswith("[Controller status #")
    ]
    header, text = hints[-1].split("] Currently admissible tools: ", 1)
    return header.rsplit("#", 1)[1], text.split(".", 1)[0].split(", ")


def exposure():
    saved = json.loads((REFUND / "results/prompt_comparison.json").read_text())
    arms = ("dynamic_mask", "cumulative_tools", "fixed_append_hint")
    trace = {arm: saved["examples"][arm] for arm in arms}
    order = ["verify_identity", "issue_refund", "send_receipt"]
    if any(trace[arm]["executed_tools"] != order for arm in arms):
        raise ValueError("The illustration requires the same executed refund workflow in all arms")
    requests = {arm: trace[arm]["requests"] for arm in arms}
    for index in range(3):
        allowed = requests["dynamic_mask"][index]["actual_admissible"]
        if any(requests[arm][index]["actual_admissible"] != allowed for arm in arms):
            raise ValueError("The compared request snapshots differ in underlying permissions")
    shown = {arm: [r["exposed_names"] for r in requests[arm][1:3]] for arm in arms}
    changing, cumulative, full = (shown[arm] for arm in arms)
    fixed_requests = requests["fixed_append_hint"]
    before_verification, before_refund, after_refund = fixed_requests[:3]
    old_hint, new_hint = (latest_hint(r) for r in (before_refund, after_refund))
    if (
        cumulative[1] != [*cumulative[0], "send_receipt"]
        or changing[1] != ["send_receipt"]
        or old_hint[1] != before_refund["actual_admissible"]
        or new_hint[1] != after_refund["actual_admissible"]
    ):
        raise ValueError("The recorded policy views no longer match the illustrated transition")
    if (
        full[0] != before_verification["exposed_names"]
        or full[1] != full[0]
        or "issue_refund" not in full[0]
        or "issue_refund" in before_verification["actual_admissible"]
        or "issue_refund" not in before_refund["actual_admissible"]
    ):
        raise ValueError("The refund name must stay visible while its permission changes")

    fig = plt.figure(figsize=(WIDTH, 4.65))
    heading(fig, "Tool exposure changes what the model sees",
            f"Refund trace {saved['task_id']} · Cache on · Abbreviated schema and hint excerpts")
    columns = (0.318, 0.652)
    for x, title, state in zip(
        columns, ("Before issue_refund", "After issue_refund"),
        ("Identity verified", "Receipt owed"), strict=True,
    ):
        fig.text(x, 0.788, title, fontsize=12, color=NAVY, weight="bold")
        fig.text(x, 0.743, state, fontsize=10.5, color=MUTED)

    rows = (
        ("Dynamic\nschemas", changing, (
            abbreviated_names(changing[0], {"issue_refund"}),
            abbreviated_names(changing[1], {"send_receipt"}),
        )),
        ("Cumulative\nschemas", cumulative, (
            abbreviated_names(cumulative[0], {"issue_refund"}),
            "+ " + cumulative[1][-1],
        )),
        ("Full schemas +\nappended hints", full, (
            f"#{old_hint[0]}: " + abbreviated_names(old_hint[1], {"issue_refund"}),
            f"#{new_hint[0]}: " + abbreviated_names(new_hint[1], {"send_receipt"}),
        )),
    )
    details = (
        ("shown", "shown"),
        ("shown", "shown · earlier schemas kept"),
        (f"shown · hint #{old_hint[0]}", f"shown · hint #{new_hint[0]} appended"),
    )
    for i, (label, (before, after), (left, right)) in enumerate(rows):
        y = 0.715 - i * 0.138
        flat_band(fig, 0.045, y - 0.125, 0.91, 0.126, PALE if i % 2 == 0 else "#f7f9fa")
        fig.text(0.062, y - 0.028, label, color=NAVY, va="top", weight="bold", fontsize=11.5)
        for x, names, excerpt, detail in zip(
            columns, (before, after), (left, right), details[i], strict=True
        ):
            fig.text(x, y - 0.025, f"{len(names)} {detail}", color=MUTED, va="top", fontsize=9.8)
            fig.text(x, y - 0.077, excerpt, color=TEAL if x == columns[1] and i == 0 else INK,
                     va="top", fontsize=10.5, family="DejaVu Sans Mono")

    flat_band(fig, 0.045, 0.045, 0.91, 0.237, "#e8f3f4")
    fig.text(0.065, 0.252, "Decode-time name mask · illustration", color=NAVY,
             va="top", fontsize=12, weight="bold")
    fig.text(0.065, 0.201, "The full schema stays visible. The mask restricts the name the model can emit.",
             va="top", fontsize=10.1)
    for x, title, state, color in (
        (0.065, "Before verify_identity", "Blocked", NAVY),
        (0.535, "After verify_identity", "Allowed", TEAL),
    ):
        fig.text(x, 0.143, title, color=MUTED, va="top", fontsize=10.5)
        fig.text(x, 0.097, "issue_refund", family="DejaVu Sans Mono", va="top", fontsize=11)
        fig.text(x + 0.205, 0.097, state, color=color, va="top", fontsize=11, weight="bold")
    save(fig, "tool_exposure_example")


def interaction_values():
    files = {
        "a": REUSE / "phaseA_episodes.jsonl.gz",
        "b": TOOL_COUNT / "results/cells/4b_STEP_M_native_na_mps.jsonl.gz",
        "c": TOOL_COUNT / "results/cells/4b_FULLINV_native_far_mps.jsonl.gz",
        "d": REUSE / "phaseC_STABLE.jsonl",
    }
    saved = json.loads((TOOL_COUNT / "results/summary.json").read_text())
    q1 = saved["q1"]["4b"]
    data = {}
    for arm, path in files.items():
        rows = load_jsonl(path)
        by_task = {(r["domain"], r["key"]): r["ok"] for r in rows}
        cell = saved["cells"][q1["cells"][arm]]
        if (
            len(by_task) != len(rows) or len(by_task) != cell["n"]
            or sum(by_task.values()) != cell["ok"] or cell["device"] != "mps"
        ):
            raise ValueError(f"Unexpected Mac factorial cell {q1['cells'][arm]}")
        data[arm] = by_task
    n = len(data["a"])
    if n != 60 or any(arm.keys() != data["a"].keys() for arm in data.values()):
        raise ValueError("The four conditions must use the same 60 tasks")
    analysis = runpy.run_path(str(TOOL_COUNT / "scripts/analysis.py"))
    effect = analysis["decompose"](*(data[arm] for arm in "abcd"),
                                   B=saved["bootstrap"]["B"], seed=saved["bootstrap"]["seed"])["X"]
    if effect["n"] != q1["X"]["n"] or not np.allclose(
        [effect[k] for k in ("est", "lo", "hi")], [q1["X"][k] for k in ("est", "lo", "hi")],
        rtol=0, atol=1e-12,
    ):
        raise ValueError("The paired interaction differs from the saved analysis")
    counts = [sum(data[arm].values()) for arm in "abcd"]
    print(f"Mac factorial ok counts: {counts}, n={n}; paired interaction {effect}")
    return counts, effect


def interaction():
    counts, effect = interaction_values()
    fig, ax = plt.subplots(figsize=(WIDTH, 4.05))
    fig.subplots_adjust(left=0.15, right=0.947, top=0.80, bottom=0.255)
    heading(fig, "Name masking helped with full schemas",
            "Qwen3-4B · Mac (MPS) · native catalogs · same 60 Amazon SOP-Bench tasks")
    for values, offsets, label, color, marker in (
        (counts[:2], (10, -11), "Changing schemas", NAVY, "o"),
        (counts[2:], (-11, 10), "Full schemas", TEAL, "s"),
    ):
        ax.plot([0, 1], values, color=color, marker=marker, markersize=7, linewidth=2.8)
        for x, (y, offset) in enumerate(zip(values, offsets, strict=True)):
            ax.annotate(str(y), (x, y), xytext=(0, offset), textcoords="offset points",
                        ha="center", va="top" if offset < 0 else "bottom",
                        color=color, fontsize=12, weight="bold")
        ax.text(1.10, values[-1], label, va="center", color=color, fontsize=11, weight="bold")
    ax.set_xticks([0, 1], ["Off", "On"])
    ax.set_yticks([0, 15, 30, 45, 60])
    ax.set(xlim=(-0.16, 1.54), ylim=(0, 69), xlabel="Decode-time name mask",
           ylabel="Report-step task success\n(tasks out of 60)")
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    fig.text(
        0.05, 0.075,
        f"Paired interaction: {100 * effect['est']:+.1f} percentage points "
        f"(95% CI {100 * effect['lo']:+.1f} to {100 * effect['hi']:+.1f}).",
        fontsize=10.5, color=NAVY, weight="bold",
    )
    save(fig, "name_mask_interaction")


def customer_service_values():
    arms = ("dynamic_mask", "fixed_append_hint")
    timings = defaultdict(dict)
    for row in load_csv(CUSTOMER / "episode_metrics.csv"):
        if (row["phase"], row["cache"]) != ("primary", "cache_on") or row["strategy"] not in arms:
            continue
        key = (row["task_id"], row["strategy"])
        repetition = int(row["repetition"])
        if repetition in timings[key]:
            raise ValueError(f"Duplicate repetition for {key}")
        timings[key][repetition] = float(row["wall_s"])
    task_ids = sorted({task for task, _ in timings})
    if len(task_ids) != 30 or any(
        timings[task, arm].keys() != {0, 1} for task in task_ids for arm in arms
    ):
        raise ValueError("Expected two cache-on repetitions per arm for all 30 tasks")
    estimates = np.array([
        mean(timings[task, arms[1]].values()) - mean(timings[task, arms[0]].values())
        for task in task_ids
    ])
    avg = float(estimates.mean())
    # The archived Customer Service analysis resamples lexical task order.
    draws = np.random.default_rng(20261110).integers(0, len(estimates), (10000, len(estimates)))
    low, high = np.quantile(estimates[draws].mean(axis=1), [0.025, 0.975])
    saved = next(r for r in load_csv(CUSTOMER / "paired_estimates.csv")
                 if (r["subset"], r["left"], r["right"], r["metric"])
                 == ("all", arms[1], arms[0], "wall_s"))
    if int(saved["tasks"]) != len(estimates) or not np.allclose(
        [avg, low, high], [float(saved[k]) for k in ("difference", "ci_low", "ci_high")],
        atol=1e-10, rtol=0,
    ):
        raise ValueError("The paired mean or interval differs from the saved analysis")
    faster, slower, tied = (int(np.sum(mask)) for mask in (estimates < 0, estimates > 0, estimates == 0))
    print(f"Customer Service delta {avg:+.6f} s [{low:+.6f}, {high:+.6f}]; "
          f"{slower} slower, {faster} faster, {tied} tied")
    return estimates, avg, low, high, faster, slower, tied


def customer_service():
    estimates, avg, low, high, faster, slower, tied = customer_service_values()
    fig, ax = plt.subplots(figsize=(WIDTH, 4.35))
    fig.subplots_adjust(left=0.14, right=0.95, bottom=0.255, top=0.75)
    heading(fig, "Where Customer Service got slower",
            "Fixed schemas + appended hints − dynamic masking · cache on for both")
    ordered = np.sort(estimates)
    ranks = np.arange(1, len(ordered) + 1)
    for select, color in ((ordered < 0, TEAL), (ordered > 0, NAVY), (ordered == 0, MUTED)):
        ax.hlines(ranks[select], 0, ordered[select], color=color, alpha=0.27, linewidth=1.3)
        ax.scatter(ordered[select], ranks[select], color=color, s=24, zorder=4)
    ax.axvline(0, color=INK, linewidth=1.1, zorder=3)
    ax.axvline(avg, color=MUTED, linewidth=1.35, linestyle="--", zorder=3)
    ax.set(xlim=(-4.4, 16), ylim=(0, 31.4),
           xlabel="Wall-time difference (s per attempted episode)", ylabel="Tasks, sorted by difference")
    ax.set_yticks([1, 10, 20, 30])
    ax.set_xticks([-4, 0, 4, 8, 12, 16])
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    for x, label, align, color in (
        (-0.28, "← Fixed + hints faster", "right", TEAL),
        (0.28, "Dynamic masking faster →", "left", NAVY),
    ):
        ax.text(x, 1.04, label, transform=ax.get_xaxis_transform(),
                ha=align, va="bottom", fontsize=10.4, weight="bold", color=color)
    fig.text(
        0.05, 0.092,
        f"Dashed line: mean {avg:+.3f} s (95% paired CI {low:+.3f} to {high:+.3f} s)",
        fontsize=10.5, weight="bold", color=NAVY,
    )
    fig.text(0.05, 0.045, f"Fixed + hints: {slower} slower · {faster} faster · {tied} tied",
             fontsize=10.5, color=MUTED)
    save(fig, "customer_service_task_differences")


def main():
    figures = {"exposure": exposure, "interaction": interaction, "customer-service": customer_service}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("figure", nargs="?", choices=("all", *figures), default="all")
    args = parser.parse_args()
    plt.rcParams.update({
        "font.size": 11, "text.color": INK, "axes.labelcolor": INK,
        "axes.spines.top": False, "axes.spines.right": False,
        "pdf.fonttype": 42, "axes.unicode_minus": True,
    })
    if args.figure == "all":
        for make_figure in figures.values():
            make_figure()
    else:
        figures[args.figure]()


if __name__ == "__main__":
    main()
