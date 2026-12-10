# CS 262A research poster

The editable [Typst source](poster.typ) compiles to a one-page [40 × 30 inch poster](poster.pdf). Run these commands from the repository root with Typst 0.14 and a Python environment containing Matplotlib and NumPy. The page and plots use DejaVu Sans.

```sh
python -B poster/plot_poster.py
typst compile --root . poster/poster.typ poster/poster.pdf
```

The plot script also works with `../experiments/cache_friendly_exposure/.venv/bin/python` in the local capstone workspace. It writes SVGs at their placed widths using Matplotlib's default style with print-sized labels and marks. Titles, captions, and both tables are editable in Typst. The page uses the [UC Berkeley primary palette](https://brand.berkeley.edu/visual-identity/colors/).

## Recorded setup

| Experiment | Reproducibility details |
| --- | --- |
| Refund transition | Trace `normal_01`, cache on, repetition 0. The table shows request indices 1 and 2 around `issue_refund`. The separate name-mask example illustrates a decoder constraint using the permissions in the trace. [Refund exposure report](../experiments/raj/cache_friendly_exposure/report.md) |
| Checker scaling | Apple M5 Max CPU, Python 3.12.10, with no model inference. The warm ContrAgent core uses `guard_before`, and the full-trace probe runs through `LiveEnforcer`. [Recorded environment](../experiments/khris/checker_scaling/environment.json) |
| Customer Service and fixed-turn control | Qwen3-4B-Instruct-2507 Q4_K_M with CUDA llama.cpp at `19ff817fb25e9a1b838b1d7f9f4325f7bf9779c4` on an RTX 4070 SUPER. [Customer Service environment](../experiments/raj/sopbench_cache_exposure/results/environment.json) · [Fixed-turn environment](../experiments/raj/adaptive_ablation/results/environment.json) |
| Tool-name masking | Qwen3-4B with the FP32 Hugging Face Transformers research engine on Apple M5 Max using MPS. [Factorial protocol](../experiments/khris/tool_count_scaling/README.md) |
| Serving replay | Qwen3-4B-Instruct-2507 BF16 with vLLM 0.31.0 on one NVIDIA L40S. Each concurrent client stream issues the next request after the preceding one completes. [Replay protocol](../experiments/khris/live_vllm_tool_lists/README.md) |

## Measurements and analysis

| Poster evidence | Saved inputs and analysis |
| --- | --- |
| Refund transition | [Matched requests](../experiments/raj/cache_friendly_exposure/results/prompt_comparison.json) and [name-mask implementation](../experiments/khris/tool_count_scaling/scripts/engine.py) |
| Checker scaling | [Trace-length measurements](../experiments/khris/checker_scaling/results/analysis/csv/T.csv) and [aggregation](../experiments/khris/checker_scaling/scripts/analysis.py) |
| Customer Service | [Summary](../experiments/raj/sopbench_cache_exposure/results/summary.csv), [all attempts](../experiments/raj/sopbench_cache_exposure/results/episode_metrics.csv), [paired estimates](../experiments/raj/sopbench_cache_exposure/results/paired_estimates.csv), and [analysis](../experiments/raj/sopbench_cache_exposure/analyze.py) |
| Name-mask factorial | [Per-task input map](figures/README.md#name-mask-interaction), [saved factorial](../experiments/khris/tool_count_scaling/results/summary.json), and [paired analysis](../experiments/khris/tool_count_scaling/scripts/analysis.py) |
| Controls | [Fixed-turn pairs](../experiments/raj/adaptive_ablation/results/behavioral_equivalence.csv) and [vLLM cache-on/off contrasts](../experiments/khris/live_vllm_tool_lists/results/analysis/csv/contrasts.csv) |

The [joint findings](../findings.md) detail the timing boundaries, outcomes, and limitations.
