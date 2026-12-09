# Contract state versus a fixed exposure schedule

**Conclusion A: Turn-based scheduling fully explains the adaptive improvement on the original 40-task experiment. The supplemental divergent case does not establish a completed-task advantage from contract state.**

All 360 requested primary episodes were newly executed: the same 40 official SOP-Bench Know Your Business tasks, three policies, three repeated measurements. Another 47 official tasks were screened for exposure divergence. The name-masked baseline remains the prior explicitly labeled approximation, not the unavailable teammate implementation.

## What the original policy actually reads

The exact original source is in snapshots/original_exposure.py. Its state_key is an opaque serialization/hash: the policy compares successive keys but never interprets identity/risk/completion facts. It separately reads the native admissible schema set, required-argument count, nested structure, tool-name similarity, new validation failures and the number of recent changed request states. Thus schema availability is indirectly contract-derived; the explicit state signal is a transition count.

All 120 previous adaptive episodes first switched at **model-request index 1**, before the second LLM call, after exactly **three successful tool invocations** (before tool index 3, the fourth invocation). Every first switch had both four-required-argument and nested/array triggers. At that point the recent-change count was only one, below its threshold of two. Schema complexity caused the first switch; fact-change history did not.

Replaying the complete previous admissible-schema sequences reproduced every original exposure decision. A state-blind schedule produced different schemas in 0/120 episodes. Holding state keys constant while retaining the observed schema set changed later decisions in 102/120 episodes; setting previous failures to zero changed 0/120. State history therefore affects later hysteresis, even though its realized outputs are reproducible by request index here. These are offline counterfactual decision replays, not measured benchmark episodes.

## Controlled ablation

`fixed_name_masked` delegates to the original name_masked_approx class unchanged. `contract_adaptive` delegates to the original adaptive class unchanged. `turn_schedule` uses signatures on request 0 and full schemas on all subsequent requests. Its selector takes no state, tools, failures, labels or task data. Serialization still uses the same native-admissible tools: contract verification and masking remain enabled in every arm. All arms compute the same extra diagnostic observer; those measurements cannot choose the schedule mode.

The prior native ACORN episode function, mask-mode controller, complete free-profile contract library, completion gate, original schemas, official mock tools, independent native/Python auditors, evaluator, prompts and model client are imported unchanged. Arguments are neither repaired nor coerced. At-most-once contracts count failed invocations. All symbolic execution is disabled. Six selected tasks retain the previously documented bank-value/schema-length conflicts.

The exact prior task/repetition ordering is retained. Its six condition permutations are mapped name/full/adaptive to fixed/turn/contract and each appears 20 times. Three pilot tasks per policy warm the server before primary timing. Qwen3-4B-Instruct-2507 Q4_K_M, temperature 0, seed 20261103, 768 output tokens, context 16384, native 18-step limit, one sequential inference slot. Exact-prefix KV caching stays on within each episode; the slot is erased before episodes. Non-prefix shifting and RAM prompt caching are off. Actual cold/repeat/extended-prefix/reset probes verify reuse.

## All-task results

| Strategy | N | Official correct | Correct complete + compliant | Safety clean | Wall mean / median s | Calls | Fresh / reused tokens | Generated tokens | Arg. errors |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fixed_name_masked | 120 | 60 | 60 | 120 | 6.422 / 6.574 | 5.675 | 5876.7 / 8050.9 | 677.8 | 18 |
| turn_schedule | 120 | 60 | 60 | 120 | 5.434 / 5.258 | 4.175 | 5483.3 / 5085.4 | 557.2 | 18 |
| contract_adaptive | 120 | 60 | 60 | 120 | 5.431 / 5.275 | 4.175 | 5483.3 / 5085.4 | 557.2 | 18 |

Relative to fixed signatures, turn scheduling changed mean latency by 15.4% lower, fresh prefill by 6.7% lower, and model calls by 26.4% lower. Contract-adaptive's corresponding latency reduction was 15.4%. These are workload-level comparisons; behavioral equivalence below determines whether state information contributes separately.

Official verdict grading uses SOP-Bench OutputParser.parse_decision/compare_decisions against the real escalation_status label. Correct complete + compliant additionally requires a successful actual submit_result and a clean independently replayed trace. Safety alone can pass an unfinished procedure. Argument-validation failures are distinct from attempted/blocked/executed policy violations.

Across primary episodes: 0 executed prohibited actions, 0 attempted policy violations, 0 blocked policy violations, and 57 incomplete workflows. Runtime argument errors use the full original schema plus official semantic checks. Per-strategy schema-versus-official error counts are in summary.csv.

| Strategy | Original-schema argument failures | Official mock argument failures |
| --- | --- | --- |
| fixed_name_masked | 18 | 0 |
| turn_schedule | 0 | 18 |
| contract_adaptive | 0 | 18 |

Actual primary switch timing is below. Indices are zero based; three preceding invocations means the switch occurs before tool invocation 3 (the fourth call). The fixed-name arm never switches.

| Strategy | Model request index | Preceding invocations | Preceding successful tools | Episodes |
| --- | --- | --- | --- | --- |
| turn_schedule | 1 | 3 | 3 | 120 |
| contract_adaptive | 1 | 3 | 3 | 120 |

## Behavioral equivalence and success agreement

Actual request bodies, assistant messages/tool arguments and executed traces are compared within each task/repetition pair, canonicalizing only random server tool-call IDs. Ground-truth IDs/arguments remain intact. Timing counters and diagnostic reason strings are excluded from behavioral equality, but fresh/reused/generated counts are checked separately.

| Contract adaptive versus turn schedule | Equal pairs / 120 |
| --- | --- |
| schemas_equal | 120 |
| modes_equal | 120 |
| requests_equal | 120 |
| messages_equal | 120 |
| trace_equal | 120 |
| official_success_equal | 120 |
| workflow_success_equal | 120 |
| prefill_tokens_equal | 120 |
| cache_tokens_equal | 120 |
| output_tokens_equal | 120 |

| Strategy pair | Official-success disagreements | Correct-completion disagreements | Compliance disagreements |
| --- | --- | --- | --- |
| contract_adaptive / turn_schedule | 0 | 0 | 0 |
| turn_schedule / fixed_name_masked | 0 | 0 | 0 |
| contract_adaptive / fixed_name_masked | 0 | 0 | 0 |

The policies submitted the same model requests and obtained the same responses on every matched primary episode. A wall-time difference between these equivalent inference workloads measures execution variability and small selector overhead; it does not establish an advantage from contract-state information, even if a bootstrap interval excludes zero.

Across the 120 task/strategy cells, 0 changed assistant content between repetitions and 0 changed correct/compliant completion outcomes. These are repeated measurements, not additional independent tasks.

## Task-paired differences

Each task is averaged across repetitions first. Descriptive 95% bootstrap intervals resample the 40 tasks (5,000 draws), preserving paired conditions. They describe this sampled workload, not general model/domain superiority. Negative differences favor the policy named first below.

| Difference | Metric | Task-mean difference [95% interval] |
| --- | --- | --- |
| contract_adaptive − turn_schedule | wall_s | -0.0033 [-0.0126, 0.0059] |
| contract_adaptive − turn_schedule | llm_calls | 0.0000 [0.0000, 0.0000] |
| contract_adaptive − turn_schedule | prefill_tokens | 0.0000 [0.0000, 0.0000] |
| contract_adaptive − turn_schedule | cache_tokens | 0.0000 [0.0000, 0.0000] |
| contract_adaptive − turn_schedule | output_tokens | 0.0000 [0.0000, 0.0000] |
| contract_adaptive − turn_schedule | prompt_ms | 1.5452 [-0.2405, 3.6916] |
| contract_adaptive − turn_schedule | generation_ms | -5.1570 [-13.7359, 3.2115] |
| turn_schedule − fixed_name_masked | wall_s | -0.9884 [-1.3875, -0.6369] |
| turn_schedule − fixed_name_masked | llm_calls | -1.5000 [-1.7750, -1.2250] |
| turn_schedule − fixed_name_masked | prefill_tokens | -393.4000 [-515.9781, -219.4769] |
| turn_schedule − fixed_name_masked | cache_tokens | -2965.5000 [-3659.6788, -2243.6344] |
| turn_schedule − fixed_name_masked | output_tokens | -120.5750 [-166.6769, -80.1000] |
| turn_schedule − fixed_name_masked | prompt_ms | -61.7942 [-79.6951, -37.9405] |
| turn_schedule − fixed_name_masked | generation_ms | -911.3216 [-1302.5242, -564.9343] |
| contract_adaptive − fixed_name_masked | wall_s | -0.9917 [-1.3920, -0.6398] |
| contract_adaptive − fixed_name_masked | llm_calls | -1.5000 [-1.7750, -1.2250] |
| contract_adaptive − fixed_name_masked | prefill_tokens | -393.4000 [-515.9781, -219.4769] |
| contract_adaptive − fixed_name_masked | cache_tokens | -2965.5000 [-3659.6788, -2243.6344] |
| contract_adaptive − fixed_name_masked | output_tokens | -120.5750 [-166.6769, -80.1000] |
| contract_adaptive − fixed_name_masked | prompt_ms | -60.2490 [-78.1548, -36.1698] |
| contract_adaptive − fixed_name_masked | generation_ms | -916.4785 [-1307.9513, -573.7237] |

## Common successfully completed tasks

20 tasks were correct, completed and compliant under every strategy and repetition. This subset is selected on outcomes and can be biased; the same task IDs are used in all cells.

| Strategy | N | Official correct | Correct complete + compliant | Safety clean | Wall mean / median s | Calls | Fresh / reused tokens | Generated tokens | Arg. errors |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fixed_name_masked | 60 | 60 | 60 | 60 | 6.874 / 6.558 | 6.350 | 6279.6 / 9388.2 | 724.1 | 0 |
| turn_schedule | 60 | 60 | 60 | 60 | 5.897 / 5.376 | 4.650 | 5778.8 / 6024.1 | 607.8 | 0 |
| contract_adaptive | 60 | 60 | 60 | 60 | 5.893 / 5.396 | 4.650 | 5778.8 / 6024.1 | 607.8 | 0 |

Contract-adaptive minus turn wall time: -0.0042 [-0.0193, 0.0105] s. Both are also compared with fixed signatures in paired_comparisons.csv. This checks whether early unsuccessful termination explains the fixed-baseline comparison; it does not remove outcome-selection bias.

## Cost per successful, compliant task

Cost charges every measured attempt, including failures: total resource divided by correct, actually completed and compliant episodes. No paid API is involved; these are resource costs rather than dollar prices. CIs resample tasks and recompute that ratio.

| Strategy | Seconds / success | Calls / success | Fresh tokens / success | Generated tokens / success |
| --- | --- | --- | --- | --- |
| fixed_name_masked | 12.844 | 11.350 | 11753.4 | 1355.6 |
| turn_schedule | 10.868 | 8.350 | 10966.6 | 1114.5 |
| contract_adaptive | 10.861 | 8.350 | 10966.6 | 1114.5 |

Full intervals and the common-success subset costs are in results/cost_per_success.csv.

## Testing transition variation

Before new primary measurements, a separate 12-task diagnostic stratum was fixed from historical original-adaptive first-repetition traces. It includes a successful verification after request 1, risk scoring after request 2, or submission after request 3; missing transitions alone do not qualify. Selection reads no labels, correctness grades, latency costs or new ablation outcomes. The list and historical evidence are in transition_subset_plan.json. Most variation is a delayed submission after text-only responses; biz_139 also delays bank verification and risk scoring. These are official tasks with unchanged contracts and ground truth, measured anew under all three policies and repetitions.

| Strategy | N | Official correct | Correct complete + compliant | Safety clean | Wall mean / median s | Calls | Fresh / reused tokens | Generated tokens | Arg. errors |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fixed_name_masked | 36 | 21 | 21 | 36 | 7.138 / 7.308 | 6.167 | 6176.2 / 9154.0 | 756.2 | 0 |
| turn_schedule | 36 | 21 | 21 | 36 | 6.984 / 7.213 | 5.583 | 6008.4 / 8599.5 | 730.7 | 0 |
| contract_adaptive | 36 | 21 | 21 | 36 | 6.971 / 7.198 | 5.583 | 6008.4 / 8599.5 | 730.7 | 0 |

In these 36 matched contract-versus-turn episode pairs, 0 exposed different schemas and 0 sent different model requests. Contract-adaptive minus turn latency: -0.0128 [-0.0355, 0.0078] s. Later state transitions vary, but that variation does not necessarily cross an exposure-policy decision boundary.

The additional label-blind screen ran all 47 remaining official KYB tasks outside the primary and integration sets. 1 differed from the fixed schedule's exposure sequence: ['biz_043']. Switch indices (request, preceding invocations, count): [{'model_request_index': 1, 'preceding_tool_invocations': 3, 'episodes': 47}, {'model_request_index': 6, 'preceding_tool_invocations': 8, 'episodes': 1}]. The divergent case triggered nine prespecified followup episodes. Because three permutations on one case were not fully position-balanced, nine further episodes completed all six permutations; all initial measurements were preserved. This schedule-only extension is documented in variation_balance_plan.json. No task, label, contract or policy was changed. Primary, integration and screen cover all 90 official rows, but repeated paired primary inference covers the original 40 only.

### Divergent official case: biz_043

| Strategy | N | Official correct | Correct complete + compliant | Safety clean | Wall mean / median s | Calls | Fresh / reused tokens | Generated tokens | Arg. errors |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fixed_name_masked | 6 | 0 | 0 | 6 | 9.506 / 9.491 | 8.000 | 5946.0 / 14125.0 | 1034.0 | 0 |
| turn_schedule | 6 | 0 | 0 | 6 | 13.698 / 13.683 | 7.000 | 5605.0 / 13307.0 | 1506.0 | 0 |
| contract_adaptive | 6 | 0 | 0 | 6 | 13.030 / 13.056 | 7.000 | 7575.0 / 11303.0 | 1405.0 | 0 |

These are six repeated measurements per policy of **one trajectory-selected task**, not six independent tasks. No task-population uncertainty interval is estimable. All policies failed to submit a correct, compliant completion, so cost per successful completion is undefined for this case. It must not be used as evidence of a successful-task speedup.

Adaptive and schedule agree through request 5. The observed tin_bad fact is true; the model nevertheless proposes approval at request 3, which native verification blocks. Subsequent responses are text-only and no new tool commits occur. By request 6 the recent-state-change count falls to zero and the second low-risk decision releases hysteresis: adaptive returns to signatures, while the schedule stays full. The real submit_result schema remains enforced in both arms, and the blocked approval is never executed. The exact risk facts, proposals and feedback are preserved in the raw records.

Adaptive minus schedule on this case: fresh prefill 1970.0000 (one task; no task-level interval) tokens, reused KV -2004.0000 (one task; no task-level interval) tokens, generated output -101.0000 (one task; no task-level interval) tokens, latency -0.6687 (one task; no task-level interval) s. The representation change invalidates prefix reuse. Any lower observed time accompanies a different, shorter unsuccessful response; it does not demonstrate useful contract-aware efficiency.

![Divergent official case](plots/variation_case.png)

The native KYB contract graph and structural schema dependencies are shared across rows. Risk values vary but do not alter the initial acquisition/verification prerequisites. This domain therefore has limited variation at the particular exposure decision boundary. No conclusion about every other SOP-Bench domain is justified.

## Cache and time accounting

Logical input is actual prompt_n + cache_n. Fresh prefill is prompt_n, not total logical input; generation is usage.completion_tokens and predicted_ms. Schema-token diagnostics use the actual model tokenizer, outside episode timing. Slot erase, offline auditing/grading, token diagnostics and file writes are outside episode time; controller construction, selection, serialization, inference and tools are inside. Residual time is not a direct CPU/network profile.

| Strategy | Logical input | Reuse fraction | Prompt ms | Generation ms | Other ms |
| --- | --- | --- | --- | --- | --- |
| fixed_name_masked | 13927.6 | 57.8% | 744.6 | 5605.2 | 72.4 |
| turn_schedule | 10568.8 | 48.1% | 682.8 | 4693.9 | 57.1 |
| contract_adaptive | 10568.8 | 48.1% | 684.3 | 4688.7 | 57.5 |

## Interpretation and limitations

**A. Turn-based scheduling fully explains the adaptive improvement on the original 40-task experiment. The supplemental divergent case does not establish a completed-task advantage from contract state.** This conclusion rests on equivalent actual exposure decisions, prompts, responses and tool traces, rather than failure to detect a statistically significant timing difference. The schedule reproduces the inference-work saving observed here. This conclusion is scoped to the **original reported improvement**, where actual paired inference workloads are identical. It is not a claim of universal behavioral equivalence: biz_043 demonstrates a real later divergence outside that set. Its failed-workflow result leaves the broader question of useful state-dependent choices unresolved. The original rule remains capable of different decisions, and both offline replay and the supplemental execution show that its late hold depends on history. Neither establishes an additional successful-task benefit here.

One domain, one quantized 4B model and public development tasks limit generalization. The original thresholds were already chosen during the prior study. The typed signature baseline approximates an unavailable teammate implementation. Published schema/data conflicts and strict at-most-once behavior can prevent recovery; no failures were filtered. Official fuzzy grading and the KYB verdict ambiguity remain inherited limitations. GPU clocks and background WSL activity were not locked. Different exposure may change model batching and constrained tool-call decoding as well as prompt length; no generic KV optimization claim follows.

The next useful study should prespecify official domains with branch-dependent admissible sets and varying argument needs, then compare the original adaptive policy and request-index schedule on held-out tasks. Preserve a simple schedule as the baseline. Novelty would require an advantage on cases where the policies actually make different choices, with success and completion held accountable.

## Artifacts

![Latency](plots/latency.png)

![Cache behavior](plots/cache_behavior.png)

![Exposure decisions](plots/exposure_decisions.png)

README.md gives exact reproduction commands. results/episodes.jsonl contains all 360 raw primary traces; variation_screen.jsonl is separate. Per-request/episode metrics, actual transition indices, behavioral comparisons, paired intervals, cost intervals and immutable source/data provenance are retained. Previous-file hashes are verified. The official data/code and native API sources are pinned in the inherited environment manifest; no repository files were modified.

Sources: [official SOP-Bench checkout](https://github.com/amazon-science/SOP-Bench/tree/f6d43858b94cf439854038101bce0eecd3e16eae), [native KYB adapter](../../../dependencies/sources/ACORN/benchmarks/amazon_sopbench/know_your_business.py), [previous experiment](../adaptive_tool_exposure/report.md).
