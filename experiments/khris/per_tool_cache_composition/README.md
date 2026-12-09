# Per-tool cache composition pilot

Names that remain in data files and records (experiment IDs, arm labels, file names) are explained in [`../README.md`](../README.md).

**In short.** This pilot measured how much tool-calling accuracy a frozen model loses when the KV cache of each tool definition is computed separately and the caches are then concatenated (position-independent caching), instead of prefilling the whole prompt. It ran Qwen3-4B-Instruct-2507 in float32 with HF Transformers on an Apple M5 Max (MPS), on 100 BFCL items padded to 20 tools each (1,400 greedy generations); it measured accuracy only, not speed. Naive composition kept 1.3% of the correct calls (4.0% with per-tool positions, 8.1% with an EPIC-style repair of the first 16 tokens of each tool), against 94% for the whole prompt with the tools shuffled.

This is a compact copy of the original experiment folder; [IMPORT_NOTES.md](IMPORT_NOTES.md) lists what was left out and how files were changed.

Attribution: the prompts and model outputs saved in `results/` and `segmentation_example.txt` quote items of BFCL (Berkeley Function Calling Leaderboard) from the `bfcl-eval` 2026.3.23 package, licensed under Apache 2.0. The item dump itself (`items.jsonl`) is not included; `scripts/data.py` rebuilds it from that package.

## Conditions

Each prompt is the system prefix `S`, the 20 tool definitions `T1..T20` in one fixed random order, and the suffix `Q` (format instructions, user turn, assistant header). The conditions differ only in how the KV cache of `S` and the tools is built:

- **A**, full prefill: normal causal attention over the whole prompt. The reference.
- **B1, B2, B3**, full prefill with the 20 tools in three other random orders. They give the noise that tool order alone causes.
- **C**, position-independent caching (PIC) with global positions: each tool attends only to `S` and to itself, and keeps the positions it has in the full prompt.
- **D**, PIC with local positions: as C, but every tool is encoded as if it were the first tool (its positions start right after `S`).
- **E16**, PIC plus LegoLink-16 (the repair step of EPIC, Hu et al., ICML 2025): as C, then the first 16 tokens of every tool after the first are recomputed with full attention to everything before them.

In every condition `Q` and the generated tokens attend to all cached tokens. Retention is the share of items that A answers correctly which the condition also answers correctly; "random" and "similar" are the two ways the 20-tool lists were padded with distractor tools (uniform from the BFCL pool, or the most similar ones to the correct tool).

## Results

Completed 1400 greedy generations after validation gates passed. Base sizes (items A answers correctly): random 79, similar 70, pooled 149.

| Condition | Random retention [95% CI] | Similar retention [95% CI] | Pooled retention [95% CI] | Rescues R/S/P | McNemar p R/S/P | Dominant failure R/S/P |
|---|---|---|---|---|---|---|
| A | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | 0/0/0 | 1/1/1 | none/none/none |
| B1 | 94.9% [89.9, 98.7] | 92.9% [85.7, 98.6] | 94.0% [89.9, 97.4] | 5/9/14 | 1/0.424/0.4049 | wrong_function/wrong_function/wrong_function |
| B2 | 98.7% [96.2, 100.0] | 90.0% [82.9, 95.7] | 94.6% [90.8, 98.0] | 4/10/14 | 0.375/0.6291/0.2863 | wrong_function/wrong_function/wrong_function |
| B3 | 97.5% [93.7, 100.0] | 90.0% [82.9, 95.7] | 94.0% [90.0, 97.4] | 5/5/10 | 0.4531/0.7744/1 | wrong_args/wrong_function/wrong_function |
| C | 1.3% [0.0, 3.8] | 1.4% [0.0, 4.3] | 1.3% [0.0, 3.4] | 0/0/0 | 6.617e-24/3.388e-21/1.121e-44 | no_call/no_call/no_call |
| D | 3.8% [0.0, 8.9] | 4.3% [0.0, 10.0] | 4.0% [1.3, 7.4] | 1/0/1 | 1.032e-21/1.355e-20/1.3e-41 | no_call/no_call/no_call |
| E16 | 8.9% [2.5, 15.2] | 7.1% [1.4, 14.3] | 8.1% [3.4, 13.2] | 0/0/0 | 4.235e-22/5.421e-20/1.148e-41 | no_call/no_call/no_call |

Order-noise controls:
- random: {"B_retention_mean": 0.9704641350210971, "B_retention_range": [0.9493670886075949, 0.9873417721518988], "B_loss_range": [0.012658227848101222, 0.05063291139240511]}
- similar: {"B_retention_mean": 0.9095238095238095, "B_retention_range": [0.9, 0.9285714285714286], "B_loss_range": [0.0714285714285714, 0.09999999999999998]}
- pooled: {"B_retention_mean": 0.941834451901566, "B_retention_range": [0.9395973154362416, 0.9463087248322147], "B_loss_range": [0.05369127516778527, 0.06040268456375841]}

Naive global-position PIC retained 1.3% of A-correct prompts in the pooled set. Its retention interval was 1.3% [0.0, 3.4]. The B order-control retention range was [0.9395973154362416, 0.9463087248322147], and C's within-range flag was False.

C retained 1.3% with global positions, while D retained 4.0% with local positions. Their difference describes the additional position-reset effect under the specified attention pattern. C versus A describes the cross-tool attention effect; these paired observations alone do not establish a broader mechanism.

C and D failure counts among A-correct prompts were {"C": {"no_call": 118, "parse_error": 0, "hallucinated_name": 15, "wrong_function": 11, "wrong_args": 3}, "D": {"no_call": 106, "parse_error": 0, "hallucinated_name": 12, "wrong_function": 21, "wrong_args": 4}}. C retention was 1.3% [0.0, 3.8] for random distractors and 1.4% [0.0, 4.3] for similar distractors. The full failure and category breakdowns are in results/summary.json; rates are conditional on A being correct.

LegoLink-16 retained 8.1% compared with C's 1.3%. Its paired exact McNemar p-value versus A was 1.14794e-41. Rescues from A-incorrect prompts are reported separately, so they do not offset losses on Base.

Limitations:

- One frozen model, one seed, N=20, and a small BFCL sample; no speed or TTFT claims.
- Retention is conditional on A-correct prompts; compare Base sizes when comparing regimes.
- Pooled bootstrap clusters by base item, but pooled McNemar p-values are unadjusted for repeated items; use regime-specific p-values for inference.
- Top-20 KL uses A's top-20 token IDs, with A and X renormalized on that shared support; this is not full-vocabulary KL.
- The user approved revised JSON-line-plus-following-newline segment boundaries; see BOUNDARY_AMENDMENT.md.

Reproduce with `./reproduce.sh verify`, `./reproduce.sh gates`, `./reproduce.sh run`, and `./reproduce.sh analyze`. Exact versions and revisions are recorded in environment.json and requirements.lock; official source hashes and drops are in data_manifest.json. The generated environment, the model and the BFCL item dump are not part of this copy; see [IMPORT_NOTES.md](IMPORT_NOTES.md) for what a rerun needs.
