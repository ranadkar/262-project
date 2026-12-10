# Poster figures

The standalone PDFs are vector and 7.2 inches wide. The PNGs are exported at 320 ppi. Regenerate from the repository root with the existing analysis environment, or use a Python environment with Matplotlib and NumPy.

```bash
python=../experiments/cache_friendly_exposure/.venv/bin/python
"$python" -B poster/figures/plot_figures.py exposure
"$python" -B poster/figures/plot_figures.py interaction
"$python" -B poster/figures/plot_figures.py customer-service
```

## Tool exposure worked example

[Vector PDF](tool_exposure_example.pdf) · [PNG](tool_exposure_example.png)

**Caption.** After `issue_refund` on the matched `normal_01` trace, dynamic exposure shows only `send_receipt`, cumulative exposure keeps the seven earlier schemas and appends `send_receipt`, and fixed exposure keeps all eight schemas while appending the permission update. The separate name-mask illustration applies the decoder constraint to the recorded permissions before and after `verify_identity`. It keeps `issue_refund` visible in the prompt in both states.

The exposure rows are abbreviated from cache-on requests 2 and 3 in repetition 1. Dynamic and cumulative expose the same seven names before the refund, in different orders. The fixed arm keeps earlier status messages in the prompt. The refund experiment measured prompt exposure with runtime verification. The decode-time mask comes from the separate Amazon SOP-Bench factorial implementation. [Matched request trace](../../experiments/raj/cache_friendly_exposure/results/prompt_comparison.json) · [Exposure implementation](../../experiments/raj/cache_friendly_exposure/exposure.py) · [Name-mask implementation](../../experiments/khris/tool_count_scaling/scripts/engine.py)

## Name-mask interaction

[Vector PDF](name_mask_interaction.pdf) · [PNG](name_mask_interaction.png)

**Caption.** On the same 60 native-catalog Amazon SOP-Bench tasks with Qwen3-4B on Mac, enabling the decode-time name mask changed report-step task success from 47 to 46 with changing schemas and from 43 to 60 with full schemas, a paired interaction of **+30.0 percentage points** (saved 95% paired bootstrap interval **+18.3 to +41.7**).

The study describes its endpoint as reaching the report step with all contracts met. The analysis counts the recorded `ok` flag, which requires a grade match. The raw logs distinguish that endpoint from submission, and ACORN can fill the final `submit_result` through a hand-written binder. [Endpoint description](../../experiments/khris/tool_count_scaling/README.md) · [Grading code](../../experiments/khris/tool_count_scaling/scripts/collect.py) · [Saved analysis](../../experiments/khris/tool_count_scaling/results/summary.json) · [Paired interaction code](../../experiments/khris/tool_count_scaling/scripts/analysis.py)

The raw conditions are [changing schemas, mask off](../../experiments/khris/approximate_kv_reuse/results/phaseA_episodes.jsonl.gz), [changing schemas, mask on](../../experiments/khris/tool_count_scaling/results/cells/4b_STEP_M_native_na_mps.jsonl.gz), [full schemas, mask off](../../experiments/khris/tool_count_scaling/results/cells/4b_FULLINV_native_far_mps.jsonl.gz), and [full schemas, mask on](../../experiments/khris/approximate_kv_reuse/results/phaseC_STABLE.jsonl).

## Candidate · Customer Service task-level latency

[Vector PDF](customer_service_task_differences.pdf) · [PNG](customer_service_task_differences.png)

**Caption.** With cache on, fixed schemas plus appended hints were slower on 20 of 30 tasks and faster on 10 with no ties, and the four largest slowdowns exceeded nine seconds (mean **+1.886 s**, 95% paired task-bootstrap interval **+0.455 to +3.566 s**).

Each point averages two repetitions within each policy and subtracts dynamic masking from fixed schemas plus appended hints for that task. The bootstrap uses the 30 paired task differences, including every attempted episode. [Episode measurements](../../experiments/raj/sopbench_cache_exposure/results/episode_metrics.csv) · [Saved paired contrast](../../experiments/raj/sopbench_cache_exposure/results/paired_estimates.csv) · [Analysis](../../experiments/raj/sopbench_cache_exposure/analyze.py)
