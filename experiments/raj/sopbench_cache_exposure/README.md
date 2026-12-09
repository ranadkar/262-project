# SOP-Bench cache-preserving tool exposure

This experiment uses the official Amazon SOP-Bench **Customer Service** labeled
development set, actual published tool functions, official schemas/SOP/metadata,
and the official `OutputParser` evaluator. ACORN's existing complete Customer
Service contract library and native GraphFlow are retained. All three strategies
use native mask-only verification with symbolic fast-forwarding disabled.

The primary design is **30 official tasks × 3 strategies × 2 repetitions = 180
episodes**, all with exact-prefix caching enabled. A separate cache-disabled
control runs the first ten prespecified tasks once per strategy (30 episodes).
Nine pilot episodes on three distinct official tasks are excluded from estimates.
No difficult tasks or failures are dropped from the main analysis.

## Exact reproduction

The completed results in this directory must be preserved. The runner refuses to
overwrite measured JSONL files. Run a fresh study in a new copy of the directory
with its generated results/logs/plots removed, retaining the source snapshots,
vendor checkout, lockfile and preservation manifest when using the same workspace.
Paths assume this directory is adjacent to the original `refund_benchmark`.

```bash
cd experiments/raj/sopbench_cache_exposure
uv sync --frozen
uv run pytest -q
bash serve.sh > logs/server.log 2>&1
```

In a second terminal, once `http://127.0.0.1:8090/health` reports `ok`:

```bash
uv run python run.py --phase pilot > logs/pilot.log 2>&1
uv run pytest -q
uv run python run.py --phase primary > logs/primary.log 2>&1
uv run python cache_disabled_control.py > logs/control.log 2>&1
uv run python analyze.py > logs/analysis.log 2>&1
uv run python write_report.py
uv run python verify_outputs.py
```

`run.py --phase primary --resume` validates completed episode identities against
the deterministic schedule before appending. It does not repair a partial JSON
line. The completed pilot must pass before primary measurement begins. The
pilot checks at least one official correct, completed, compliant workflow for
each strategy; it deliberately retains failures in the other pilot branches.

No paid inference endpoint, AWS client, model download or credentials are used.
The existing GGUF and pinned CUDA llama.cpp executable are read from the sibling
refund experiment. All writes remain in this experiment directory. An isolated
`uv` environment installs copied framework sources and the copied official
SOP-Bench checkout, preventing builds or Python caches in previous repositories.

## Official provenance and domain choice

Source: <https://github.com/amazon-science/SOP-Bench>, commit
`f6d43858b94cf439854038101bce0eecd3e16eae`.
The already available official local checkout was copied to `vendor/SOP-Bench`;
no replacement data was generated. The official release has 156 labeled Customer
Service rows. Metadata specifies four input columns and one graded output,
`final_resolution_status`. Only official loader inputs are given to the model.

Customer Service has conditional authentication, session/ticket creation,
eligibility, suspension, outage, diagnosis, troubleshooting and escalation. Tools
require booleans, session/ticket identifiers, service parameters and arrays of
root causes. Native contracts and GraphFlow produce changing admissible sets.
Dangerous Goods was inspected too: its four score tools and format/classification
gate provide a simpler exposure pattern. Customer Service offers a better test of
branch-dependent multi-step tool availability than either that domain or KYB.

The primary sample is fixed before pilot inference: rank all official row indices
by SHA-256 of `20261110|customer_service|<zero_based_row>|<account_id>` and take
the lowest 30. No label, success, latency, tool-error or trajectory filtering is
used. `results/selection.json` records the exact membership. Pilot tasks are the
lowest account ID outside primary for each of the three official labels
PENDING_ACTION, RESOLVED and ESCALATED; label stratification is integration-only.
The control uses the first ten hash-ranked primary rows.

## Reuse and integration boundaries

`exposure.py` is copied from `cache_friendly_exposure/exposure.py`. Its only
adaptation is an instance parameter for the base procedure instead of the refund
procedure constant. The original five strategies remain in that source; this
study executes only `dynamic_mask`, `cumulative_tools` and `fixed_append_hint`.
`results/exposure_adapter_diff.patch` records the minimal change.

`reused_model.py` contains the previous experiment's `Model` class and exact
request serialization, HTTP timing, erasure, `/apply-template`, `/tokenize`,
prefix-length and cache-counter instrumentation. Recorded differences are a
common output allowance of 768 tokens, preserving truncated responses before
failure classification, and using the domain SOP for hint-overhead diagnostics.
The SOP adapter subclasses it to select schemas, retain the native flow's actual
message history, and reject malformed argument JSON before the underlying native
adapter can substitute `{}`. Original source copies and diffs are saved.

ACORN's original `customer_service.py` is copied byte-for-byte, including its
complete `build_library()`, predicate evaluator, 16-step limit, submit schema and
GraphFlow. The ten domain tools call actual `ServiceAccountManager` methods with
the exact generated arguments. The adapter's original `submit_result` is retained
as an eleventh result-capture action; it records the model's answer and does not
compute or supply a gold answer. No row-output relay or deterministic answer
binder is executed.

Official outputs use space-separated keys while the existing ACORN library
expects underscore-separated columns. `contract_output()` projects successful
official results into those expected keys **only for native contract callbacks**.
It maps the published `ticket identifer` spelling, authentication records,
updated metrics and escalation ticket fields explicitly, and JSON-encodes nested
objects expected as strings by existing callbacks. The validated diagnostic
argument supplies subscribed bandwidth for the metric predicate. This mapping
never reads gold labels or task-row output columns. The model sees the raw
official output, with its original keys/types, in the common native tool-result
envelope. Raw outputs and the contract view are both logged.

The complete registry is always attached to the controller. Native GraphFlow
stage boundaries and `SymbolicController.validate()` run before execution;
native commit/return checks retain every contract. Historical exposure never
authorizes a call. Published JSON schemas are checked without coercion inside
the common tool boundary, and official functions perform their own semantic
checks. Failed invocations retain the original native at-most-once semantics.
No arguments are corrected or replaced. Unknown tools, malformed JSON, schema
errors, official tool errors and prohibited actions are recorded separately.

The published validation schema requires a well-formed account ID, although
some official rows intentionally have invalid IDs. Those schema/data conflicts
remain in the selected sample and are neither repaired nor excluded. The SOP
also asks for a customer issue, but official metadata supplies only its four
published input fields; no issue description is invented.

## Prompt, cache and timing controls

The official SOP is the system instruction. The task uses the official agent's
`key: value` input formatting, populated solely by the official loader's input
fields. All conditions share this layout, tools, output capture, native flow,
completion nudges, error feedback, model, sampler and 16-step budget.

Cumulative schemas grow in first-exposure order, with registry order breaking
ties. Fixed append hints keep every native schema identical and append a trusted
system-role status only on admissible-set changes, including initialization.
The latest status supersedes earlier statuses. The native flow's persistent
history receives the appended messages so later requests never rewrite them.
The pinned Qwen template emits these as explicit system turns. Runtime native
verification remains authoritative for every proposed call.

One llama.cpp inference slot, serial requests, erasure before each episode,
within-episode KV reuse. Non-prefix reuse, separate RAM prompt caching and idle
slot caching are disabled. Flags are in `serve.sh`. The server is warmed by cache
probes and the nine pilot episodes before primary timing. A short excluded
warmup precedes the primary phase and another precedes the cache-off control.

Settings: Qwen3-4B-Instruct-2507 Q4_K_M, seed 20261027, temperature 0,
top-p 1, top-k 0, min-p 0, maximum output 768, context 16384, six inference/batch
threads, full GPU offload, `parallel_tool_calls=false`. The larger context and
output allowance accommodate official SOPs, schemas and argument-rich outputs.
All settings are identical across compared strategies. Native multi-call
responses, if returned, are verified and executed individually in sequence.

The primary order cycles all six strategy permutations: every permutation occurs
ten times across 60 task/repetition blocks, and each strategy occupies every
position 20 times. The ten-task control uses all six permutations, then three
rotations and one final order, giving position counts of 4/3/3 per strategy.

Wall time includes controller/registry creation, official manager setup, native
routing, HTTP inference, actual tool work and finalization. It excludes erasure,
independent auditing, diagnostics and file writes. `prompt_n`, `cache_n`,
`prompt_ms` and `predicted_ms` are actual llama.cpp measurements. Logical input
must equal fresh prefill plus reused KV on every request. Cache-off requests and
the first request of every episode must report zero reused tokens.

After each episode timer, read-only template/tokenizer calls save the complete
rendered prompts and token IDs, validate logical counts, and compare consecutive
request-input prefixes. `cache_n` can exceed that input LCP by including tokens
generated in the preceding call. `schema_tokens` counts the exact compact native
tool-array JSON using the model's tokenizer, excluding chat-template wrappers;
full rendered prompts separately show the template's actual schema placement.
Hint overhead compares the same generated history and fixed schemas against
that history without controller statuses and without the constant hint rule.

## Scoring and analysis

Official success uses the unmodified `OutputParser.parse_decision()` and
`compare_decisions()` on the metadata-specified scalar label, matching the
official evaluator. A model-generated successful `submit_result` is serialized
in the SOP's `<final_output>` format for that parser; otherwise the actual final
text is graded. No gold value is substituted. `strict_adapter_success` separately
checks the ACORN adapter's ten output fields and is not the official score.

An additional terminal-evidence sensitivity metric requires official correctness,
a terminal SOP branch established by actual raw tool results, and clean trace
compliance, without requiring `submit_result`. This distinguishes legitimate
official text answers from the stricter native capture/flow completion metric.
The official benchmark accepts final text; native capture is adapter-specific.

Correct + completed + compliant requires official correctness, a successful
model-generated submission, and clean independent executed-trace compliance.
Trace compliance alone can pass an incomplete workflow. Independent Python
checks inspect actual raw official outputs, counts and stage transitions; a
separate native observe-mode replay cross-checks the same complete library.
The full analysis also reconstructs stages from raw results independently of
enforcement decisions. Missing completion and premature termination are reported.

Argument correctness is audited on every proposal, including blocked proposals,
against the complete published schemas. Execution-time schema/official-function
errors and cross-account argument mismatches are exported separately. No
post-analysis audit changes execution or scores.

Task-paired differences average two repetitions within each task and use 10,000
paired task-bootstrap resamples for descriptive 95% percentile intervals.
Repetitions are repeated measurements, not independent tasks. All selected tasks
remain in the main results. Common official-success and common correct-completed-
compliant subsets are separately recorded and explicitly outcome-selected.
Branch labels and exposure trajectories are descriptive post-run strata, not
filters used to choose primary tasks. No p-values or broad superiority claims
are inferred from this small fixed domain sample.

## Outputs

- `report.md`, `meeting.md`: detailed findings and concise advisor update.
- `results/episodes.jsonl`: all 180 primary raw episodes and exact requests,
  model outputs, tool calls/results, native verdicts and execution traces.
- `results/pilot.jsonl`, `control.jsonl`: excluded integration data and separate
  measured cache-disabled control.
- `results/request_metrics.csv`, `episode_metrics.csv`, `summary.csv`,
  `paired_estimates.csv`, `per_repetition_summary.csv`: primary exports.
- `results/control_*`, `matched_cached_control_summary.csv`: control comparisons.
- `results/prompt_comparison.json`: a concrete task with multiple admissibility
  changes, exact prompts, schema arrays, cache counters and behavior in each arm.
- `results/environment.json`, `selection.json`, `library_verification.json`,
  `cache_validation.json`, `measurement_validation.json`, `control_validation.json`:
  provenance, prespecified selection, environment and validation evidence.
- `results/failures.json`, `subsets.json`: unsuccessful outcomes and subset membership.
- `results/original_artifact_hashes.json`, `preservation_check.json`: previous
  framework sources and experiment files checked unchanged.
- `plots/latency.png`, `prefill_and_reuse.png`, `success_compliance.png`,
  `tool_exposure.png`: standalone figures.

The original repositories and prior experimental measurements are never edited
or pooled into this new matched comparison.
