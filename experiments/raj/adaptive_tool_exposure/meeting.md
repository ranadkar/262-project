# Advisor meeting: adaptive tool exposure

**Question:** Can contract-aware schema revelation beat a fixed name-masked representation while preserving official success and procedural completion?

**Method:** 40 official Know Your Business tasks, three strategies, three repetitions (360 primary episodes), plus 30 cache-off control episodes. Same local Qwen3-4B Q4_K_M, native mask-only ACORN and full contracts; one exact-prefix-cached slot reset between episodes. Name baseline is an explicitly labeled typed-signature approximation; teammate code was unavailable.

| Strategy | Official success | Correct completed | Mean wall s | LLM calls | Fresh/reused tok. | Arg. errors |
| --- | --- | --- | --- | --- | --- | --- |
| name_masked_approx | 60/120 | 60/120 | 6.487 | 5.67 | 5877/8051 | 18 |
| full_schema | 60/120 | 60/120 | 5.758 | 4.65 | 6098/5981 | 18 |
| adaptive | 60/120 | 60/120 | 5.497 | 4.17 | 5483/5085 | 18 |

**Findings**

- Adaptive-minus-name mean latency: -0.990 s (descriptive 95% task-paired bootstrap interval -1.392 to -0.634 s).
- Adaptive reduced fresh prefill by 393 tokens/episode; reuse fractions were 57.8% name and 48.1% adaptive.
- Argument errors: 18 name, 18 full, 18 adaptive. Executed prohibited actions: 0. Conditional safety alone does not imply completion.
- Matched correct-and-complete subset: 20 outcome-selected tasks; adaptive-minus-name latency -0.980 s (descriptive 95% task-paired bootstrap interval -1.406 to -0.552 s).

**Limitations:** one model/domain; three repeated measurements per task, not 120 independent tasks. Approximate teammate baseline; all six selected schema/data-conflict tasks produced argument failures. Strict native at-most-once rules can make failures unrecoverable. Cache-off control ran later. Every primary adaptive episode switched once after the first request, so contract awareness is not distinguished from a turn-based schedule.

**Contribution / next step:** The results justify broader validation, not a general superiority or novelty claim. Test a simple turn-based schedule and representation-only ablations, obtain the teammate implementation, and validate on other domains with held-out thresholds.

[Full report](report.md) · [Latency](plots/latency.png) · [Prefill/reuse](plots/prefill_reuse.png)
