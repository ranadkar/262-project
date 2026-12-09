# Findings from Raj’s saved measurements

The [offline checks](docs/verify_findings.py) recompute the headline aggregates from per-episode measurements. The original analysis scripts also regenerated the linked headline tables from saved traces. Wall time, model-call counts, and token counts below are episode means unless marked otherwise. Fresh prefill counts tokens processed without reuse. Logical input includes both fresh and reused tokens. These studies time complete agent episodes and model requests. They provide no isolated per-check verifier timings.

## Refund controllers and KV reuse

- **Original controller comparison.** One repetition of each of 20 synthetic refund tasks per condition. Baseline, ContrAgent, and full ACORN took **0.911, 0.876, and 0.778 s/episode**, respectively, and made **3.80, 3.75, and 2.90 model calls/episode**. ACORN used 22.7% fewer calls, 32.4% fewer input-plus-output tokens, and 11.2% less wall time than ContrAgent. Task success was **15/20, 18/20, and 19/20**. Trace compliance was **17/20, 20/20, and 20/20**, with three executed violation events in baseline and zero in either enforced arm. All three arms completed all ten normal tasks successfully. On those tasks, full ACORN took 0.686 s versus 0.808 s with ContrAgent. The overall averages include early failures. [Summary](experiments/raj/refund_benchmark/summary.csv) · [Episodes](experiments/raj/refund_benchmark/results/episode_metrics.csv) · [Analysis](experiments/raj/refund_benchmark/analyze.py)
- **Cache and mask-only follow-up.** Three repetitions of the same 20 tasks in each of six cells, for 360 episodes. With KV cache off, ContrAgent, mask-only ACORN, and full ACORN took **0.864, 0.803, and 0.646 s/episode**. With cache on, they took **0.662, 0.734, and 0.592 s/episode**. Mask-only reduced exposed schemas from 8.00 to 5.24 **per model call** and logical input from 2,651 to 2,147 tokens per cached episode, but needed 1,491 fresh tokens versus 735 for ContrAgent. Success was **54/60, 54/60, and 57/60** in each cache setting. Compliance was **60/60, 57/60, and 60/60**. Six mask-only episodes across both settings ended with a receipt owed. The 10 normal tasks succeeded in all cells and full ACORN used three calls per episode versus four in either other arm. [Summary](experiments/raj/refund_benchmark/experiment2/results/summary.csv) · [Episode measurements](experiments/raj/refund_benchmark/experiment2/results/episode_metrics.csv) · [Request measurements](experiments/raj/refund_benchmark/experiment2/results/request_metrics.csv) · [Analysis](experiments/raj/refund_benchmark/experiment2/analyze.py)

## Refund tool exposure and prompt placement

Twenty tasks, three repetitions per presentation strategy and cache setting, gave 600 measured episodes. All five presentation strategies used native mask-only enforcement. With caching enabled:

| Exposure | Wall s/episode | Fresh tokens/episode | Task success | Trace compliance |
| --- | ---: | ---: | ---: | ---: |
| Dynamic mask | 0.748 | 1,491 | 54/60 | 57/60 |
| Cumulative tools | 0.737 | 916 | 57/60 | 60/60 |
| Fixed full schemas | 0.674 | 703 | 48/60 | 54/60 |
| Fixed schemas, replaced early hint | 0.856 | 2,574 | 51/60 | 57/60 |
| Fixed schemas, appended hint | 0.690 | 919 | 51/60 | 57/60 |

On the 10 normal tasks, where every strategy succeeded 30/30 and used four calls per episode, cumulative exposure took **0.607 s** versus **0.667 s** for dynamic masking. The appended hint took **0.617 s** versus **0.821 s** for the replaced early hint. Without cache, appended hints took **0.931 s** across all tasks versus **0.867 s** for the early hint. Cumulative exposure achieved 51/60 successes and 54/60 compliance with cache off. The 20 pilot episodes are outside the primary estimates. [Summary](experiments/raj/cache_friendly_exposure/results/summary.csv) · [Episode measurements](experiments/raj/cache_friendly_exposure/results/episode_metrics.csv) · [Prompt comparison](experiments/raj/cache_friendly_exposure/results/prompt_comparison.json) · [Analysis](experiments/raj/cache_friendly_exposure/analyze.py)

In the **24-tool extension**, the same five strategies ran once on each of the same 20 tasks with cache enabled. On the ten normal tasks, cumulative exposure took **0.711 s and 1,648 fresh tokens** per episode versus **0.940 s and 3,784 tokens** for dynamic masking. All five strategies succeeded and were compliant on all ten. Across all 20 tasks, cumulative and dynamic both achieved 16/20 successes and 19/20 compliance. Appended hints achieved **17/20 successes and 20/20 compliance** and cost **0.863 s** on average versus **0.783 s** for cumulative exposure. The within-run contrasts are supported by this single repetition. Registry size and run period both changed between the eight- and 24-tool studies. [Extension summary](experiments/raj/cache_friendly_exposure/results/extension_summary.csv) · [Episode measurements](experiments/raj/cache_friendly_exposure/results/extension_episode_metrics.csv) · [Analysis](experiments/raj/cache_friendly_exposure/analyze.py)

## SOP-Bench Customer Service

Thirty official tasks, two repetitions per strategy, gave 180 primary cache-on episodes. The nine pilot episodes are separate. Official correctness is the benchmark grade, explicit completion requires submission, and the strict workflow outcome requires correctness, completion, and compliance together.

| Exposure | Wall s/episode | Fresh tokens/episode | Official correct | Explicitly complete | Correct, complete, compliant | Trace compliant |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dynamic mask | 5.085 | 5,275 | 26/60 | 48/60 | 26/60 | 60/60 |
| Cumulative tools | 8.127 | 5,369 | 24/60 | 44/60 | 22/60 | 60/60 |
| Fixed schemas, appended hint | 6.971 | 4,285 | 30/60 | 36/60 | 22/60 | 60/60 |

An appended hint saved fresh prefill but increased end-to-end latency. Cumulative and appended exposure produced 86 and 54 prohibited proposals, respectively, versus zero for dynamic masking. None executed. The cache-disabled phase ran the first 10 matched tasks once per strategy. Dynamic, cumulative, and appended exposure took **6.658, 11.279, and 9.133 s/episode** without cache versus **5.627, 9.520, and 5.972 s/episode** across those tasks’ two cache-on repetitions. The later cache-off phase can also reflect run-period effects. [Primary summary](experiments/raj/sopbench_cache_exposure/results/summary.csv) · [Episode measurements](experiments/raj/sopbench_cache_exposure/results/episode_metrics.csv) · [Control summary](experiments/raj/sopbench_cache_exposure/results/control_summary.csv) · [Matched cached summary](experiments/raj/sopbench_cache_exposure/results/matched_cached_control_summary.csv) · [Analysis](experiments/raj/sopbench_cache_exposure/analyze.py)

## SOP-Bench Know Your Business

- **Initial adaptive exposure.** Three repetitions of 40 official tasks per strategy, 360 primary episodes. Fixed typed-name approximation, full schemas, and adaptive exposure took **6.487, 5.758, and 5.497 s/episode** and made **5.675, 4.650, and 4.175 model calls/episode**. Fresh prefill averaged **5,877, 6,098, and 5,483 tokens/episode**. Each arm had 60/120 official successes and 60/120 correct, completed, compliant workflows. Explicit completions were **99/120, 102/120, and 102/120**. All 120 traces per arm were policy compliant. The typed-name baseline is Raj’s approximation. In the separate matched cache-off control, ten tasks ran once per strategy. Wall time averaged **6.813, 5.728, and 5.461 s**, with 2/10, 3/10, and 3/10 correct, completed, compliant outcomes. The stopped 78-episode relay trial is retained under its original exclusion label. [Summary](experiments/raj/adaptive_tool_exposure/results/summary.csv) · [Episode measurements](experiments/raj/adaptive_tool_exposure/results/episode_metrics.csv) · [Excluded trial](experiments/raj/adaptive_tool_exposure/results/excluded_relay_trial/README.md) · [Analysis](experiments/raj/adaptive_tool_exposure/analyze.py)
- **Turn schedule ablation.** The same 40 tasks, three new repetitions per strategy. Fixed typed signatures took **6.422 s/episode** versus **5.434 s** for the request-index schedule and **5.431 s** for contract-adaptive exposure. Schedule and adaptive matched all **120 paired request and tool traces** and both averaged **4.175 calls and 5,483 fresh tokens/episode**. Adaptive minus schedule averaged **−0.0033 s** with a descriptive 95% paired task-bootstrap interval of **[−0.0126, +0.0059] s**. Official correct and correct-completed-compliant were both 60/120 in every arm. Explicit completion counts were 99/120, 102/120, and 102/120, with 120/120 compliant traces per arm. A separate 47-task screen found one divergent task. On that task, adaptive and schedule averaged **13.030 and 13.698 s** over six repetitions each, with zero explicit or correct completions in either arm. [Summary](experiments/raj/adaptive_ablation/results/summary.csv) · [Episode measurements](experiments/raj/adaptive_ablation/results/episode_metrics.csv) · [Paired estimates](experiments/raj/adaptive_ablation/results/paired_comparisons.csv) · [Behavioral equivalence](experiments/raj/adaptive_ablation/results/behavioral_equivalence.csv) · [Screen results](experiments/raj/adaptive_ablation/results/variation_analysis.json) · [Analysis](experiments/raj/adaptive_ablation/analyze.py)

## Related extension · Speculative tool execution

The original refund pilot used 20 tasks once per condition across sequential, naive, contract-guided, and oracle modes. Every arm succeeded 18/20 and was compliant 20/20. No read tools were executed, so there were zero prefetch hits. The read-dependent extension added a result-aware parallel control and ran a different set of 20 tasks once per condition at 100 ms and 2,000 ms injected read delay and twice at 500 ms. At 500 ms, contract-guided averaged **2.161 s/episode** versus **2.447 s** sequential, **2.249 s** naive, **2.160 s** result-aware parallel, and **2.016 s** oracle. Guided minus sequential was **−0.286 s** with a descriptive 95% paired task-bootstrap interval of **[−0.372, −0.174] s**. Guided minus result-aware parallel was **+0.0004 s** with interval **[−0.003, +0.004] s**. All five arms achieved 40/40 successes and 40/40 compliance at this delay. The saved results show zero issued or committed policy violations across the 480 measured episodes. [Summary](related/raj/contract_guided_speculation/results/summary.csv) · [Paired estimates](related/raj/contract_guided_speculation/results/paired_estimates.csv) · [Episode measurements](related/raj/contract_guided_speculation/results/episode_metrics.csv) · [Analysis](related/raj/contract_guided_speculation/analyze.py)

### Reconciliation

The linked aggregate tables reproduced byte-for-byte from the archived measurements. The reports round values to their display precision. For example, the speculation report displays guided minus result-aware parallel as +0.000 s, while the saved paired estimate is approximately +0.00037 s. The substantive headline results above have saved measurements.

# Findings from Khris’s saved measurements

The [offline checks](docs/verify_findings_khris.py) recompute the headline numbers below from saved records. Times are medians unless marked otherwise. A “check” is one call to the code that decides whether a tool call is allowed by the contracts. The studies and the labels used in their data are listed in the [index](experiments/khris/README.md).

## Cost of one contract check

The [checker scaling sweep](experiments/khris/checker_scaling/README.md) timed one check, and the computation of the allowed tool list, against the number of contracts (1 to 256, ACORN to 1,024), trace length (0 to 256 calls) and tool count (8 to 256). It ran on CPU with no model, on generated rule sets with three seeds and on the contract libraries of two earlier studies. Two checkers and an independent oracle agreed on 433,152 verdicts.

| Checker | One check at 16 contracts, 16 calls, 32 tools | At trace length 256 | At 256 contracts | At 256 contracts and 256 calls |
| --- | ---: | ---: | ---: | ---: |
| ACORN | 0.095 ms | 0.105 ms | 0.73 ms | 0.72 ms |
| ContrAgent, incremental interface | 0.22 ms | 0.30 ms | 2.8 ms | 3.8 ms |
| ContrAgent, `LiveEnforcer` | 3.2 ms | 81 ms | 50 ms | 1,262 ms |

- **An incremental checker stays flat as the trace grows.** ACORN’s check time has a log-log slope of **0.04** in trace length. `LiveEnforcer` re-evaluates the whole trace on every check and is linear in both contracts (**0.98**) and trace length (**1.06**). At 256 contracts and 256 calls it takes **1.26 s**, about one LLM decision. [Slopes](experiments/khris/checker_scaling/results/analysis/slopes.json), [per-axis tables](experiments/khris/checker_scaling/results/analysis/csv/).
- **Computing the allowed tool list costs about one check per tool.** At 16 contracts, 16 calls and 32 tools it takes **2.6 ms** for ACORN, **35 ms** for ContrAgent’s incremental interface and **102 ms** for `LiveEnforcer`. At 256 contracts and 256 calls it takes **23 ms, 9.5 s and 40 s**.
- **Neither checker builds an explicit automaton.** Both progress formulas lazily over the trace.
- **Limits.** Generated rule templates, one machine, Python implementations.

## Where the time of one decision goes

The [cost accounting](experiments/khris/cost_accounting/README.md) recomputes three quantities from the saved logs of earlier studies, with no model.

- **Decoding dominates.** In the four native-size cells of the [tool-count scaling study](experiments/khris/tool_count_scaling/README.md) (one L40S, Qwen3-4B and 8B), decode takes **90.5–95.6%** of wall time, prefill **4.3–9.4%**, and everything else, the contract check included, **0.11–0.13%**, or **4.8–6.0 ms** per executed call. Prefill rises to **19.8%** at 200 tools. [Time split](experiments/khris/cost_accounting/results/fig_a_time.csv).
- **A refused call costs generation time.** In the [procedure-contract study](experiments/khris/procedure_contracts/README.md), decisions that the checker then refused took **19.0%** of generation time with a bare refusal, **14.0%** with a refusal that names the owed calls, **11.6%** when the tool is hidden, and **0.8%** with a decode-time mask. Only the refused decision is counted, not the turns it causes. [Refusal shares](experiments/khris/cost_accounting/results/fig_b_refusals.csv), [paired contrasts](experiments/khris/cost_accounting/results/fig_b_contrasts.csv).
- **Output tokens a grammar could fix.** Call scaffold, tool names and argument keys make up **43.9–57.7%** of output tokens; without tool names, **40.1–52.7%**. [Token classes](experiments/khris/cost_accounting/results/fig_c_tokens.csv).

## Changing and stable tool lists on a live vLLM server

The [live vLLM run](experiments/khris/live_vllm_tool_lists/README.md) replayed the logged prompts of 60 SOP-Bench episodes through vLLM 0.31.0 with Qwen3-4B on one L40S, with output lengths forced to the logged ones. The changing list holds only the tools the contracts allow at each step. The stable list shows every tool at every step.

| Tool list | Cached share of prompt tokens | Time to first token, cache on / off | Total per decision, cache on / off |
| --- | ---: | ---: | ---: |
| Changing | 0.76 | 36 / 92 ms | 922 / 980 ms |
| Stable | 0.93 | 27 / 177 ms | 1,085 / 1,248 ms |
| Stable, 200 tools | 0.98 | 78 / 3,453 ms | 1,566 / 5,026 ms |
| Changing, 8 concurrent agents | | 65 / 124 ms | 1,200 / 1,653 ms |
| Stable, 8 concurrent agents | | 56 / 231 ms | 1,382 / 2,740 ms |

Time to first token is the median over later decisions of an episode. [Per-cell table](experiments/khris/live_vllm_tool_lists/results/analysis/csv/cells.csv), [per-request records](experiments/khris/live_vllm_tool_lists/results/analysis/csv/requests.csv), [paired contrasts](experiments/khris/live_vllm_tool_lists/results/analysis/csv/contrasts.csv).

- **With the cache on, a changing list costs little.** It adds **7.4 ms** of time to first token against the stable list (95% interval 6.0 to 8.8 ms), under 1% of a decision.
- **The cache matters most for long prompts and under load.** It cuts total time per decision by **4.6%** (changing) and **7.0%** (stable) on one stream, by **57%** at 200 tools, and by **28%** and **40%** with 8 concurrent agents.
- **The stable list is slower per decision but not per episode.** It takes 548 ms longer per decision (95% interval 391 to 705 ms) because turns are longer; per episode the difference is 1.5% and its interval includes zero.
- **Limits.** Replay with forced output lengths, no decode-time mask on vLLM, Qwen3-4B only, one run per 8-agent cell, prompts of 2,000 to 5,000 tokens.

## Tool count and load

In the [tool-count scaling study](experiments/khris/tool_count_scaling/README.md), unrelated tools were added to the list up to 200 without changing any contract. On a vLLM replay on one L40S, the stable list ties the changing list per episode up to about 50 tools on one stream and costs **1.35 to 3.3 times** as much at 100 to 200 tools or under load.

## Approximate KV reuse

- **Composing per-tool caches fails without training.** In the [per-tool cache composition pilot](experiments/khris/per_tool_cache_composition/README.md) (Qwen3-4B, 1,400 generations), reordering tools alone keeps about 94% of correct calls. Composing separately computed tool caches keeps **1.3%**, **4.0%** with local positions and **8.1%** with a 16-token repair.
- **Reusing the history looks fine in replay and fails in the closed loop.** In the [approximate KV reuse study](experiments/khris/approximate_kv_reuse/README.md), Prompt Cache, CacheBlend and EPIC matched the full-prefill decision on 85–90% of replayed decisions. Run as an agent on 60 episodes, Prompt Cache reached the final report step in **33/60** and CacheBlend in **39/60**, against **47/60** for the reference. A stable full list with a decode-time name mask reached it in **60/60** at **149** token-equivalents of prefill per decision, against 1,988 for full prefill and 709 for an exact prefix cache.
- **The loss comes from chaining composed caches.** In the [chained-reuse error study](experiments/khris/kv_reuse_chain_errors/README.md), the agent’s own history with an exact, one-step-stale cache kept the reference result (47, 47 and 51 of 60 for the three methods). Chaining the composed cache lost 7 to 14 episodes.
- **What “reached the final report step” means.** These three studies ran ACORN with fast-forwarding on, so the final report call was written by the controller. The counts measure reaching that step with all contracts met, not a correct report.
- **Native prefix reuse.** In the [MLX prefix-cache replay](experiments/khris/mlx_prefix_cache_replay/README.md) (960 requests), stable tool definitions kept the prefix cache and lowered warm latency, while longer stable prompts raised cold prefill.

## Check and tool time against LLM time

- In the [parallel tool call study](experiments/khris/parallel_tool_calls/README.md), a replay of 1,080 logged episodes, contract checking took **0.41–0.50 ms** per call and the simulated tools 0.002 ms, against about 1 s of LLM time. Tool latency would have to reach **0.9–1.5 s** per call to equal LLM time. Running calls in parallel gave 1.07–1.12 times at 1 s of injected tool latency.
- In the [grammar mask study](experiments/khris/grammar_mask_cost/README.md), an exact grammar gave 0 false allows on 6,593 checks at about 1 µs per token for the mask.

### Corrections to earlier numbers

The cost accounting corrected two numbers quoted in the earlier studies: the residual per call is 4.8–6.0 ms, not “under 5 ms”, and the grammar-fixable share is 43.9–57.7% or 40.1–52.7% depending on the definition, not “40–58%”. Its README also lists four rounding errors in earlier READMEs. The earlier READMEs are kept as written.
