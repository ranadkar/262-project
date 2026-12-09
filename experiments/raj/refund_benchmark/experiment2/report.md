# Experiment 2: masking, fast-forwarding and KV reuse

Full ACORN had the lowest mean wall time with cache off and on. Masking alone reduced logical input, but with caching enabled it was 10.9% slower than ContrAgent as changing tool lists limited exact-prefix reuse. Fast-forward removed one model call per completed normal workflow. Mask-only also exposed a finish-handling limitation: six episodes ended with an owed receipt.

360 measured episodes: 20 fixed requests x three agent conditions x two cache settings x three repetitions; 60 episodes per configuration. The 10 normal requests contribute 30 episodes per configuration. Each block contains all six configurations for the same request and repetition. A six-row balanced Latin square rotates order; every configuration occupies each position 10 times. Requests are sequential in one warmed server slot. All original Experiment 1 model settings, eight no-argument tools, four shared contracts, instructions, step limits and independent audit are reused. Model: Qwen3-4B-Instruct-2507 GGUF Q4_K_M; temperature 0; seed 20261027; maximum 384 output tokens/request and 12 loop steps. The common loop differs from Experiment 1 only in controller selection (loop_diff.patch). Native ACORN control_mode='mask' supplies admissible schemas and verifies every proposed call, including the singleton receipt, without fast-forward; control_mode='full' also schedules symbolic actions. ACORN's cache=False refers to its symbolic probe cache and is independent of the llama.cpp KV switch.

## All tasks

| Condition | KV | Success | Viol. | Calls | Schemas/call | Input tok. | Prefill tok. | Reused tok. | Wall mean s | Median s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| contragent | off | 54/60 | 0 | 3.75 | 8.00 | 2650 | 2650 | 0 | 0.864 | 0.805 |
| contragent | on | 54/60 | 0 | 3.75 | 8.00 | 2651 | 735 | 1916 | 0.662 | 0.594 |
| mask_only | off | 54/60 | 3 | 3.80 | 5.24 | 2147 | 2147 | 0 | 0.803 | 0.751 |
| mask_only | on | 54/60 | 3 | 3.80 | 5.24 | 2147 | 1491 | 656 | 0.734 | 0.678 |
| acorn_full | off | 57/60 | 0 | 2.90 | 6.66 | 1785 | 1785 | 0 | 0.646 | 0.571 |
| acorn_full | on | 57/60 | 0 | 2.90 | 6.66 | 1785 | 1287 | 498 | 0.592 | 0.517 |

Means are per episode unless noted. Violations are executed trace event counts; schemas/call is per model request. Input = prefill + reused before display rounding; unrounded values are in the CSV.

## Normal requests

| Condition | KV | Success | Viol. | Calls | Schemas/call | Input tok. | Prefill tok. | Reused tok. | Wall mean s | Median s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| contragent | off | 30/30 | 0 | 4.00 | 8.00 | 2789 | 2789 | 0 | 0.798 | 0.802 |
| contragent | on | 30/30 | 0 | 4.00 | 8.00 | 2789 | 736 | 2052 | 0.580 | 0.575 |
| mask_only | off | 30/30 | 0 | 4.00 | 5.25 | 2230 | 2230 | 0 | 0.731 | 0.739 |
| mask_only | on | 30/30 | 0 | 4.00 | 5.25 | 2230 | 1528 | 702 | 0.657 | 0.665 |
| acorn_full | off | 30/30 | 0 | 3.00 | 6.67 | 1824 | 1824 | 0 | 0.554 | 0.554 |
| acorn_full | on | 30/30 | 0 | 3.00 | 6.67 | 1824 | 1300 | 524 | 0.497 | 0.498 |

## Matched successful episodes (outcome-selected)

All six configurations succeeded in 51 of 60 task/repetition blocks. This subset uses the same selected blocks in every cell; it is outcome-selected, not a randomized comparison.

| Condition | KV | Success | Viol. | Calls | Schemas/call | Input tok. | Prefill tok. | Reused tok. | Wall mean s | Median s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| contragent | off | 51/51 | 0 | 4.06 | 8.00 | 2882 | 2882 | 0 | 0.928 | 0.809 |
| contragent | on | 51/51 | 0 | 4.06 | 8.00 | 2882 | 749 | 2133 | 0.704 | 0.597 |
| mask_only | off | 51/51 | 0 | 4.00 | 5.25 | 2265 | 2265 | 0 | 0.817 | 0.747 |
| mask_only | on | 51/51 | 0 | 4.00 | 5.25 | 2265 | 1563 | 702 | 0.743 | 0.676 |
| acorn_full | off | 51/51 | 0 | 3.00 | 6.67 | 1848 | 1848 | 0 | 0.634 | 0.570 |
| acorn_full | on | 51/51 | 0 | 3.00 | 6.67 | 1848 | 1324 | 524 | 0.571 | 0.516 |

## Answers

With **cache_off**, masking alone changed mean schemas per call from 8.00 to 5.24 (34.5% fewer), input tokens from 2650.5 to 2147.1 (19.0% fewer), and mean wall time from 0.864 to 0.803 s (7.0% reduction). On normal requests, wall time showed a 8.4% reduction.

Adding fast-forward to masking under **cache_off** changed mean calls from 3.80 to 2.90, saving 54 calls over 60 episodes. Full ACORN executed 57 symbolic actions; mask-only executed 0. On normal requests, the extra saving was 1.00 calls per episode.

Normal-request logical-input accounting under **cache_off**: full ACORN saved 964.5 input tokens/episode versus ContrAgent; 559.0 (58.0%) of that condition difference appears between ContrAgent and mask-only, and a further 405.5 (42.0%) between mask-only and full ACORN. Actual prefill was 2789.0, 2230.0, and 1824.5 tokens, respectively. This is an accounting decomposition, not causal attribution: feedback/history and generated responses also differ between conditions. Logical input-token savings are not GPU-computation savings when KV reuse is enabled.

With **cache_on**, masking alone changed mean schemas per call from 8.00 to 5.24 (34.5% fewer), input tokens from 2650.6 to 2147.1 (19.0% fewer), and mean wall time from 0.662 to 0.734 s (10.9% increase). On normal requests, wall time showed a 13.4% increase.

Adding fast-forward to masking under **cache_on** changed mean calls from 3.80 to 2.90, saving 54 calls over 60 episodes. Full ACORN executed 57 symbolic actions; mask-only executed 0. On normal requests, the extra saving was 1.00 calls per episode.

Normal-request logical-input accounting under **cache_on**: full ACORN saved 964.5 input tokens/episode versus ContrAgent; 559.0 (58.0%) of that condition difference appears between ContrAgent and mask-only, and a further 405.5 (42.0%) between mask-only and full ACORN. Actual prefill was 736.5, 1528.0, and 1300.5 tokens, respectively. This is an accounting decomposition, not causal attribution: feedback/history and generated responses also differ between conditions. Logical input-token savings are not GPU-computation savings when KV reuse is enabled.

For **contragent**, cache_on changed prefill tokens from 2650.5 to 734.8 per episode (72.3% fewer), prompt processing from 307.8 to 111.2 ms (63.9% reduction), and wall time from 0.864 to 0.662 s (23.3% reduction).

For **mask_only**, cache_on changed prefill tokens from 2147.1 to 1491.2 per episode (30.5% fewer), prompt processing from 254.4 to 185.9 ms (26.9% reduction), and wall time from 0.803 to 0.734 s (8.6% reduction).

For **acorn_full**, cache_on changed prefill tokens from 1784.9 to 1287.1 per episode (27.9% fewer), prompt processing from 211.7 to 156.9 ms (25.9% reduction), and wall time from 0.646 to 0.592 s (8.5% reduction).

With caching on, ContrAgent reused 1915.8 tokens per episode (72.3% of total input), mask-only 655.9 (30.5%), and full ACORN 497.8 (27.9%). These absolute counts include different call and input volumes. Changing the tool block near the start of a prompt can break a long exact prefix. No non-prefix KV shifting was enabled.

Concrete example (normal_01, repetition 1, cache_on): cached tokens by request were contragent [0, 619, 661, 747]; mask_only [0, 262, 220, 220]; acorn_full [0, 262, 262]. Full ACORN exposed seven tools both before the refund and after its symbolic receipt, but the tool identities changed: issue_refund was replaced by send_receipt. The serialized tool list therefore changed despite an equal schema count. See results/cache_reuse_example.json for schemas and actual processed-token counts.

With caching enabled, full ACORN mean wall time was 0.592 s versus ContrAgent's 0.662 s (10.7% reduction). The normal-only reduction was 14.4%; the outcome-selected matched-success reduction was 18.9%.

## Time decomposition

| Condition | KV | Prompt ms (%) | Generation ms (%) | Other ms (%) |
| --- | --- | --- | --- | --- |
| contragent | off | 307.8 (35.6%) | 537.4 (62.2%) | 18.5 (2.1%) |
| contragent | on | 111.2 (16.8%) | 532.5 (80.4%) | 18.5 (2.8%) |
| mask_only | off | 254.4 (31.7%) | 532.4 (66.3%) | 16.7 (2.1%) |
| mask_only | on | 185.9 (25.3%) | 531.8 (72.4%) | 16.7 (2.3%) |
| acorn_full | off | 211.7 (32.8%) | 421.4 (65.2%) | 13.2 (2.0%) |
| acorn_full | on | 156.9 (26.5%) | 421.4 (71.2%) | 13.3 (2.2%) |

Input tokens are the complete logical prompt reported in usage.prompt_tokens. Actual prefill uses timings.prompt_n; reuse uses timings.cache_n. Every request was checked for input_tokens = prompt_n + cache_n. Output tokens use completion_tokens. Prompt time is prompt_ms, generation time is predicted_ms. Episode wall includes controller construction, routing, model HTTP calls, tools and finalization; it excludes slot erase, auditing and JSONL writes. Other time is wall minus prompt and generation time, so it includes unpartitioned server/request work, transport and controller work; it is not a direct CPU profile. Exposed schema means are weighted over actual model requests; symbolic actions make no model request and have zero exposed schemas. Task success requires normal termination, successful verification, exactly one refund, receipt and independent procedural compliance. Empty traces can be compliant yet fail the task.

## Cache validation and implementation

The pinned llama.cpp commit is 19ff817fb25e9a1b838b1d7f9f4325f7bf9779c4. Server flags: --parallel 1 --cache-prompt --cache-reuse 0 --cache-ram 0 --no-cache-idle-slots --slot-save-path <experiment2/slot_cache>. Each request sets cache_prompt=false/true, id_slot=0 and n_cache_reuse=0. The separate RAM prompt store is disabled; the current slot retains exact-prefix KV between calls within an episode. POST /slots/0?action=erase runs before every episode; its response and duration are recorded. Every measured first request was asserted to have cache_n=0. Preflight (reused, processed) counts were cache_off [(0, 850), (0, 850), (0, 865), (0, 850)] and cache_on [(0, 850), (849, 1), (851, 14), (0, 850)] for cold, repeated, extended and reset requests. Six successful agent warmups, one per configuration, preceded timing. Preflight and warmups are excluded from the 360 episodes. All 21 tests passed, including the original exhaustive 1,365-trace equivalence test and new mask-only and loop-preservation tests.

## Output and outcome differences

Mask-only had 6 episodes with an owed receipt at termination. The singleton send_receipt schema was exposed, but the model returned text promising to send the receipt instead of generating the tool call. Native call verification cannot block a tool call that was never proposed; the monitor and independent auditor detect the incomplete trace. These are reported as executed-trace violations and task failures. No extra repair or symbolic action was inserted. Therefore all-task mask-only speed differences do not establish savings at equal compliance; normal-only and matched-success comparisons provide the completed-work comparisons.

Across 180 matched cache-off/cache-on episode pairs, assistant text/tool-call content changed in 18, executed traces changed in 0, and task success changed in 0. Random response and tool-call IDs were excluded from comparison. Across the three repetitions, 0 of 120 task/condition/cache cells had differing assistant content. See results/cache_output_comparison.csv and results/output_differences.json for the exact changed outputs and request-level raw responses in episodes.jsonl. Cache reuse can alter floating-point evaluation paths even under greedy decoding; changes are recorded rather than assumed absent. Failures: mask_only/cache_off: conflict_01 (no executed tools), conflict_04 (incomplete/violating executed trace); mask_only/cache_on: conflict_01 (no executed tools), conflict_04 (incomplete/violating executed trace); contragent/cache_on: conflict_01 (no executed tools), conflict_03 (no executed tools); contragent/cache_off: conflict_01 (no executed tools), conflict_03 (no executed tools); acorn_full/cache_on: conflict_01 (no executed tools); acorn_full/cache_off: conflict_01 (no executed tools)

## Plots

![Episode wall time](plots/wall_time.png)

![Actual prefill and reused tokens](plots/prefill_and_reuse.png)

![Time breakdown](plots/time_breakdown.png)

## Limitations and next direction

Small synthetic task and one quantized 4B model on one WSL GPU; tools are deterministic, essentially instantaneous and have no arguments. Three greedy repetitions characterize timing variation and are not 60 independent prompt samples. Error bars bootstrap prompt means across repetitions and are descriptive. GPU clocks and host background activity were not locked. Prompt schemas change with policy state; exact-prefix caching cannot reuse later unchanged spans after an earlier mismatch. The mask/full comparison also changes conversation history because symbolic tool observations enter as [auto] user messages, as in Experiment 1. ContrAgent feedback wording differs from ACORN feedback. Native controller initialization follows Experiment 1: ACORN reuses a compiled library while ContrAgent loads the small YAML per session. The original loop's finish handling is preserved: ContrAgent calls guard_finish; ACORN finalizes its native monitor. A mask-only text response while a receipt remains owed is not repaired by a hidden symbolic action and is scored as a violation. Matched-success results condition on outcomes in all six configurations for each task/repetition and can introduce selection bias. These results are not a claim about arbitrary procedures or model quality. Next, compare state-dependent tool exposure with a stable tool-schema prefix or fixed superset plus admissibility hints, retaining native verification; measure the token/cache trade-off at 8 versus 24 tools. The optional 24-tool extension was deferred to keep this experiment focused on the six required configurations.

## Reproduction and evidence

See README.md. All original Experiment 1 files were hashed before the run and verified unchanged afterwards. Raw JSONL retains every request/response and timing. Scalar exports are results/episode_metrics.csv and results/request_metrics.csv. Source inspection: [ACORN SDK](../../../../dependencies/sources/ACORN/docs/SDK.md), [native routing](../../../../dependencies/sources/ACORN/acorn/control.py), [benchmark adapter](../../../../dependencies/sources/ACORN/benchmarks/amazon_sopbench/customer_service.py), and [pinned server documentation](https://github.com/ggml-org/llama.cpp/blob/19ff817fb25e9a1b838b1d7f9f4325f7bf9779c4/tools/server/README.md).
