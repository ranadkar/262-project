# Advisor update: adaptive exposure ablation

**Question:** Does contract-state-aware exposure outperform signatures on the first model request and full schemas thereafter?

**Method:** 40 unchanged official KYB tasks × 3 policies × 3 repetitions = 360 fresh episodes. Same local Qwen, native mask-only ACORN, complete contracts, tools, official grader and exact-prefix cache. Balanced prior task/condition order; warm server; cold cache at each episode. Additional 47-row screen, a prespecified 12-task historical-transition stratum, and 18 order-balanced followup episodes on one divergent official case (six repetitions, one task).

| Strategy | Correct complete | Mean wall s | Calls | Fresh / reused tokens | Generated tokens |
| --- | --- | --- | --- | --- | --- |
| fixed_name_masked | 60/120 | 6.422 | 5.675 | 5877 / 8051 | 678 |
| turn_schedule | 60/120 | 5.434 | 4.175 | 5483 / 5085 | 557 |
| contract_adaptive | 60/120 | 5.431 | 4.175 | 5483 / 5085 | 557 |

**Findings**

- Prior first switches: all 120 at request 1 after three tools, triggered by schema complexity. Explicit state history affects later holds, not the first switch.
- Contract versus schedule: identical model requests in 120/120 pairs and identical executed traces in 120/120. Latency difference: -0.0033 [-0.0126, 0.0059] s; equivalent workloads cannot establish a state-information advantage from timing noise.
- Historical transition stratum: 0 schema differences in 36 pairs. Additional screen: 1/47 divergent sequences. biz_043 returns to signatures at request 6; all policies fail completion in its balanced six-repetition diagnostic.
- Common correct/compliant subset: 20 outcome-selected tasks. Prohibited executions: 0. Cost per success includes unsuccessful attempts.

**Conclusion A: Turn-based scheduling fully explains the adaptive improvement on the original 40-task experiment. The supplemental divergent case does not establish a completed-task advantage from contract state.**

**Limits / next step:** one domain/model; three repetitions are not independent tasks; typed name approximation; six schema-conflict tasks. Evaluate branch-dependent official domains and held-out policies against the fixed schedule before claiming a contract-state contribution.

[Report](report.md) · [Latency](plots/latency.png) · [Cache](plots/cache_behavior.png) · [Decisions](plots/exposure_decisions.png)
