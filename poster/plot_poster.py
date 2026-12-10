"""Regenerate the three vector plots at their placed widths on the Typst poster."""

from collections import defaultdict
from io import StringIO
from pathlib import Path
from statistics import median

from figures.plot_figures import (
    ROOT,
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
    with StringIO() as svg:
        fig.savefig(svg, format="svg", metadata={"Date": None})
        path.write_text("".join(line.rstrip() + "\n" for line in svg.getvalue().splitlines()),
                        encoding="utf-8")
    plt.close(fig)
    print(path.relative_to(ROOT))


def checker():
    series = (
        ("CA_L", "ContrAgent full-trace probe", "D", "-"),
        ("CA_G", "ContrAgent warm core", "s", "-."),
        ("AC_LTL", "ACORN with LTL formulas", "^", "--"),
        ("AC", "ACORN incremental", "o", ":"),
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

    fig, ax = plt.subplots(figsize=(10.8, 7.35))
    fig.subplots_adjust(left=0.16, right=0.97, bottom=0.16, top=0.97)
    length = [2 ** i for i in range(9)]
    for variant, label, marker, style in series:
        if any(timings[variant, n].keys() != {1, 2, 3} for n in length):
            raise ValueError(f"Expected three checker seeds at every trace length for {variant}")
        time = [median(timings[variant, n].values()) for n in length]
        ax.plot(length, time, label=label, marker=marker, linestyle=style)
        print(f"T=256, {label}: {time[-1]:.6f} ms")
    ax.set(xscale="log", yscale="log", xlim=(0.88, 310), ylim=(0.055, 180),
           xlabel="Prior tool calls (log scale)", ylabel="Time per check (ms, log scale)")
    ax.set_xticks([1, 4, 16, 64, 256], ["1", "4", "16", "64", "256"])
    ax.set_yticks([0.1, 1, 10, 100], ["0.1", "1", "10", "100"])
    ax.minorticks_off()
    ax.legend(loc="upper left", fontsize=22, labelspacing=0.35)
    save(fig, "checker")


def name_mask():
    counts, _ = interaction_values()
    fig, ax = plt.subplots(figsize=(11.2, 8.85))
    fig.subplots_adjust(left=0.15, right=0.97, bottom=0.10, top=0.96)
    for values, offsets, label, marker, style in (
        (counts[:2], (12, -12), "Changing\nschemas", "o", "-"),
        (counts[2:], (-12, 12), "Full schemas", "s", "--"),
    ):
        ax.plot([0, 1], values, marker=marker, linestyle=style, markersize=11)
        for x, (y, offset) in enumerate(zip(values, offsets, strict=True)):
            ax.annotate(
                str(y), (x, y), xytext=(0, offset), textcoords="offset points",
                ha="center", va="top" if offset < 0 else "bottom",
            )
        ax.annotate(
            label, (1, values[-1]), xytext=(30, 0), textcoords="offset points", va="center",
        )
    ax.set(xlim=(-0.11, 1.55), ylim=(0, 67), ylabel="Graded successes (out of 60)")
    ax.set_xticks([0, 1], ["Mask off", "Mask on"])
    ax.set_yticks([0, 15, 30, 45, 60])
    save(fig, "name-mask")


def customer_service():
    estimates, *_ = customer_service_values()
    ordered = np.sort(estimates)
    ranks = np.arange(1, len(ordered) + 1)

    fig, ax = plt.subplots(figsize=(14.5, 8.65))
    fig.subplots_adjust(left=0.105, right=0.976, bottom=0.14, top=0.96)
    ax.axvline(0, color="black", linewidth=1.6)
    ax.scatter(ordered, ranks, s=100, zorder=3)
    ax.set(xlim=(-4, 16), ylim=(0, 31.5),
           xlabel="Wall-time difference per attempt (s)", ylabel="Task rank by difference")
    ax.set_yticks([1, 10, 20, 30])
    ax.set_xticks([-4, 0, 4, 8, 12, 16])
    save(fig, "customer-service")


def main():
    plt.style.use("default")
    plt.rcParams.update({
        "font.size": 25,
        "lines.linewidth": 3,
        "lines.markersize": 9,
        "svg.hashsalt": "cs262a-poster",
    })
    checker()
    name_mask()
    customer_service()


if __name__ == "__main__":
    main()
