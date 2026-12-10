# CS 262A research poster

The editable [Typst source](poster.typ) compiles to a one-page [40 × 30 inch poster](poster.pdf). Run these commands from the repository root with Typst 0.14 and a Python environment containing Matplotlib and NumPy. The page and plots use DejaVu Sans.

```sh
python -B poster/plot_poster.py
typst compile --root . poster/poster.typ poster/poster.pdf
```

The plot script also works with `../experiments/cache_friendly_exposure/.venv/bin/python` in the local capstone workspace. It writes SVGs at their placed widths using [one stylesheet](poster.mplstyle). Titles, captions, and both tables are editable in Typst.

| Poster evidence | Saved inputs and analysis |
| --- | --- |
| Refund transition | [Matched requests](../experiments/raj/cache_friendly_exposure/results/prompt_comparison.json) and [name-mask implementation](../experiments/khris/tool_count_scaling/scripts/engine.py) |
| Checker scaling | [Trace-length measurements](../experiments/khris/checker_scaling/results/analysis/csv/T.csv) and [aggregation](../experiments/khris/checker_scaling/scripts/analysis.py) |
| Customer Service | [Summary](../experiments/raj/sopbench_cache_exposure/results/summary.csv), [all attempts](../experiments/raj/sopbench_cache_exposure/results/episode_metrics.csv), [paired estimates](../experiments/raj/sopbench_cache_exposure/results/paired_estimates.csv), and [analysis](../experiments/raj/sopbench_cache_exposure/analyze.py) |
| Name-mask factorial | [Per-task input map](figures/README.md#name-mask-interaction), [saved factorial](../experiments/khris/tool_count_scaling/results/summary.json), and [paired analysis](../experiments/khris/tool_count_scaling/scripts/analysis.py) |
| Controls | [Fixed-turn pairs](../experiments/raj/adaptive_ablation/results/behavioral_equivalence.csv) and [vLLM cache-on/off contrasts](../experiments/khris/live_vllm_tool_lists/results/analysis/csv/contrasts.csv) |

The [joint findings](../findings.md) detail the timing boundaries, outcomes, and limitations.
