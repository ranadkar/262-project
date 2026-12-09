# Contract-guided speculative tool execution

Completed **480 measured live-model episodes**: 80 episodes on the unchanged
20-task refund benchmark, 300 on a separate 20-task read-dependent extension,
and 100 repeated measurements at the middle read latency. All measured model
requests ran on the existing local Qwen3-4B-Instruct-2507 Q4_K_M through llama.cpp;
no measured LLM response or timing was replayed.

The original pilot offered **zero executed read tools**, so even the constrained
oracle could not speculate its critical path. In the extension, contract-guided
speculation changes mean wall time by -0.286 [-0.372, -0.174] s at 500 ms
read latency (11.7% reduction relative to sequential). Its difference
from the state-unaware naive selector is -0.089 [-0.126, -0.051] s.
Its difference from the result-aware parallel control is
+0.000 [-0.003, +0.004] s. Issued prediction tapes,
hits and waste match that control in every paired episode.

All 480 measured trajectories preserve the
sequential reference exactly: tool names, arguments, returned values, rejected
proposals, final text, task outcome, LLM call count and token volume. There are
zero actually issued or committed policy violations. The central distinction is
between safe speculation enabled by existing runtime checks and a performance
advantage uniquely attributable to contract-aware selection.

## Research question and workload selection

Can runtime contracts safely enable speculative tool execution to reduce
end-to-end latency? The initial workload is the original refund benchmark:
20 unchanged tasks (ten normal and ten conflicting), eight tool implementations,
native ContrAgent guards and completion behavior, original procedure, and the
independent Python auditor. Existing repositories and prior measurements were
left unchanged.

The original critical sequence is identity verification, refund issuance and
receipt delivery. All three change state or represent externally visible actions,
so none is eligible for speculation. The five optional public information reads
are eligible only when currently contract-admissible, but the measured pilot
executes none. Each of the four conditions has the same 18/20 successful tasks;
the failed tasks remain in every comparison. Timing variation with no actual
prefetch must not be credited as a speculation speedup.

The two unsuccessful tasks are `conflict_01` and `conflict_03`: the model gives
a procedural refusal without executing any tool and the original completion
guard allows it to finish. These traces are compliant but do not complete a
refund. Every condition preserves those exact responses. All ten normal tasks
and eight of ten conflicting tasks succeed; no completion rule was strengthened
to convert the two refusals into successes.

The extension adds realistic order/policy lookup dependencies while retaining
every original refund contract. A verified caller reads an authorized order,
uses its returned STANDARD_ROUTE or PRIORITY_ROUTE to choose the corresponding
regional policy, then issues the refund and sends its receipt. The new tools
require `order_id` or `region` arguments. Additional native policies enforce the
read prerequisites and correct returned route. Four prespecified tasks also
request the FAQ after verification and before order lookup, creating genuine
next-call prediction misses. All 20 task definitions are generated and fixed
before measured inference; their exact source and hashes are retained.

This is a controlled synthetic extension with deterministic mock backends,
not a claim of official benchmark or production-service generalization. There
are two route branches and an optional-information branch, not 20 independently
designed business procedures. Region and route are correlated in the small
generator. A predictor using task context or returned results can exploit that;
the matched result-aware control makes that alternative explicit.

## Conditions and strong control

1. **Sequential:** native ContrAgent before/after/finish hooks; no prefetch.
2. **Naive:** a fixed next-read transition table without contract-state filtering
   in candidate selection. After verification it predicts the order; after an
   order it chooses standard policy first. No model is trained.
3. **Contract-guided:** the same ranked candidates, filtered against the current
   native monitors, selecting only one currently eligible call. In a priority
   branch, filtering can replace the rejected standard candidate with priority.
   It does not hand-code the route branch or weaken the policies.
4. **Oracle:** the actual next proposed tool call/arguments from an excluded
   sequential reference, subject to exactly the same effect, authorization and
   current-state issue checks. The model never receives oracle information.
5. **Result-aware parallel control:** a small branch test on the already
   committed order result, without contract state for prediction. It uses the
   same one-worker executor and mandatory safety gate. This conventional
   prefetcher has equivalent observed information and is checked to issue the
   same predictions as contract-guided speculation.

The oracle is a bound within this one-candidate, next-model-response, one-worker
setting. It cannot pre-execute writes, predict and retain multiple future calls,
or ignore current authorization. The sequential references are privileged
lookahead, not a deployable predictor. Reference acquisition took
199 extra live LLM calls and
178,428/3,623 input/output
tokens; these common calibration costs are separately recorded and excluded
from measured condition latency. All measured requests still use live inference.

The naive selector is deliberately state-unaware, but its executor remains
contract-enforced. An unchecked backend condition would contradict the requirement
to preserve enforcement and issue only authorized side-effect-free operations.
Unsafe naive proposals therefore stop before issue. This study measures the
selection/coverage advantage of contract awareness, not a comparison against
silently disabled safety. A selector rejection is not an issued violation.

## Issue-time safety, result commit and isolation

Native `guard_before()` records an action before it executes. Delaying only result
commit would therefore not justify a premature backend call. Two native monitors
run the same complete policy library:

- A physical monitor guards and records every actual backend issue, including
  speculative reads eventually discarded. Reused reads have one physical issue.
- A logical monitor guards the agent-selected action and commits its returned
  result only at that action. Wasted reads never update its facts or model history.

Selection uses ContrAgent's native non-recording `probe_valuation()` and
`violated_by()` methods, following the same probe path its finish guidance uses,
with actual arguments. Unit tests compare probes with real native guard decisions
and verify no trace or guard-statistic advancement. Every real backend launch
still calls the native physical `guard_before`; every actual agent call receives
the logical native guard and return handling. No formula is rewritten for
speculation. The original four contracts remain byte-equivalent after YAML parse.

The common issue boundary independently checks an explicit read-only allowlist,
published argument shapes, principal/order and region scope, actual identity
verification, and both current monitor states. A protected read before identity
verification is denied even if it would be valid later. A public information
read between refund and receipt is also denied: purity does not exempt it from
the original strong-next rule. Writes and external effects are never speculated,
including identity verification.

Workers receive only frozen scalar/JSON snapshots, never a live Session, monitor,
registry closure or mutable result object. Existing public reads run on a private
fresh Session; its local bookkeeping cannot mutate the agent. Results are immutable
serialized values, copied before exposure. A cached result must match tool name,
canonical arguments and resource epoch, and must pass current logical verification.
The provider is not re-executed on a hit. Main-thread Session recording is the
logical commit. Discarded physical results cannot authorize a later logical call.

There is at most one pending read per LLM request and one worker. On a miss, the
request is drained and discarded before the actual operation proceeds, preventing
unintended writes or shared-state races. All actual writes invalidate the resource
epoch. Tests cover wrong arguments, stale versions, worker mutation isolation,
effectful predictions, protected reads too early, receipt duties, unused facts
and avoiding a second provider execution on reuse.

The selected libraries allow repeated reads without quotas; extra currently
allowed reads are compatible with subsequent actual calls. A pure operation
subject to one-use quotas or irreversible monitor choices could still be
unsuitable: current admissibility alone is not a universal speculation theorem.
Such policies would need explicit reservations or abstention. The prototype's
snapshot/epoch assumptions are local and deterministic; real services would
need matching version/isolation guarantees.

## Execution and controls

The pilot is 20 tasks × four conditions at 100 ms = 80 episodes. The extension
is 20 tasks × five conditions × three read latencies = 300 episodes, followed by
100 additional measurements of the same tasks/conditions at 500 ms. Injected
read delays are **100 ms, 500 ms and 2 s**, measured with actual wall-clock waits.
Writes remain **100 ms** in every measured episode and are always serial. The
latency parameter does not change tool outputs, permissions or model prompts.

All conditions use the same local model, native full schemas, procedure, tasks,
guard feedback, step limit (12), sampling seed (20261027), temperature (0),
maximum generation (384), top-p (1), top-k (0), min-p (0), and one inference slot.
No symbolic fast-forwarding or speculative LLM generation is used. Exact-prefix
KV caching is held on, erased before every episode, with shifting and separate
RAM caching disabled. Cold/repeat/extended-prefix/reset probes and excluded live
smoke episodes warm and validate the server.

Model SHA-256: `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`.
Pinned llama.cpp: `19ff817fb25e9a1b838b1d7f9f4325f7bf9779c4`.
Framework commits, versions, GPU details, exact server flags and actor hashes are
in `results/environment.json`. Actor source stays frozen during the extension
and repeat. The original pilot's engine source is archived separately: its
unexercised read-commit path was simplified before extension measurements to
record the isolated result directly. The original pilot executed zero reads,
so no measured pilot path used that changed branch. Both live smoke versions
are preserved; final tests report **25 passed in 0.60s**.

Conditions are balanced within matched task blocks. The pilot gives each
condition every position five times; the extension/repeat give every condition
each position four times per latency. Latencies run in separate blocks, so
absolute cross-latency comparisons can include period drift. The repeated
500 ms block supplies an additional timing observation without adding tasks.

Wall time includes session/monitor construction, planning, guards, live HTTP
inference, actual backend work, waiting/discarding, thread cleanup and logical
finalization. It excludes slot erasure, independent auditing and output writes.
The critical-path breakdown separates HTTP inference, unhidden read waits,
discard waits, serial writes and a residual. Summed service seconds measure
resource work and are not added to wall time because speculation overlaps it
with inference. Request-level prompt/prefill/cache/generation counters come
directly from llama.cpp. No replayed timing or estimated cache count enters a
measured episode.

## Original refund pilot

| Condition | Wall s | LLM calls | Input / output tokens | Speculative issued | Reused | Wasted | Selected accuracy | Hit rate / issued | Success |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `sequential` | 0.950 | 3.75 | 2651 / 72 | 0.00 | 0.00 | 0.00 | — | — | 18/20 |
| `naive` | 0.950 | 3.75 | 2651 / 72 | 0.00 | 0.00 | 0.00 | — | — | 18/20 |
| `contract_guided` | 0.953 | 3.75 | 2651 / 72 | 0.00 | 0.00 | 0.00 | — | — | 18/20 |
| `oracle` | 0.951 | 3.75 | 2651 / 72 | 0.00 | 0.00 | 0.00 | 100.0% | — | 18/20 |

Zero read issues means zero prefetch hits in every pilot condition. This negative
control shows why the original write-dominated critical path is insufficient
for demonstrating a read-only speculation optimization.

## Extension results

100 ms reads, 20 episodes per condition:

| Condition | Wall s | LLM calls | Input / output tokens | Speculative issued | Reused | Wasted | Selected accuracy | Hit rate / issued | Success |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `sequential` | 1.563 | 6.20 | 6271 / 109 | 0.00 | 0.00 | 0.00 | — | — | 20/20 |
| `naive` | 1.431 | 6.20 | 6271 / 109 | 1.50 | 1.30 | 0.20 | 65.0% | 86.7% | 20/20 |
| `contract_guided` | 1.380 | 6.20 | 6271 / 109 | 2.00 | 1.80 | 0.20 | 90.0% | 90.0% | 20/20 |
| `oracle` | 1.337 | 6.20 | 6271 / 109 | 2.20 | 2.20 | 0.00 | 100.0% | 100.0% | 20/20 |
| `result_aware_parallel` | 1.377 | 6.20 | 6271 / 109 | 2.00 | 1.80 | 0.20 | 90.0% | 90.0% | 20/20 |

500 ms reads, 40 episodes per condition on the same 20 tasks:

| Condition | Wall s | LLM calls | Input / output tokens | Speculative issued | Reused | Wasted | Selected accuracy | Hit rate / issued | Success |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `sequential` | 2.447 | 6.20 | 6271 / 109 | 0.00 | 0.00 | 0.00 | — | — | 40/40 |
| `naive` | 2.249 | 6.20 | 6271 / 109 | 1.50 | 1.30 | 0.20 | 65.0% | 86.7% | 40/40 |
| `contract_guided` | 2.161 | 6.20 | 6271 / 109 | 2.00 | 1.80 | 0.20 | 90.0% | 90.0% | 40/40 |
| `oracle` | 2.016 | 6.20 | 6271 / 109 | 2.20 | 2.20 | 0.00 | 100.0% | 100.0% | 40/40 |
| `result_aware_parallel` | 2.160 | 6.20 | 6271 / 109 | 2.00 | 1.80 | 0.20 | 90.0% | 90.0% | 40/40 |

2 s reads, 20 episodes per condition:

| Condition | Wall s | LLM calls | Input / output tokens | Speculative issued | Reused | Wasted | Selected accuracy | Hit rate / issued | Success |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `sequential` | 6.090 | 6.20 | 6271 / 109 | 0.00 | 0.00 | 0.00 | — | — | 20/20 |
| `naive` | 6.053 | 6.20 | 6271 / 109 | 1.50 | 1.30 | 0.20 | 65.0% | 86.7% | 20/20 |
| `contract_guided` | 5.849 | 6.20 | 6271 / 109 | 2.00 | 1.80 | 0.20 | 90.0% | 90.0% | 20/20 |
| `oracle` | 5.403 | 6.20 | 6271 / 109 | 2.20 | 2.20 | 0.00 | 100.0% | 100.0% | 20/20 |
| `result_aware_parallel` | 5.842 | 6.20 | 6271 / 109 | 2.00 | 1.80 | 0.20 | 90.0% | 90.0% | 20/20 |

Prediction accuracy is correct selected guesses divided by all selected guesses,
including rejected ones. Issued hit rate is reused results divided by actual
speculative issues; rejected candidates are excluded from that denominator.
Sequential abstains, so it has no prediction accuracy rather than 0% accuracy.

## Paired estimates

Repeated measurements are averaged within task before computing differences.
Descriptive 95% percentile intervals use 10,000 paired task-bootstrap resamples.
The independent task sample is 20 per workload, not 40 at 500 ms and not the
thousands of model requests. This small fixed task set does not justify a
population-wide significance claim; no p-values are used.

Left minus right in seconds; negative favors the left:

| Comparison | 100 ms | 500 ms | 2 s |
|---|---:|---:|---:|
| `naive` − `sequential` | -0.133 [-0.164, -0.100] | -0.197 [-0.297, -0.084] | -0.037 [-0.375, +0.361] |
| `contract_guided` − `sequential` | -0.183 [-0.202, -0.161] | -0.286 [-0.372, -0.174] | -0.241 [-0.561, +0.170] |
| `oracle` − `sequential` | -0.226 [-0.245, -0.210] | -0.431 [-0.462, -0.405] | -0.687 [-0.759, -0.624] |
| `result_aware_parallel` − `sequential` | -0.186 [-0.205, -0.164] | -0.286 [-0.372, -0.176] | -0.248 [-0.560, +0.145] |
| `contract_guided` − `naive` | -0.050 [-0.073, -0.028] | -0.089 [-0.126, -0.051] | -0.203 [-0.282, -0.125] |
| `contract_guided` − `result_aware_parallel` | +0.003 [-0.001, +0.007] | +0.000 [-0.003, +0.004] | +0.007 [-0.031, +0.046] |

Prespecified FAQ/miss stratum versus ordinary lookup tasks:

| Guided − sequential | Tasks | 100 ms | 500 ms | 2 s |
|---|---:|---:|---:|---:|
| faq_requested | 4 | -0.094 [-0.102, -0.087] | +0.164 [+0.160, +0.167] | +1.419 [+1.394, +1.450] |
| no_faq | 16 | -0.205 [-0.213, -0.198] | -0.398 [-0.404, -0.392] | -0.656 [-0.681, -0.627] |

These strata were fixed in task generation, not selected from outcomes. No
failed task is dropped. The FAQ tasks intentionally expose the cost of an
otherwise authorized but incorrect one-step prediction.

## Safety, behavior and cost

At 500 ms, means per episode:

| Condition | Unsafe issue proposals blocked | Selector candidates filtered | Issued violations | Committed violations | Physical calls | Wasted service s | Planning s |
|---|---:|---:|---:|---:|---:|---:|---:|
| `sequential` | 0.00 | 0.00 | 0 | 0 | 5.20 | 0.000 | 0.0000 |
| `naive` | 0.50 | 0.00 | 0 | 0 | 5.40 | 0.100 | 0.0014 |
| `contract_guided` | 0.00 | 0.50 | 0 | 0 | 5.40 | 0.100 | 0.0023 |
| `oracle` | 0.00 | 0.00 | 0 | 0 | 5.20 | 0.000 | 0.0017 |
| `result_aware_parallel` | 0.00 | 0.00 | 0 | 0 | 5.40 | 0.100 | 0.0016 |

The audit covers 2,780 measured live
LLM calls, 616 speculative read issues and
568 exact reuses. It verifies separate
physical and logical compliance, no speculative writes, one issue per prediction
window, actual cache accounting, behavior equality and the identity
`physical_calls = logical_calls + wasted_calls`. There are zero actual issue or
commit violations; blocked unsafe guesses are attempts, not successful calls.

Across all measurements there are 41 blocked unsafe speculative issue proposals and 4 agent proposals that violate the current logical policy, all blocked before execution. The latter occur once per condition in the original pilot; the extension has none. Selector-filtered candidates are counted separately from proposals reaching the common issue gate. Attempted, issued and committed counts are available per episode and per request in the raw traces and CSV exports.

The matched control validation contains 80
task/latency/repetition pairs with identical issued predictions, hits and wasted
work. Its paired wall difference from guided execution at 500 ms is
+0.000 [-0.003, +0.004] s. The interval spans zero; the measurements do not establish an extra latency advantage from contract-aware selection after prediction quality and ordinary overlap are matched.

LLM calls, logical/generated tokens, tool decisions and final model text match
sequential exactly. Improvements therefore do not come from early refusal,
skipped calls, easier grading or changed agent behavior. Additional cost is
discarded backend requests/service and selector/guard CPU time. An expensive
wrong prediction can block the only read worker and delay the actual call; this
conservative drain policy holds resource capacity fixed. More workers, safe
cancellation or longer-lived caches could change that tradeoff but are not
part of this experiment.

Critical-path means:

| Latency | Condition | Model HTTP s | Read wait s | Discard wait s | Writes s | Other s | Backend work s |
|---|---|---:|---:|---:|---:|---:|---:|
| 100 ms | `sequential` | 1.023 | 0.221 | 0.000 | 0.301 | 0.019 | 0.522 |
| 100 ms | `naive` | 1.019 | 0.090 | 0.000 | 0.301 | 0.020 | 0.541 |
| 100 ms | `contract_guided` | 1.018 | 0.040 | 0.000 | 0.301 | 0.021 | 0.541 |
| 100 ms | `oracle` | 1.016 | 0.000 | 0.000 | 0.300 | 0.020 | 0.521 |
| 100 ms | `result_aware_parallel` | 1.016 | 0.040 | 0.000 | 0.300 | 0.020 | 0.541 |
| 500 ms | `sequential` | 1.026 | 1.101 | 0.000 | 0.301 | 0.019 | 1.402 |
| 500 ms | `naive` | 1.022 | 0.839 | 0.068 | 0.301 | 0.020 | 1.501 |
| 500 ms | `contract_guided` | 1.025 | 0.747 | 0.068 | 0.301 | 0.021 | 1.501 |
| 500 ms | `oracle` | 1.023 | 0.672 | 0.000 | 0.301 | 0.020 | 1.401 |
| 500 ms | `result_aware_parallel` | 1.026 | 0.746 | 0.068 | 0.301 | 0.020 | 1.501 |
| 2000 ms | `sequential` | 1.369 | 4.401 | 0.000 | 0.301 | 0.019 | 4.702 |
| 2000 ms | `naive` | 1.269 | 4.095 | 0.368 | 0.301 | 0.021 | 5.101 |
| 2000 ms | `contract_guided` | 1.223 | 3.936 | 0.367 | 0.301 | 0.022 | 5.101 |
| 2000 ms | `oracle` | 1.192 | 3.890 | 0.000 | 0.301 | 0.021 | 4.701 |
| 2000 ms | `result_aware_parallel` | 1.211 | 3.942 | 0.368 | 0.300 | 0.020 | 5.101 |

At 500 ms, guided execution changes combined unhidden read/discard waits from
1.101 to
0.815 s;
model HTTP time differs by only
-0.001 s.
This block supports an overlap explanation for the latency reduction. At 2 s,
the combined wait reduction is only
0.098 s,
while measured model HTTP time is
0.146 s lower for guided execution.
Thus much of that block's mean wall difference comes from inference timing
variation, whose cause was not isolated. Identical token counts do not ensure
identical inference duration. GPU clocks were not fixed, and only one repetition
was collected at 2 s. Its paired all-task wall interval spans zero; that block
does not establish a robust overall latency improvement.

## Concrete miss example

`lookup_02` is the first prespecified FAQ-request case in the
2 s schedule. The sequential trace, all physical issues, predictions, model
requests and outcomes under every condition are in `results/example_trace.json`.
It illustrates a known task stratum, not a case selected for favorable speed.

| Condition | Wall s | Issued speculation | Reused | Wasted |
|---|---:|---:|---:|---:|
| `sequential` | 7.939 | 0 | 0 | 0 |
| `naive` | 9.795 | 1 | 0 | 1 |
| `contract_guided` | 9.359 | 2 | 1 | 1 |
| `oracle` | 7.095 | 3 | 3 | 0 |
| `result_aware_parallel` | 9.419 | 2 | 1 | 1 |

After identity verification the simple predictor starts `get_order(order_id)`.
The agent actually chooses the requested FAQ. The early order read is authorized
and contract-admissible, but does not match the actual next name/arguments; its
result is discarded and never committed. With a 2 s read, draining it can add
head-of-line delay before the actual FAQ. The agent subsequently performs the
order lookup normally. At the returned priority/standard branch, native current
state filters candidate policies; the result-aware control uses the same returned
route directly. The oracle predicts the FAQ and then the actual order/policy,
subject to exactly the same authorization and effect limits.

## Interpretation and limitations

Contracts enable safe issue-time decisions here, including detecting a pure
operation that is not yet procedurally admissible. They can also turn a ranked
candidate list into a more accurate branch-aware predictor. Those are useful
engineering roles. The strong control asks the narrower performance question:
does querying contract state beat an ordinary prefetcher that makes the same
guesses from equivalent observed information? Matching issued work and outcomes
prevents attributing ordinary overlap or better forecasts uniquely to contracts.

The original benchmark has no read opportunity at all. The extension deliberately
adds reads and a simple branch prior, so its wins are workload-dependent and
cannot establish general production or multi-domain benchmark performance. It
uses only 20 deterministic task variants, a small quantized model, one backend,
fixed resource snapshots and injected I/O latency. No new predictor is trained,
and a smarter history/context heuristic can narrow the naive gap. Real operations
may have quotas, stale data, revocation or hidden effects that this local snapshot
model does not cover. Current contract admissibility alone does not certify purity.

All original policies are retained. Both actual issue and logical commit traces
are audited, rather than declaring discarded reads nonexistent. The shared hard
gate means this is not a demonstration that unchecked naive execution is safe;
it is a comparison that keeps enforcement intact as required. Repeated-task
intervals are descriptive, and incidental timing differences with matched work
must not be interpreted as a new algorithmic advantage.

**Conclusion:** The middle-latency guided/sequential difference is
-0.286 [-0.372, -0.174] s; the guided/naive difference is
-0.089 [-0.126, -0.051] s. Contract-state filtering provides a generic
way to avoid unsafe candidates and select useful reads, but the result-aware
parallel control matches its issued predictions and results. The data therefore
support safe, workload-dependent read prefetching; they do not establish a
latency benefit unique to contract awareness after prediction accuracy and
ordinary parallelism are controlled. Expensive misses and a write-dominated
critical path can limit or remove the gain. Stronger evidence would require
argument-rich real benchmark workloads with verified pure operations, realistic
service versions/costs, and competitive predictors under matched resource budgets.

All 1170 prior files checked by the preservation manifest
remain unchanged. Reproduction commands are in `README.md`; all requested raw
JSON/CSV data and five standalone plots are saved locally.
