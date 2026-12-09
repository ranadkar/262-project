# Advisor update: SOP-Bench cache exposure generalization

Completed Customer Service: **30 official tasks, 180 primary episodes** (three
strategies, two repetitions), plus a **30-episode cache-off control** on ten matched
tasks and nine excluded pilot episodes. Official source commit:
`f6d43858b94cf439854038101bce0eecd3e16eae`. All selected-domain files match that commit.

The domain adds real argument requirements, returned session/ticket IDs,
root-cause arrays and six branching paths. Existing ACORN contracts and GraphFlow
remain complete and unchanged; every execution uses native verification. The
previous exposure class and inference/cache instrumentation were reused with
small documented domain adaptations. All inference is local.

Primary means (60 episodes per strategy):

| Strategy | Wall s | Fresh prefill | KV reuse | Official correct | Native correct + completed + compliant |
|---|---:|---:|---:|---:|---:|
| `dynamic_mask` | 5.085 | 5275 | 60.4% | 26/60 | 26/60 |
| `cumulative_tools` | 8.127 | 5368 | 78.7% | 24/60 | 22/60 |
| `fixed_append_hint` | 6.971 | 4285 | 86.6% | 30/60 | 22/60 |

Cumulative versus dynamic wall difference:
+3.041 [+1.981, +4.214] s. Append versus dynamic:
+1.886 [+0.455, +3.566] s. Brackets are descriptive 95%
task-bootstrap intervals after averaging repetitions within each of the 30 tasks.

Cumulative increases all-task wall time despite its cache behavior. The append-hint strategy
increases all-task wall time despite its cache behavior. The common completed-success subset
has 6 tasks and is explicitly outcome-selected. All-task outcomes and
generation/call-count differences are retained to expose fast-failure artifacts.

Trace compliance is 60/60 in all arms. Native completion requires the adapter’s
`submit_result` capture; the official benchmark also accepts correct final text.
The report includes a terminal-tool-evidence sensitivity analysis for this gap.

All prohibited executions were blocked. Trace compliance can still accompany an
incomplete or wrong workflow; official label accuracy and correct-completed-
compliant results are separate. Published invalid-ID schema/data conflicts and
official semantic argument rejections remain uncorrected. Automated checks:
11 passed in 0.45s; primary audit covers 1342 requests and 180 resets.
Prior repositories and results were checked unchanged.

The evidence supports a capstone contribution about the cache/behavior tradeoff and its limits. Append-only hints reduce actual fresh prefill, while cumulative exposure's higher reuse fraction does not reduce episode-level fresh prefill. Neither strategy improves all-task latency here: additional generation and model calls outweigh the cache benefit. Append-only hints improve latency on the six common completed-success tasks, but that comparison is outcome-selected. The defensible contribution is faithful measurement and an explanation of conditional gains and failures to generalize; these results do not support an unconditional acceleration claim.

Next step: test the observed tradeoff on another official domain and a stronger
local model before making a broad deployment claim. The report includes matched
cache-off controls, branch results, argument audits, a changing-admissibility
prompt trace, exact source/model hashes and all requested artifacts.
