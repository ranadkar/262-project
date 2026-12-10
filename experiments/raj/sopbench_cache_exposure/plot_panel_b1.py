"""Render Customer Service poster panel B1 from the saved cache-on results."""

import csv
from math import isclose
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent
DYNAMIC = "dynamic_mask"
APPENDED = "fixed_append_hint"
DYNAMIC_COLOR = "#5276a5"
APPENDED_COLOR = "#8464af"
INK = "#262626"

# The analysis uses server milliseconds for prefill and generation,
# and seconds for end-to-end episode wall time.
TIMINGS = (
    ("Prefill", "prompt_ms", "prompt_ms_mean", 1000),
    ("Generation", "generation_ms", "generation_ms_mean", 1000),
    ("Wall time\n(end to end)", "wall_s", "wall_s_mean", 1),
)


def load_values():
    with (ROOT / "results/summary.csv").open(newline="") as stream:
        summary = {
            row["strategy"]: row
            for row in csv.DictReader(stream)
            if (row["subset"], row["cache"]) == ("all", "cache_on")
        }
    dynamic, appended = summary[DYNAMIC], summary[APPENDED]
    with (ROOT / "results/paired_estimates.csv").open(newline="") as stream:
        pairs = {
            row["metric"]: row
            for row in csv.DictReader(stream)
            if (row["subset"], row["left"], row["right"]) == ("all", APPENDED, DYNAMIC)
        }

    seconds = []
    for _, metric, mean_column, divisor in TIMINGS:
        row = pairs[metric]
        difference = float(row["difference"])
        from_summary = float(appended[mean_column]) - float(dynamic[mean_column])
        if not (
            row["tasks"] == dynamic["tasks"] == appended["tasks"]
            and dynamic["episodes"] == appended["episodes"]
            and isclose(difference, from_summary, rel_tol=0, abs_tol=1e-9)
        ):
            raise ValueError(f"The paired result and cache-on summary disagree for {metric}")
        seconds.append(difference / divisor)
    return seconds, dynamic, appended


def plot():
    seconds, dynamic, appended = load_values()
    prefill, generation, wall = seconds
    plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": INK})
    fig, (timing, outcomes) = plt.subplots(
        1, 2, figsize=(7.2, 3.45), gridspec_kw={"width_ratios": (1.7, 1)}
    )
    fig.subplots_adjust(left=0.158, right=0.95, bottom=0.22, top=0.65, wspace=0.18)
    fig.text(
        0.05, 0.95,
        f"Higher KV reuse saved {-prefill * 1000:.0f} ms of prefill.\n"
        f"Episodes took {wall:.2f} s longer.",
        fontsize=15, weight="bold", va="top", linespacing=1.24,
    )
    fig.text(
        0.05, 0.747, "Fixed schemas with appended hints − dynamic masking  ·  KV cache on for both",
        fontsize=10, va="top",
    )
    fig.text(
        0.05, 0.045,
        f"SOP-Bench Customer Service  ·  {dynamic['tasks']} tasks × "
        f"{int(dynamic['episodes']) // int(dynamic['tasks'])} repetitions per policy",
        fontsize=8.8, va="bottom",
    )

    # A separate lane distinguishes end-to-end wall time from the server timers.
    positions = (2, 1.22, 0)
    timing.axhspan(-0.38, 0.39, color="#f3eff7", zorder=0)
    timing.axhline(0.59, color="#d4cddd", linewidth=0.8)
    timing.axvline(0, color="#595959", linewidth=1.1, zorder=2)
    for y, value, color in zip(positions, (prefill, generation, wall),
                               ("#5c6675", "#5c6675", APPENDED_COLOR), strict=True):
        timing.plot([0, value], [y, y], color=color, linewidth=5, solid_capstyle="butt")
        timing.plot(value, y, "o", color=color, markersize=4)
        label = f"{value:+.3f} s".replace("-", "−")
        timing.annotate(
            label, (value, y), xytext=(12, 8) if y == positions[0] else (5, 0),
            textcoords="offset points", ha="left", va="bottom" if y == positions[0] else "center",
            fontsize=10.5, weight="bold" if y == positions[-1] else "normal",
            color=color,
        )
    timing.set(
        xlim=(-0.25, 2.56), ylim=(-0.39, 2.48),
        xlabel="Seconds per attempted episode",
    )
    timing.set_yticks(positions, [label for label, *_ in TIMINGS])
    timing.get_yticklabels()[-1].set_weight("bold")
    timing.set_xticks([0, 0.5, 1, 1.5, 2], ["0", "0.5", "1.0", "1.5", "2.0"])
    timing.tick_params(axis="y", length=0)
    for side in ("left", "right", "top"):
        timing.spines[side].set_visible(False)
    timing.spines["bottom"].set_color("#757575")

    outcomes.set_axis_off()
    outcomes.plot([-0.038, -0.038], [0.02, 0.99], transform=outcomes.transAxes,
                  color="#d9d9d9", linewidth=0.9, clip_on=False)
    for y, name, left, right in (
        (0.68, "KV reuse",
         f"{float(dynamic['cache_reuse_fraction']):.1%}",
         f"{float(appended['cache_reuse_fraction']):.1%}"),
        (0.27, "Explicit completions",
         f"{dynamic['complete_count']}/{dynamic['episodes']}",
         f"{appended['complete_count']}/{appended['episodes']}"),
    ):
        outcomes.text(0.5, y, name, transform=outcomes.transAxes,
                      ha="center", va="center", fontsize=10)
        for x, value, color in ((0.21, left, DYNAMIC_COLOR), (0.77, right, APPENDED_COLOR)):
            outcomes.text(x, y - 0.16, value, transform=outcomes.transAxes,
                          ha="center", va="center", fontsize=15, weight="bold", color=color)
        outcomes.text(0.5, y - 0.16, "→", transform=outcomes.transAxes,
                      ha="center", va="center", fontsize=12)
    for x, label, color in (
        (0.21, "Dynamic\nmasking", DYNAMIC_COLOR),
        (0.77, "Fixed schemas\n+ appended hints", APPENDED_COLOR),
    ):
        outcomes.text(x, 0.98, label, transform=outcomes.transAxes,
                      ha="center", va="top", fontsize=9.5, weight="bold", color=color)

    fig.savefig(ROOT / "plots/panel_b1.png", dpi=300, facecolor="white")
    plt.close(fig)
    print("B1 cache-on paired differences (prefill, generation, wall):",
          ", ".join(f"{value:+.6f} s" for value in seconds))


if __name__ == "__main__":
    plot()
