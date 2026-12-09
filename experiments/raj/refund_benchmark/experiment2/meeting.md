# Experiment 2: meeting brief

**Question:** How much inference work does masking save versus fast-forwarding, and does exact-prefix KV reuse change the comparison?

**Method:** Same local Qwen3-4B Q4_K_M, eight tools, policy, independent audit and 20 requests as Experiment 1. Three repetitions of all six configurations (360 episodes); native mask-only mode, one warm slot, rotated order, verified cache reset before every episode.

| Agent | KV | Success | Calls | Wall s | Prefill/reused | Prompt ms |
| --- | --- | --- | --- | --- | --- | --- |
| contragent | off | 54/60 | 3.75 | 0.864 | 2650/0 | 307.8 |
| contragent | on | 54/60 | 3.75 | 0.662 | 735/1916 | 111.2 |
| mask_only | off | 54/60 | 3.80 | 0.803 | 2147/0 | 254.4 |
| mask_only | on | 54/60 | 3.80 | 0.734 | 1491/656 | 185.9 |
| acorn_full | off | 57/60 | 2.90 | 0.646 | 1785/0 | 211.7 |
| acorn_full | on | 57/60 | 2.90 | 0.592 | 1287/498 | 156.9 |

All values except success are means per episode. Prefill is actual processed tokens; reused tokens are separate from input volume.

**Key findings**

- Masking alone reduced input tokens by 19.0% and schemas per call from 8.00 to 5.24; it was 7.0% faster with cache off but 10.9% slower with cache on.
- Fast-forward saved 54 additional calls across 60 cache-off episodes (0.90/episode); mask-only executed zero symbolic actions.
- With caching on, reuse was 72.3% of logical input for ContrAgent, 30.5% for mask-only and 27.9% for full ACORN. Prompt processing time fell 63.9%, 26.9% and 25.9%, respectively.
- Full ACORN's cache-on mean wall time was 0.592 s versus 0.662 s for ContrAgent (10.7% reduction); normal-only reduction 14.4%. Cache setting changed assistant content in 18/180 matched pairs and success in 0.

**Compliance:** executed violations per configuration: contragent/off 0; contragent/on 0; mask_only/off 3; mask_only/on 3; acorn_full/off 0; acorn_full/on 0. Mask-only terminated with an owed receipt in 6 episodes; it promised the action in text instead of calling the singleton tool. The original loop was preserved, so no hidden fast-forward repaired this. Compare normal and matched-success subsets for completed work.

**Limitations:** one synthetic workflow, one small quantized model, three greedy timing repetitions; uncontrolled GPU/background activity. All-task means include early failures. The matched-success subset (51 blocks) is outcome-selected. Native feedback and symbolic history differ.

**Next:** test stable schema prefixes versus changing masked schemas, then repeat at 24 tools.

[Wall-time plot](plots/wall_time.png) · [Prefill/reuse plot](plots/prefill_and_reuse.png) · [Full report](report.md)
