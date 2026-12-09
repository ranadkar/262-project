# Contract-guided speculative tool execution

This experiment preserves the original 20-task refund benchmark and adds a
separate, controlled refund-lookup workflow. Every measured episode runs the
local Qwen3-4B-Instruct-2507 Q4_K_M model through the pinned llama.cpp server.
LLM responses are not replayed for timing. Native ContrAgent verification remains
the issue and commit boundary in every condition.

## Reproduce

From the completed experiment directory, run the complete reproduction in a
fresh sibling directory. This command copies only sources and the preservation
manifest, creates a new uv environment, starts/stops its own server, and runs the
smoke, tests, 480 measurements, analysis and final verification:

```bash
cd related/raj/contract_guided_speculation
uv run python reproduce.py --destination ../contract_guided_speculation_reproduction
```

It refuses an existing destination or an occupied port 8091. The original data
and this completed run are preserved. Choose another fresh sibling name for
subsequent reproductions. The original pilot used an earlier unexercised read
commit path; reproduction uses the final tested engine throughout and records
that fact in its own pilot provenance. Its initial/final smoke artifacts are
copies of the same final implementation's smoke, rather than the two historical
versions preserved in this completed run.

For individual steps **inside a fresh copy** under `related/raj/`:

```bash
uv sync --frozen
bash serve.sh > logs/server.log 2>&1
```

In another terminal after port 8091 is healthy:

```bash
uv run python run.py --phase smoke > logs/smoke_final.log 2>&1
cp results/smoke.json results/smoke_initial.json
uv run pytest -q > logs/tests.log 2>&1
uv run python run.py --phase pilot > logs/pilot.log 2>&1
cp results/environment.json results/environment_pilot.json
cp engine.py snapshots/engine_original_pilot.py
uv run python run.py --phase extended > logs/extended.log 2>&1
uv run python repeat_500ms.py > logs/repeat.log 2>&1
uv run python analyze.py > logs/analysis.log 2>&1
uv run python write_report.py
uv run python verify_outputs.py
```

Completed raw measured files are never overwritten. Start fresh in a new copy
under `related/raj/`, preserving the old results and deleting
only that copy's generated artifacts. Retain the source snapshots, lockfile,
original-artifact preservation manifest and existing model/server paths.
`run.py --phase pilot --resume` and `--phase extended --resume` validate completed
episode identities against the deterministic schedule and append remaining work.
They do not repair partial JSON lines. A partially written reference file must be
preserved and completed before resumption; it is not a valid full reference set.

All new builds, Python caches, logs, plots and results stay in this directory.
Both framework packages and original benchmark source are copied under
`snapshots/`. The GGUF and CUDA executable are read from [the refund experiment](../../../experiments/raj/refund_benchmark/README.md). No paid API, model training, AWS client or model download is
used. `uv.lock` pins the local environment.

## Design

- Original pilot: 20 unchanged tasks × four conditions × one latency = 80 live
  episodes. Both read/write delays are 100 ms. There are no safe executed reads
  in these trajectories, so the pilot motivates the separate extension.
- Extension: 20 tasks × five conditions × three read latencies = 300 live episodes.
  Injected read latency is 100 ms, 500 ms or 2 s. Writes have a fixed 100 ms delay.
- Repeat: the same 20 extension tasks × five conditions at 500 ms = 100 additional
  measurements. Repeats are averaged within task; they are not new prompts.

Thus there are 480 measured live episodes, 40 distinct tasks, and two repeated
measurements per extension task at the middle latency. Zero-delay sequential
reference episodes and smoke/cache probes are excluded. References provide the
oracle's privileged lookahead and exact behavior checks, never measured timing.

Task and condition ordering is fixed by seed 20261027. Williams-style orders
balance every condition in every within-task position: five times in the
four-condition pilot; four times per latency in the five-condition extension.
The extra repeat uses seed 20261117 and a separately balanced order. Latencies
run as separate blocks, so cross-latency comparisons may include period drift;
within-latency matched comparisons are the main estimates.

The four requested conditions are:

1. `sequential`: original native ContrAgent before/after/finish hooks, no speculation.
2. `naive`: a fixed next-read transition heuristic without contract-state filtering
   in its selector. The shared executor still rejects unsafe issue attempts.
3. `contract_guided`: the same ranked read candidates, filtered by current native
   monitor state before choosing a single candidate.
4. `oracle`: the actual next proposed call from a separately collected sequential
   trajectory, subject to the same effect, authorization, argument and current
   contract checks. Its output is never supplied to the model early.

The fifth, `result_aware_parallel`, is a strong control. It uses a simple branch
test on the *already committed* order result to choose the next read, without
using contract state for prediction. It has the same single-worker execution,
hard safety gate and information available as the guided selector. Analysis
checks equality of its issued prediction tape, hit counts and waste with the
guided condition for every task/latency/repetition. This isolates any benefit
beyond prediction quality and ordinary read/LLM overlap. It is not a control
that disables required safety enforcement.

## Workloads and predictors

The original tasks, eight implementations, procedure, four policies and independent
auditor are copied unchanged. `verify_identity`, `issue_refund` and `send_receipt`
are all classified as writes/external effects and never speculated, including
identity verification. The other five original tools return public read-only data.

The extension retains all four original policies and adds required argument-rich
reads: `get_order(order_id)`, then either `get_standard_policy(region)` or
`get_priority_policy(region)`, determined by the returned order route. Identity
and task scope authorize protected order access. Extra native policies require
identity before order access, the correct returned route before its policy read,
and order/policy reads before a refund. The exact original receipt and at-most-one
refund rules remain unchanged. Four prespecified tasks also request the FAQ
after verification and before the order, creating legitimate prediction misses.
Tasks and rules are in `tasks_extended.json`, `extended_policy.yaml` and `domain.py`.
This is explicitly a synthetic controlled extension, not an official benchmark.

The lightweight heuristic is a hand-written next-read transition table:
after verification predict the order; after the order prefer standard policy,
then priority policy. No learned model, task labels, future calls or oracle
responses enter naive/guided/control selection. The guided selector masks that
ranking using native current-state probes; it does not rewrite contracts or
hand-code the route branch. The result-aware control reads the observed route
directly. The oracle alone uses future call identity/arguments. Region and route
are correlated in this small generator; a smarter context predictor could exploit
that too. The matched result-aware control prevents attributing such information
advantages uniquely to contracts.

## Issue versus commit

`ContrAgent.guard_before()` records the call event before execution. Speculative
reads therefore cannot be treated as harmless cache entries that bypass call-time
rules. Two native monitors run the same complete library:

- The physical monitor guards and records every actual backend issue, including
  reads later discarded. Matching reused reads have one physical issue, not two.
- The logical monitor guards the actual agent-selected call and commits its
  returned result only then. Discarded results never advance this monitor or
  enter the model's history.

Before launch, the common executor validates schema/arguments, read-only metadata,
principal/resource scope, actual verification state and both current monitor
states. Native non-recording probes reuse the verifier's own
`probe_valuation()`/`violated_by()` path; tests compare it with real native calls
and establish that probing does not advance the trace or guard statistics.
The physical monitor's native `guard_before` still executes immediately before
every actual issue. Agent-selected calls pass the logical native guard again
at consumption. A result may be reused only for identical tool name, canonical
arguments and resource epoch, with successful current commit verification.

The naive selector is state-unaware; its executor is deliberately not unguarded.
Disabling its native gate would contradict the requirement to preserve existing
enforcement and issue only authorized operations. Unsafe candidate proposals are
logged as blocked before issue, not performed and later relabeled safe.

Read workers receive only frozen scalar/JSON snapshots and return an immutable
serialized result. They receive no live Session, guard, closure, model history or
mutable result dictionary. Original public read functions execute on a private
fresh Session; private trace bookkeeping is discarded. New read implementations
operate on frozen task/resource snapshots. Main-thread `Session.record()` commits
the result; a cache hit never executes the provider again. Version checks prevent
stale reuse after writes, and all worker results are copied before exposure.

At most one speculative read is pending per LLM request, in one worker. It begins
before that request. On a mismatch, the request is drained and discarded before
the actual operation proceeds. No second backend call or write races it. This
conservative single-worker budget makes expensive misses visible as head-of-line
delay and holds ordinary parallelism constant. Cancellation and extra workers
are not tested. All issued calls are counted in resource cost.

These particular contracts allow repeated read calls and do not impose read
quotas. Extra allowed reads are stutter-compatible with future actual calls in
this library; receipt duties are checked before issue. Pure reads subject to
one-use quotas or irreversible monitor choices would need additional reservations
or might be ineligible. This implementation is not a claim that arbitrary
contract-admissible operations are safe to speculate.

## Model and timing controls

The pinned model and llama.cpp settings are reused: Qwen3-4B-Instruct-2507 Q4_K_M,
temperature 0, seed 20261027, maximum output 384, maximum 12 agent steps,
top-p 1, top-k 0, min-p 0, one slot, 8192-token context, six inference/batch
threads and GPU offload. Native tool schemas and messages are identical across
conditions for a workflow. Predictions are never communicated to the model.
No symbolic fast-forwarding executes tools.

Exact-prefix KV caching is held enabled, with no shifting or separate RAM cache,
and erased before every episode. Cold/repeat/extension/reset probes validate
actual server counters. The server is warmed before measurement. Native usage
and `prompt_n/cache_n/prompt_ms/predicted_ms` fields are recorded per request.

Wall time includes session/monitor construction, planning, issue/commit guards,
actual HTTP inference, tools, result joins/discards, shutdown and logical
finalization. It excludes erasure, independent auditing, JSONL writes and analysis.
The critical-path components are actual model HTTP time, unhidden read waits,
discard waits, serial writes and a residual. Summed backend service time measures
work/cost and is not added to wall time because speculative service overlaps
inference. Sleep-injected latencies are actual wall-clock waits, not simulated
event-time estimates. Writes are always 100 ms in measured episodes; the latency
sweep varies only speculable reads.

Each measured episode must match its sequential reference exactly in tool calls,
arguments, outputs, rejected proposals, final text, outcomes, LLM call count and
logical/generated tokens (ignoring random response/call IDs). A mismatch is
retained and fails the run; it is not silently repaired or excluded. Every measured
response comes from live inference. Oracle lookahead is an upper bound within
this single-candidate, next-response, single-worker setting, not an unrestricted
optimal scheduler.

## Analysis and artifacts

`analyze.py` independently audits the issued and committed traces, validates
behavior equivalence, checks `physical_calls = logical_calls + wasted_calls`,
checks worker/type limits, proves matched-control prediction equality from the
recorded tapes, and verifies balanced measured schedules. Task means are used
before 10,000 paired task-bootstrap resamples. The 500 ms repetition is averaged
within each of the same 20 tasks; it does not double the prompt sample.

Prediction accuracy counts correct selected guesses over all selected guesses;
hit rate counts reused results over actual speculative issues. Blocked candidates
are not physical calls, and selector-filtered candidates are not executed policy
violations. These denominators are exported separately. Cost is tool requests,
service seconds, LLM calls and tokens, with no dollar model.

- `results/pilot.jsonl`: 80 original measured episodes.
- `results/episodes.jsonl`: 300 extension measured episodes.
- `results/repeat_500ms.jsonl`: 100 additional middle-latency measurements.
- `results/*_references.jsonl`: excluded live sequential oracle/reference traces.
- `results/episode_metrics.csv`, `request_metrics.csv`, `speculation_metrics.csv`,
  `physical_calls.csv`, `summary.csv`, `paired_estimates.csv`: full exports.
- `results/example_trace.json`: a prespecified FAQ/miss example at 2 s, with
  actual model, physical and logical traces under every condition.
- `results/prediction_control_validation.csv`, `measurement_validation.json`,
  `cache_validation.json`, `environment.json`, `environment_pilot.json`: controls,
  native cache validation, environment, model hash, source hashes and commits.
- `results/original_artifact_hashes.json`, `preservation_check.json`: evidence
  that prior repositories and result files remained unchanged.
- `plots/latency.png`, `speculation_accuracy.png`, `safety.png`,
  `latency_breakdown.png`, `cost.png`: standalone figures.
- `report.md`, `meeting.md`: full findings and a short advisor update.

The original pilot executed zero reads. Its original engine source is archived
as `snapshots/engine_original_pilot.py`; before the extension, the unexercised read
commit path was simplified to record the isolated result directly instead of
recomputing a cheap deterministic value for validation. No pilot executed that
path. Both smoke versions are preserved, and the final implementation passed
the complete test suite and live smoke before extended measurement.
