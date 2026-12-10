"""Build the draft figures from the saved speculation runs without inference."""

import argparse
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
PLOTS = ROOT / "plots"
TRACE_TASK = "lookup_06"
TRACE_LATENCY = 100
TRACE_REPETITION = 0
ARMS = {
    "naive": ("Naive", "#bf8f42", "D"),
    "contract_guided": ("Contract-guided", "#609a78", "o"),
    "result_aware_parallel": ("Result-aware control", "#b46469", "s"),
    "oracle": ("Oracle", "#8464af", "^"),
}
TOOL_COLOR = "#5276a5"
INK = "#262626"
HTTP_COLOR = "#767676"
HTTP_FILL = "#eeeeee"


def matching_trace():
    """Read the original physical and logical records for one matched pair."""
    pair = {}
    with gzip.open(RESULTS / "episodes.jsonl.gz", "rt") as stream:
        for line in stream:
            row = json.loads(line)
            if (
                row["workflow"] == "extended"
                and row["task_id"] == TRACE_TASK
                and row["read_latency_ms"] == TRACE_LATENCY
                and row["repetition"] == TRACE_REPETITION
                and row["condition"] in ("sequential", "contract_guided")
            ):
                pair[row["condition"]] = row
    sequential, guided = (pair[arm] for arm in ("sequential", "contract_guided"))
    if sequential["executed_trace"] != guided["executed_trace"] or guided["wasted_calls"]:
        raise ValueError("Expected matched tool traces with no discarded prefetches")
    return sequential, guided


def request_windows(episode):
    """Place measured HTTP durations between observed tool events.

    Request start, response arrival, and logical commit were not timestamped.
    For a hit that is already ready when needed, bound reuse between the
    speculative issue plus its HTTP duration and the next tool issue. If the
    next tool is ordinary, its own HTTP request also precedes its issue.
    """
    calls = episode["physical_trace"]
    requests = episode["model_requests"]
    windows = []
    for index, call in enumerate(calls):
        request = call["request_index"]
        if request == 0:
            continue  # The figure starts at the first tool.
        duration = requests[request]["http_wall_s"]
        end = call["issued_at"]
        if call["speculative"]:
            spec = episode["speculations"][request]
            attempt = next(a for a in episode["attempts"] if a["request_index"] == request)
            following = calls[index + 1]
            if not spec["hit"] or not attempt["reused"] or spec["join_wait_s"] >= 0.001:
                raise ValueError("The illustrated prefetch must have been ready before reuse")
            if following["request_index"] != request + 1:
                raise ValueError("The illustrated requests must issue tools in consecutive turns")
            earliest = max(call["issued_at"] + duration, call["completed_at"])
            latest = following["issued_at"]
            if not following["speculative"]:
                latest -= requests[request + 1]["http_wall_s"]
            if latest < earliest:
                raise ValueError("Recorded tool and HTTP timings do not bound a reuse window")
            end = (earliest + latest) / 2
        windows.append((end - duration, end, call["speculative"]))
    return windows


def save(fig, name):
    PLOTS.mkdir(exist_ok=True)
    path = PLOTS / name
    fig.savefig(path, dpi=260, facecolor="white")
    plt.close(fig)
    print(path.relative_to(ROOT))


def plot_timeline():
    sequential, guided = matching_trace()
    tool_names = [call["tool"] for call in sequential["physical_trace"]]
    if [call["tool"] for call in guided["physical_trace"]] != tool_names:
        raise ValueError("Expected the same tools in physical issue order")

    fig, ax = plt.subplots(figsize=(7.2, 3.45))
    fig.subplots_adjust(left=0.20, right=0.975, bottom=0.315, top=0.735)
    labels = [f"{number}  {name}" for number, name in enumerate(tool_names, 1)]
    figure_top = (
        f"Trace-aligned schematic · {TRACE_TASK} · {TRACE_LATENCY} ms reads",
        "     ".join(labels[:3]),
        "     ".join(labels[3:]),
    )
    for height, label in zip((0.94, 0.865, 0.805), figure_top, strict=True):
        fig.text(0.5, height, label, ha="center", color=INK, fontsize=10.5)

    for y, episode in ((1, sequential), (0, guided)):
        calls = episode["physical_trace"]
        origin = calls[0]["started_at"]
        for start, end, reused in request_windows(episode):
            ax.barh(
                y - 0.18, end - start, left=start - origin, height=0.15,
                facecolor=HTTP_FILL, edgecolor=HTTP_COLOR, linewidth=0.7, hatch="///",
            )
            if reused:
                ax.plot(end - origin, y - 0.18, "D", color=INK, markersize=4.3)
        for number, call in enumerate(calls, 1):
            start, ready = (call[key] - origin for key in ("started_at", "completed_at"))
            speculative = call["speculative"]
            ax.barh(
                y + 0.12, ready - start, left=start, height=0.22,
                color=ARMS["contract_guided"][1] if speculative else TOOL_COLOR,
            )
            ax.text((start + ready) / 2, y + 0.12, str(number),
                    ha="center", va="center", color="white", weight="bold", fontsize=9)
            if speculative:
                record = episode["speculations"][call["request_index"]]
                if not any(c["tool"] == call["tool"] and c["allowed"]
                           for c in record["details"]["filtered"]):
                    raise ValueError("Expected a recorded contract decision allowing the prefetch")
                ax.plot(call["issued_at"] - origin, y + 0.30, "v", color=INK, markersize=4.8)
                ax.plot(ready, y + 0.12, "o", markerfacecolor="white",
                        markeredgecolor=INK, markersize=4.6)

    ax.set_yticks([0, 1], ["Contract-guided", "Sequential"])
    ax.tick_params(axis="y", length=0)
    ax.set(xlim=(-0.012, 1.26), ylim=(-0.37, 1.43), xlabel="Seconds since verify_identity started")
    ax.set_xticks(np.arange(0, 1.21, 0.2))
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#dddddd", linewidth=0.7)
    ax.spines["left"].set_visible(False)

    handles = [
        Patch(color=TOOL_COLOR, label="Ordinary tool"),
        Patch(color=ARMS["contract_guided"][1], label="Speculative read"),
        Patch(facecolor=HTTP_FILL, edgecolor=HTTP_COLOR, hatch="///", label="HTTP window (estimated)"),
        Line2D([], [], marker="v", color=INK, linestyle="none", label="Contract approves read"),
        Line2D([], [], marker="o", color=INK, markerfacecolor="white",
               linestyle="none", label="Result ready"),
        Line2D([], [], marker="D", color=INK, linestyle="none", label="Result used (estimated)"),
    ]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.53, 0.012), ncol=3,
               frameon=False, fontsize=9, handlelength=1.5, columnspacing=1.4)
    save(fig, "execution_timeline.png")


def paired_savings():
    cells = defaultdict(dict)
    with (RESULTS / "episode_metrics.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            if row["workflow"] != "extended":
                continue
            key = (float(row["read_latency_ms"]), row["task_id"], int(row["repetition"]))
            if row["condition"] in cells[key]:
                raise ValueError(f"Duplicate episode for {key} and {row['condition']}")
            cells[key][row["condition"]] = float(row["wall_s"])

    differences = defaultdict(lambda: defaultdict(list))
    for (latency, task, _), values in cells.items():
        if values.keys() != {"sequential", *ARMS}:
            raise ValueError(f"Incomplete matched conditions at {latency:g} ms for {task}")
        for arm in ARMS:
            differences[latency, arm][task].append(values["sequential"] - values[arm])

    with (RESULTS / "paired_estimates.csv").open(newline="") as stream:
        reference = {
            (float(row["read_latency_ms"]), row["left"]): row for row in csv.DictReader(stream)
            if (row["workflow"], row["subset"], row["right"], row["metric"])
            == ("extended", "all", "sequential", "wall_s")
        }

    points = {}
    for key, tasks in differences.items():
        task_means = np.array([mean(tasks[task]) for task in sorted(tasks)])
        # Match the original analysis's 10,000 paired percentile resamples.
        rng = np.random.default_rng(20261117)
        draws = rng.integers(0, len(task_means), (10000, len(task_means)))
        low, high = np.quantile(task_means[draws].mean(axis=1), [0.025, 0.975])
        points[key] = (float(task_means.mean()), float(low), float(high))
        row = reference[key]  # Saved table uses arm minus sequential, the opposite sign.
        expected = tuple(-float(row[field]) for field in ("difference", "ci_high", "ci_low"))
        if len(task_means) != int(row["tasks"]) or not np.allclose(
            points[key], expected, rtol=0, atol=1e-10
        ):
            raise ValueError(f"Paired result disagrees with the saved analysis for {key}")
    return points


def plot_savings():
    points = paired_savings()
    latencies = sorted({latency for latency, _ in points})
    positions = np.arange(len(latencies))
    fig, ax = plt.subplots(figsize=(6.65, 3.75))
    fig.subplots_adjust(left=0.13, right=0.98, bottom=0.19, top=0.79)
    for (arm, (label, color, marker)), offset in zip(
        ARMS.items(), (-0.22, -0.075, 0.075, 0.22), strict=True
    ):
        y, lower, upper = np.array([points[latency, arm] for latency in latencies]).T
        ax.errorbar(
            positions + offset, y, yerr=[y - lower, upper - y], label=label,
            color=color, marker=marker, markeredgecolor=INK, markeredgewidth=0.6,
            linestyle="none", markersize=6, elinewidth=1.5, capsize=3.4,
        )
        mid, low, high = points[500.0, arm]
        print(f"500 ms {label}: {mid:+.6f} s [{low:+.6f}, {high:+.6f}]")
    ax.axhline(0, color="#666666", linewidth=0.9)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#dddddd", linewidth=0.7)
    ax.set_xticks(positions, [f"{latency:,.0f}" for latency in latencies])
    ax.set(xlim=(-0.5, len(latencies) - 0.5),
           xlabel="Configured read latency (ms)", ylabel="Seconds saved per episode")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.03), ncol=2, frameon=False,
              fontsize=10, columnspacing=1.7, handletextpad=0.6)
    save(fig, "paired_latency_savings.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("figure", choices=("timeline", "savings"))
    args = parser.parse_args()
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    if args.figure == "timeline":
        plot_timeline()
    else:
        plot_savings()


if __name__ == "__main__":
    main()
