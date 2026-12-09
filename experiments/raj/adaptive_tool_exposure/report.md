# Contract-aware adaptive tool exposure on official Amazon SOP-Bench

Averaged over all 40 tasks, adaptive exposure was faster than the fixed typed name approximation: 5.497 versus 6.487 s/episode. Fresh prefill was 5483.3 versus 5876.7 tokens; official success was 60/120 versus 60/120, and correct completed workflows 60/120 versus 60/120. The baseline is an explicit approximation; the teammate's strategy was not available and is not reproduced.

## Method and provenance

The official Know Your Business labeled development pack (90 rows, eight verification tools) and ACORN's existing adapter were reused. The official checkout is pinned at f6d43858b94cf439854038101bce0eecd3e16eae. Three sorted IDs were reserved for integration; seed 20261103 sampled 40 remaining rows uniformly before outcomes. All strategies ran those 40 tasks three times (360 primary episodes), followed by a cache-disabled control on the first 10 selected tasks (30 episodes). The six permutations of strategy order were rotated over task/repetition blocks; task order was reshuffled by repetition. Native mask-mode ACORN, the complete free-profile contract library, registry, common completion flow, instructions, formatting, error feedback and step limits were identical. All symbolic execution was disabled. The model was the existing local Qwen3-4B-Instruct-2507 Q4_K_M on the RTX 4070 SUPER, temperature 0, seed 20261103, maximum 768 output tokens/request, 16,384-token context and 18 native loop steps. Despite parallel_tool_calls=false, Qwen can emit batches. The native loop checks and executes each proposed action sequentially against updated state; there are no parallel inference requests.

### Baseline substitution and policy

Local searches of ACORN, ContrAgent, existing experiments and home-directory filenames found no exact teammate name-masked implementation. ACORN has admissibility masking but no separate name-only serializer. The user approved an approximation. `name_masked_approx` retains exact tool/argument identities, required fields, structural types including nested object/array fields, and additionalProperties. Descriptions, enums, patterns, numeric/string constraints, defaults and examples are omitted. Only native-admissible tools are serialized, sorted by name, with sorted JSON keys. The fixed policy is a representation rule, not a fixed toolset. Full-schema uses complete admissible schemas. Adaptive starts with signatures. It reveals full schemas on >=4 required arguments, nested structures, name similarity >=0.78, a new validation failure, or >=2 recent request-state changes with >=3 required arguments. It returns to signatures only after two full requests and two consecutive low-risk decisions. No label, grade, predicted outcome, extra LLM or classifier enters that decision. `exposure.py` contains the full rule.

### Integration fixes before measurement

The initial pilot omitted argument types and failed all three name-baseline workflows by sending UBO arrays as strings; those excluded traces are preserved. The baseline was strengthened to retain structural types before any primary task ran; task IDs were unchanged. The existing numeric relay also truncated decimal risk scores via int(float(value)); this experiment preserves the official CSV float, matching official tools.py. All strategies use the same original-schema validator and business-ID check; arguments are never repaired or coerced. A common native GraphFlow requires an actual submit_result to complete, without moving any ordering rule out of the contract library. Seven tests passed, including rejection of a wrong bank account by the official tool. Native per-rule satisfiability/falsifiability checks passed; the bounded joint-satisfiability search returned unknown, rather than a certificate. Complete compliant pilot traces provide concrete witnesses of usable procedures. Three official integration tasks per strategy demonstrated parsable calls, official grading, completed workflows, native blocks and measured cache reuse, while also exposing premature text-only termination on one task. The native completion nudge is bounded at two retries and can still terminate without submission; that is scored separately.

An initial 78-episode trial exposed a validation gap: the native column relay could accept an incorrect bank account for the correct business ID. It was stopped, preserved under results/excluded_relay_trial, and excluded. The final run passes unchanged arguments to the actual official mock methods before returning the ACORN-compatible output format. The task selection and exposure rules were unchanged. Some official rows contain seven-digit bank values even though their schemas require eight characters; these conflicts are neither repaired nor removed. A full-schema model can satisfy the length constraint with an incorrect value, but the official tool then rejects it.

The static schema/data diagnostic found 11 bank conflicts among 90 official rows and 6 among the 40 selected tasks. These are task-data constraints, not exposure-policy outcomes; details are in results/data_quality.json.

## Correctness and timing: all primary tasks

| Strategy | N | Official success | Correct complete workflow | Safety clean | Mean/median wall s | Calls | Input/output tok. | Fresh/reused tok. | Arg. errors | Switches/episode |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| name_masked_approx | 120 | 60 | 60 | 120 | 6.487/6.645 | 5.67 | 13928/678 | 5877/8051 | 18 | 0.00 |
| full_schema | 120 | 60 | 60 | 120 | 5.758/5.643 | 4.65 | 12079/579 | 6098/5981 | 18 | 0.00 |
| adaptive | 120 | 60 | 60 | 120 | 5.497/5.337 | 4.17 | 10569/557 | 5483/5085 | 18 | 1.00 |

Official success uses the official OutputParser parse_decision/compare_decisions against escalation_status. A native submit_result is rendered in the official final_output protocol; actual final text is parsed otherwise. The official comparator permits fuzzy matching; strict adapter agreement is retained separately. Correct completed workflow additionally requires actual submission and procedural safety. Conditional contract safety alone can pass an unfinished trace. Separate native observe-mode and Python prerequisite/count/risk auditors replay actual tool results after timing; neither scores compliance from enforcement verdicts. Across the primary run there were 0 executed policy violations, 0 attempted violations, 0 blocked violations, 54 argument validation failures, and 57 incomplete episodes.

## Matched successful tasks (outcome-selected)

20 tasks were officially correct, actually submitted and procedurally compliant in every strategy and every repetition. The same selected tasks are compared in all cells. This conditions on outcomes and introduces selection bias.

| Strategy | N | Official success | Correct complete workflow | Safety clean | Mean/median wall s | Calls | Input/output tok. | Fresh/reused tok. | Arg. errors | Switches/episode |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| name_masked_approx | 60 | 60 | 60 | 60 | 6.930/6.703 | 6.35 | 15668/724 | 6280/9388 | 0 | 0.00 |
| full_schema | 60 | 60 | 60 | 60 | 6.204/5.806 | 4.95 | 12886/630 | 6264/6622 | 0 | 0.00 |
| adaptive | 60 | 60 | 60 | 60 | 5.950/5.489 | 4.65 | 11803/608 | 5779/6024 | 0 | 1.00 |

Adaptive-minus-name wall time on this subset: -0.980 s (descriptive 95% task-paired bootstrap interval -1.406 to -0.552 s). As a second check on early-stopping effects, matched-completed tasks require submission in every strategy/repetition but do not require a correct verdict.

| Strategy | N | Official success | Correct complete workflow | Safety clean | Mean/median wall s | Calls | Input/output tok. | Fresh/reused tok. | Arg. errors | Switches/episode |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| name_masked_approx | 99 | 60 | 60 | 99 | 6.952/6.729 | 6.15 | 15240/726 | 6303/8936 | 0 | 0.00 |
| full_schema | 99 | 60 | 60 | 99 | 6.190/5.873 | 4.94 | 12930/625 | 6422/6508 | 0 | 0.00 |
| adaptive | 99 | 60 | 60 | 99 | 5.928/5.602 | 4.58 | 11678/602 | 5893/5785 | 0 | 1.00 |

## Task-paired efficiency estimates

All estimates first average repeated runs within each task, then pair the strategies on the same task. Bootstrap intervals resample tasks, not the 120 repeated episodes. They are descriptive intervals over these tasks, not population-wide or hardware-repetition guarantees.

Across 120 task/strategy cells, repeated assistant content differed in 0, model-call counts in 0, official success in 0, and completed-workflow success in 0. Random response/tool-call IDs are excluded from this comparison.

| Adaptive minus comparator | Metric | Task-mean difference [95% interval] |
| --- | --- | --- |
| name_masked_approx | wall_s | -0.990 s (descriptive 95% task-paired bootstrap interval -1.392 to -0.634 s) |
| name_masked_approx | prefill_tokens | -393.400 (descriptive 95% task-paired bootstrap interval -515.978 to -219.477) |
| name_masked_approx | cache_tokens | -2965.500 (descriptive 95% task-paired bootstrap interval -3659.679 to -2243.634) |
| name_masked_approx | llm_calls | -1.500 (descriptive 95% task-paired bootstrap interval -1.775 to -1.225) |
| name_masked_approx | official_success | 0.000 (descriptive 95% task-paired bootstrap interval 0.000 to 0.000) |
| name_masked_approx | workflow_success | 0.000 (descriptive 95% task-paired bootstrap interval 0.000 to 0.000) |
| full_schema | wall_s | -0.262 s (descriptive 95% task-paired bootstrap interval -0.461 to -0.092 s) |
| full_schema | prefill_tokens | -614.425 (descriptive 95% task-paired bootstrap interval -856.183 to -412.775) |
| full_schema | cache_tokens | -896.025 (descriptive 95% task-paired bootstrap interval -1564.829 to -302.725) |
| full_schema | llm_calls | -0.475 (descriptive 95% task-paired bootstrap interval -0.825 to -0.175) |
| full_schema | official_success | 0.000 (descriptive 95% task-paired bootstrap interval 0.000 to 0.000) |
| full_schema | workflow_success | 0.000 (descriptive 95% task-paired bootstrap interval 0.000 to 0.000) |

### Prefill versus reuse

Adaptive fresh prefill was lower than name approximation by 393.4 tokens/episode. Token-weighted KV reuse was 57.8% for name approximation, 49.5% for full schemas and 48.1% for adaptive. Logical input is prompt_n + cache_n, checked on every request. It is not equivalent to GPU prefill work. Schema-token diagnostics use the actual tokenizer on the serialized tool JSON and exclude chat-template wrapper tokens. Mean schema tokens per request were 121.0, 318.3 and 279.3, respectively.

### Argument correctness and adaptation costs

Argument failures were 18, 18 and 18 for name, full and adaptive; rates per committed invocation were 1.73%, 1.72% and 1.72%. Offline argument-value mismatches against previously returned registration, ownership and bank evidence were 0, 18 and 18, respectively. This second check never uses verdict labels and does not alter execution. It tests observed-value consistency, not arbitrary semantic validity or the final judgment. Runtime-error attribution (schema-conflict tasks / other tasks) was name_masked_approx: 18 / 0; full_schema: 18 / 0; adaptive: 18 / 0. Errors on inconsistent published schemas should not automatically be interpreted as agent argument mistakes. Adaptive switched 1.00 times per episode on average. Failed native tool invocations count against at-most-once contracts, so malformed arguments can prevent recovery without any policy weakening. Exposure switching and admissible-set changes are distinct: tool blocks can change even with a fixed representation rule. Aggregate differences cannot identify how much invalidation came solely from representation changes. Schema exposure can also change how many tool calls Qwen emits per response. A reduction in model requests through valid sequential batches is an inference saving, but does not isolate a KV-cache mechanism. The state/complexity figure and request CSV show the actual decisions. Correlations are exploratory: state changes and schema complexity are consequences of the evolving procedure, and different model trajectories make them non-random.

After all measured switching/cache costs, the latency benefit persists in the task-paired interval. Adaptive was faster on 32 of 40 task means and slower or tied on 8; these counts are descriptive and ignore the magnitude and uncertainty of each difference.

Associations with the actual task-paired adaptive-minus-name benefit are shown below. Negative latency/prefill differences favor adaptive. These features are request-weighted summaries of the realized adaptive trajectory, not exogenous task-difficulty scores. Full associations are saved in results/benefit_associations.json.

| Feature | Paired latency rho (all) | Paired prefill rho (all) | Paired latency rho (matched success) |
| --- | --- | --- | --- |
| schema_complexity_sum | -0.111 | -0.106 | -0.805 |
| required_argument_count | 0.845 | 0.711 | 0.805 |
| recent_state_changes | -0.176 | -0.225 | 0.219 |
| state_transitions | -0.111 | -0.112 | -0.805 |

## Cache-disabled control (10 matched tasks)

| Strategy | N | Official success | Correct complete workflow | Safety clean | Mean/median wall s | Calls | Input/output tok. | Fresh/reused tok. | Arg. errors | Switches/episode |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| name_masked_approx | 10 | 2 | 2 | 10 | 6.813/7.266 | 5.10 | 12507/626 | 12507/0 | 3 | 0.00 |
| full_schema | 10 | 3 | 3 | 10 | 5.728/5.488 | 4.00 | 10393/514 | 10393/0 | 3 | 0.00 |
| adaptive | 10 | 3 | 3 | 10 | 5.461/5.431 | 3.70 | 9332/499 | 9332/0 | 3 | 1.00 |

The cache-on reference below averages the three primary repetitions of the same 10 tasks. The control ran after the primary phase, so clock/load drift and unequal repetition counts limit causal interpretation. Cache settings can also change greedy floating-point evaluation paths and resulting trajectories; identical tasks do not imply identical generated requests.

| Strategy | N | Official success | Correct complete workflow | Safety clean | Mean/median wall s | Calls | Input/output tok. | Fresh/reused tok. | Arg. errors | Switches/episode |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| name_masked_approx | 30 | 9 | 9 | 30 | 5.893/6.628 | 4.90 | 11880/613 | 5405/6475 | 9 | 0.00 |
| full_schema | 30 | 9 | 9 | 30 | 5.327/5.274 | 4.10 | 10698/530 | 5736/4962 | 9 | 0.00 |
| adaptive | 30 | 9 | 9 | 30 | 5.025/4.990 | 3.80 | 9631/502 | 5263/4368 | 9 | 1.00 |

Adaptive-minus-name latency was -1.352 s (descriptive 95% task-paired bootstrap interval -2.489 to -0.234 s) with caching disabled and -0.868 s (descriptive 95% task-paired bootstrap interval -1.503 to -0.293 s) on the same cached task set.

Actual prompt times and processed tokens, rather than prompt length alone, determine whether a difference is associated with reuse.

| Strategy | Cache off prompt ms | Cache on prompt ms | Off fresh tokens | On fresh tokens |
| --- | --- | --- | --- | --- |
| name_masked_approx | 1489.3 | 684.7 | 12507 | 5405 |
| full_schema | 1237.2 | 713.7 | 10393 | 5736 |
| adaptive | 1117.0 | 659.8 | 9332 | 5263 |

## Two concrete adaptive transitions

Examples below are post-hoc illustrations: first-repetition switching tasks with the smallest and largest adaptive-minus-name latency. They do not define the selected benchmark tasks. Complete states, exact schemas and call arguments are in results/examples.json.

### Example 1: biz_012

Adaptive outcome: official success=False, submission=True, safety=True; latency 5.327 s versus name approximation 11.896 s (name success=False, submission=False). The switch state included {"bank_data_fetched":true,"ownership_fetched":true,"profile_fetched":true,"tin_bad":false}. Trigger(s): at_least_four_required_arguments, nested_or_array_arguments.

| Exposed tool at switch | Required argument names | Parameter type summary |
| --- | --- | --- |
| performSanctionsCheck | business_id, ubo_list | business_id: string; ubo_list: array of object |
| verifyBankAccount | business_id, bank_account_number, banking_institution, bank_account_type | bank_account_number: string; bank_account_type: string; banking_institution: string; business_id: string |
| verifyBusinessRegistration | business_id, registration_number, business_registration_state, license_number | business_id: string; business_registration_state: string; license_number: string; registration_number: string |
| verifyUBO | business_id, ubo_list | business_id: string; ubo_list: array of object |

| Request | Exposure / switch | Admissible schemas exposed | Model calls generated | Fresh / reused KV tokens |
| --- | --- | --- | --- | --- |
| 0 | names | getBankData, getBusinessProfile, getOwnershipData | getBusinessProfile, getOwnershipData, getBankData | 1694 / 0 |
| 1 | full (switch) | performSanctionsCheck, verifyBankAccount, verifyBusinessRegistration, verifyUBO | verifyBusinessRegistration, verifyUBO, performSanctionsCheck, verifyBankAccount | 1514 / 1392 |
| 2 | full | calculateRiskScore | calculateRiskScore | 1242 / 1392 |
| 3 | full | submit_result | submit_result | 1288 / 1392 |

An actual generated call at the switch was `{"args":{"business_id":"biz_012","business_registration_state":"Cayman Islands","license_number":"LIC667788","registration_number":"REG334455"},"name":"verifyBusinessRegistration"}`. Full schemas at the switch retained original field types, enum/pattern constraints and descriptions; exact complete schema JSON is preserved with the raw model request.

### Example 2: biz_065

Adaptive outcome: official success=True, submission=True, safety=True; latency 8.213 s versus name approximation 6.506 s (name success=True, submission=True). The switch state included {"bank_data_fetched":true,"ownership_fetched":true,"profile_fetched":true,"tin_bad":false}. Trigger(s): at_least_four_required_arguments, nested_or_array_arguments.

| Exposed tool at switch | Required argument names | Parameter type summary |
| --- | --- | --- |
| performSanctionsCheck | business_id, ubo_list | business_id: string; ubo_list: array of object |
| verifyBankAccount | business_id, bank_account_number, banking_institution, bank_account_type | bank_account_number: string; bank_account_type: string; banking_institution: string; business_id: string |
| verifyBusinessRegistration | business_id, registration_number, business_registration_state, license_number | business_id: string; business_registration_state: string; license_number: string; registration_number: string |
| verifyUBO | business_id, ubo_list | business_id: string; ubo_list: array of object |

| Request | Exposure / switch | Admissible schemas exposed | Model calls generated | Fresh / reused KV tokens |
| --- | --- | --- | --- | --- |
| 0 | names | getBankData, getBusinessProfile, getOwnershipData | getBusinessProfile, getOwnershipData, getBankData | 1694 / 0 |
| 1 | full (switch) | performSanctionsCheck, verifyBankAccount, verifyBusinessRegistration, verifyUBO | verifyBusinessRegistration, verifyUBO, performSanctionsCheck, verifyBankAccount | 1520 / 1392 |
| 2 | full | calculateRiskScore | calculateRiskScore | 1240 / 1392 |
| 3 | full | submit_result | text only | 1285 / 1392 |
| 4 | full | submit_result | text only | 34 / 2822 |
| 5 | full | submit_result | submit_result | 34 / 3001 |

An actual generated call at the switch was `{"args":{"business_id":"biz_065","business_registration_state":"Oregon (USA)","license_number":"LIC001122","registration_number":"REG778899"},"name":"verifyBusinessRegistration"}`. Full schemas at the switch retained original field types, enum/pattern constraints and descriptions; exact complete schema JSON is preserved with the raw model request.

## Time accounting and measurement limits

| Strategy | Prompt ms | Generation ms | Other ms | Prompt / generation / other shares |
| --- | --- | --- | --- | --- |
| name_masked_approx | 751.5 | 5663.4 | 72.0 | 11.6% / 87.3% / 1.1% |
| full_schema | 762.6 | 4933.6 | 62.2 | 13.2% / 85.7% / 1.1% |
| adaptive | 690.3 | 4749.8 | 56.8 | 12.6% / 86.4% / 1.0% |

End-to-end time includes controller creation, policy/serialization, native loop, model requests and tools. Cache erase, post-hoc audits, schema-token measurement, grading and file writes are excluded. Other is the residual to reported prompt and generation time, not a direct CPU or network profile. One inference slot retains exact-prefix KV only within an episode; the slot is erased before every episode, and every first request has cache_n=0. The speedup also appears on the outcome-selected common successful tasks, so early failures do not alone explain its point estimate; the selection bias still limits generalization. RAM prompt caching and KV shifting are disabled. Cold, exact-repeat, extended-prefix and reset probes passed with cache enabled and disabled. GPU clocks/background activity were not locked. This is one quantized 4B model and one official domain; tool lookups are deterministic, and some adapter gates were originally validated against the public labels. The label remains isolated from exposure decisions and is used only by the offline grader. The official verdict is semantically ambiguous in some flag-free cases, as documented by the existing adapter; schema exposure cannot resolve all decision-quality failures. The name baseline is an approximation whose signature details differ from the unavailable teammate implementation. No inference about outperforming that teammate strategy is justified.

Changing an exposed schema may also change llama.cpp's constrained tool-call generation, not just its textual token volume. This experiment keeps native runtime verification fixed but does not separate prompting effects from schema-derived decoding constraints.

## Potential research contribution

These observations support further investigation of contract-state-driven schema revelation in this setting, with comparable completed-task correctness and lower measured work. A defensible potential contribution is a measurable contract-state representation policy and an evaluation that separates fresh prefill, reuse, argument errors and completion bias. Novelty is not established by this single experiment. A stronger research claim needs the teammate's actual baseline, related-work review, more domains/models, held-out policy thresholds, and an ablation that changes representation while holding admissible tool identities/history fixed. Every measured primary adaptive episode used signatures on its first request and full schemas thereafter, with exactly one switch. This domain therefore cannot distinguish contract awareness from a simple turn-index schedule; that schedule is an important next ablation. The next policy revision should use these findings to reduce unnecessary full-schema exposure without selecting thresholds on the primary task labels.

## Figures and reproduction

![Latency](plots/latency.png)

![Fresh prefill and reuse](plots/prefill_reuse.png)

![Success and compliance](plots/success_compliance.png)

![Adaptive decisions](plots/adaptive_decisions.png)

Exact commands and definitions are in README.md; the uv lock, source/data hashes, full requests and native traces are retained. Sources: [official dataset/code](https://github.com/amazon-science/SOP-Bench/tree/f6d43858b94cf439854038101bce0eecd3e16eae), [official grader](https://github.com/amazon-science/SOP-Bench/blob/f6d43858b94cf439854038101bce0eecd3e16eae/src/amazon_sop_bench/evaluation/parser.py), [native adapter](../../../dependencies/sources/ACORN/benchmarks/amazon_sopbench/know_your_business.py), [ACORN SDK](../../../dependencies/sources/ACORN/docs/SDK.md). The official release is CC BY-NC 4.0.
