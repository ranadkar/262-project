# Advisor update: cache-friendly ACORN tool exposure

Completed 600 matched primary episodes: five strategies × cache on/off × the
original 20 refund tasks × three repetitions. All conditions use the same native
ACORN mask-only verifier; symbolic fast-forwarding is disabled. A 20-episode
pilot, cache probes, 13 automated tests and complete request audits validated the
measurement path. Original repositories and results are unchanged.

Cache-enabled results (all 20 tasks; mean per episode):

| Strategy | Wall s | Fresh prefill | Success | Compliance |
|---|---:|---:|---:|---:|
| `dynamic_mask` | 0.748 | 1491.2 | 54/60 | 57/60 |
| `cumulative_tools` | 0.737 | 916.1 | 57/60 | 60/60 |
| `fixed_full` | 0.674 | 702.5 | 48/60 | 54/60 |
| `fixed_mutable_hint` | 0.856 | 2573.8 | 51/60 | 57/60 |
| `fixed_append_hint` | 0.690 | 918.6 | 51/60 | 57/60 |

The key mechanism is prompt placement. llama.cpp serializes native tool schemas
before the conversation. Cumulative native schemas preserve only a partial
prefix while they grow. Fixed schemas preserve history; appended system updates
retain that property, whereas rewriting an early permission line breaks it.
Append messages add 628 logical input tokens per episode on the
same-history counterfactual, despite cache reuse.

Normal-task paired append-minus-dynamic latency:
-0.050 [-0.058, -0.038] s (descriptive
95% task-bootstrap interval). Append-minus-mutable:
-0.203 [-0.216, -0.193] s.
Repetitions are averaged within task; the effective prompt sample is 20,
or 10 for the prespecified normal subset.

Prefer `cumulative_tools` for the measured effectiveness/latency tradeoff. Its normal
mean is 0.607 s versus dynamic masking's
0.667 s. The fastest all-task arm
(`fixed_full`) must be assessed alongside success because early refusal or
omitted receipts can shorten an episode. All forbidden tool proposals were
blocked; terminal receipts can still be omitted under the unchanged mask-only
completion behavior. Common-success results (12 strict tasks) are
explicitly outcome-selected.

Next research step: evaluate a shared terminal-duty guard or full ACORN routing
with the best cache-preserving exposure on longer workflows. Keep that change
separate from this exposure-only experiment. Full traces, paired estimates,
prompt examples, failure analysis and figures are in this experiment directory.

Also completed the exploratory 100-episode, cache-enabled 24-tool extension;
its separate matched results and limitations are in the report.
