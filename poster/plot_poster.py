"""Regenerate the three vector plots at their placed widths on the Typst poster."""

from collections import defaultdict
from pathlib import Path
from statistics import median

from figures.plot_figures import (
    INK,
    MUTED,
    NAVY,
    ROOT,
    TEAL,
    customer_service_values,
    interaction_values,
    load_csv,
)
import matplotlib.pyplot as plt
import numpy as np


POSTER = Path(__file__).resolve().parent
CHECKER = ROOT / "experiments/khris/checker_scaling/results/analysis/csv/T.csv"


def save(fig, name):
    path = POSTER / "graphics" / f"{name}.svg"
    path.parent.mkdir(exist_ok=True)
    fig.savefig(path, metadata={"Date": None})
    plt.close(fig)
    print(path.relative_to(ROOT))


def checker():
    series = (
        ("CA_L", "ContrAgent LiveEnforcer", NAVY, "D", "-"),
        ("CA_G", "ContrAgent warm core", TEAL, "s", "-"),
        ("AC_LTL", "ACORN, LTL formulas", MUTED, "^", "--"),
        ("AC", "ACORN, native rules", NAVY, "o", ":"),
    )
    selected = {variant for variant, *_ in series}
    timings = defaultdict(dict)
    for row in load_csv(CHECKER):
        if (row["K"], row["N"], row["op"]) != ("16", "32", "verify") or row["variant"] not in selected:
            continue
        prior_calls = int(row["T"])
        if prior_calls == 0:
            continue
        seed = int(row["seed"])
        by_seed = timings[row["variant"], prior_calls]
        if seed in by_seed or int(row["n"]) != 30:
            raise ValueError(f"Unexpected checker samples: {row['variant']} T={prior_calls} seed={seed}")
        by_seed[seed] = float(row["median_ms"])

    fig, ax = plt.subplots(figsize=(10.8, 6.45))
    fig.subplots_adjust(left=0.15, right=0.91, bottom=0.20, top=0.97)
    length = [2 ** i for i in range(9)]
    for variant, label, color, marker, style in series:
        if any(timings[variant, n].keys() != {1, 2, 3} for n in length):
            raise ValueError(f"Expected three checker seeds at every trace length for {variant}")
        time = [median(timings[variant, n].values()) for n in length]
        ax.plot(length, time, label=label, color=color, marker=marker, linestyle=style)
        print(f"T=256, {label}: {time[-1]:.6f} ms")
    ax.set(xscale="log", yscale="log", xlim=(0.88, 310), ylim=(0.055, 160),
           xlabel="Prior tool calls (log scale)", ylabel="Time per check (ms, log scale)")
    ax.set_xticks([1, 4, 16, 64, 256], ["1", "4", "16", "64", "256"])
    ax.set_yticks([0.1, 1, 10, 100], ["0.1", "1", "10", "100"])
    ax.minorticks_off()
    ax.grid(axis="y")
    ax.legend(loc="upper left", borderaxespad=0.30, labelspacing=0.27, handlelength=1.6,
              frameon=True, facecolor="white", edgecolor="none", framealpha=1)
    save(fig, "checker")


def name_mask():
    counts, _ = interaction_values()
    fig, ax = plt.subplots(figsize=(11.2, 7.3))
    fig.subplots_adjust(left=0.15, right=0.99, bottom=0.17, top=0.96)
    for values, offsets, label, color, marker in (
        (counts[:2], (10, -11), "Changing\nschemas", NAVY, "o"),
        (counts[2:], (-11, 10), "Full\nschemas", TEAL, "s"),
    ):
        ax.plot([0, 1], values, color=color, marker=marker, markersize=11, linewidth=3.4)
        for x, (y, offset) in enumerate(zip(values, offsets, strict=True)):
            ax.annotate(
                str(y), (x, y), xytext=(0, offset), textcoords="offset points",
                ha="center", va="top" if offset < 0 else "bottom",
                color=color, fontsize=26, weight="bold",
            )
        ax.annotate(
            label, (1, values[-1]), xytext=(34, 0), textcoords="offset points",
            va="center", color=color, fontsize=25, weight="bold",
        )
    ax.set(xlim=(-0.11, 1.48), ylim=(0, 68),
           xlabel="Decode-time name mask", ylabel="Graded report-step success\n(tasks out of 60)")
    ax.set_xticks([0, 1], ["Off", "On"])
    ax.set_yticks([0, 15, 30, 45, 60])
    ax.grid(axis="y")
    save(fig, "name-mask")


def customer_service():
    estimates, avg, *_ = customer_service_values()
    ordered = np.sort(estimates)
    ranks = np.arange(1, len(ordered) + 1)

    fig, ax = plt.subplots(figsize=(14.5, 7.45))
    fig.subplots_adjust(left=0.115, right=0.98, bottom=0.17, top=0.91)
    for select, color in ((ordered < 0, TEAL), (ordered > 0, NAVY), (ordered == 0, MUTED)):
        ax.hlines(ranks[select], 0, ordered[select], color=color, alpha=0.29, linewidth=1.6)
        ax.scatter(ordered[select], ranks[select], color=color, s=65, zorder=4)
    ax.axvline(0, color=INK, linewidth=1.6, zorder=3)
    ax.axvline(avg, color=MUTED, linewidth=1.65, linestyle="--", zorder=3)
    ax.text(avg + 0.23, 2.6, "Mean", color=MUTED, va="bottom", fontsize=22)
    ax.set(xlim=(-5.1, 16), ylim=(0, 31.3),
           xlabel="Wall-time difference (s per attempted episode)", ylabel="Tasks, sorted by difference")
    ax.set_yticks([1, 10, 20, 30])
    ax.set_xticks([-4, 0, 4, 8, 12, 16])
    ax.grid(axis="x")
    for x, label, align, color in (
        (-0.28, "Fixed + hints faster", "right", TEAL),
        (0.28, "Dynamic masking faster", "left", NAVY),
    ):
        ax.text(x, 1.028, label, transform=ax.get_xaxis_transform(),
                ha=align, va="bottom", fontsize=23, weight="bold", color=color)
    save(fig, "customer-service")


def main():
    with plt.style.context(POSTER / "poster.mplstyle"):
        checker()
        name_mask()
        customer_service()


if __name__ == "__main__":
    main()
