# Contract-aware adaptive tool exposure

This experiment uses the **official Amazon SOP-Bench Know Your Business labeled
development set**, the existing ACORN adapter and complete contract library,
and the already installed local Qwen3-4B-Instruct-2507 Q4_K_M model. It does
not generate tasks, labels or answers. Previous experiments and the ACORN and
ContrAgent repositories are preserved.

## Reproduce

First obtain the [pinned official benchmark](../../../dependencies/revisions.md#official-benchmark-inputs). Then run from this directory:

```bash
uv sync --frozen
uv run pytest -q
bash serve.sh > logs/server.log 2>&1
```

In a second terminal:

```bash
uv run run.py --pilot-only > logs/integration_final.log 2>&1
uv run run.py --skip-pilot --repetitions 3 > logs/primary.log 2>&1
uv run analyze.py
```

Alternatively `uv run run.py --repetitions 3` runs validation and integration
before the measured experiment. The runner refuses to overwrite
`results/episodes.jsonl`. Archive a previous run before repeating. To fetch
the pinned official release in a new copy:

```bash
git clone https://github.com/amazon-science/SOP-Bench.git vendor/SOP-Bench
git -C vendor/SOP-Bench checkout f6d43858b94cf439854038101bce0eecd3e16eae
```

The sibling `../refund_benchmark` supplies the GGUF model and pinned CUDA
llama.cpp binary (commit `19ff817fb25e9a1b838b1d7f9f4325f7bf9779c4`). No
paid endpoint is used. A separate `uv` environment and lockfile isolate new
dependencies. `amazon-sop-bench` is installed from the official local checkout,
not the similarly named public package registry distribution. Its offline
`OutputParser` is reused; no Bedrock agent or AWS client is instantiated.

## Exposure definitions

No exact teammate implementation was found in the local repositories,
benchmarks, experiments, or filename search of the home directory. ACORN's
native `mask`, `full` and `passive` modes control admissibility/execution;
they do not supply a separate name-masked serialization. Consequently this
experiment **does not reproduce or establish the performance of the teammate's
strategy**. Its baseline is explicitly `name_masked_approx`:

- All conditions receive only the same native-admissible tools, sorted by exact
  original tool name, with stable sorted-key JSON serialization.
- `name_masked_approx` retains exact tool and argument names, required fields,
  structural JSON types (including nested object/array fields), and the
  original additional-properties setting. It omits descriptions, enums,
  patterns, ranges, examples and defaults. This is a fixed signature-only
  representation policy, not a fixed admissible tool set.
- `full_schema` retains the complete original admissible schemas.
- `adaptive` starts in signature-only mode and reveals complete admissible
  schemas if any tool has at least four required arguments, contains a nested
  object/array, admissible names have a SequenceMatcher similarity of at least
  0.78, a new validation failure occurred, or at least two of the last three
  request states changed while three required arguments are present. A full
  representation persists until at least two requests and two consecutive
  low-risk decisions permit returning to signatures. Rules and thresholds are
  frozen before primary tasks run, and never read task labels or grades.

The initial pilot stripped argument types too; all three signature-only
workflows failed on string-versus-array ownership arguments. Before primary
measurement, it was replaced by the stronger typed-signature baseline above.
`results/initial_integration.json` preserves that excluded pilot. The task
selection was not changed. No primary results are selected or discarded based
on outcomes.

## Native loop and verification

All conditions use `know_your_business.build_agent(condition="mask",
flow_profile="free")`, the complete native library, a mask-mode Controller,
and the unchanged `acorn.run` loop. A common native GraphFlow marks its terminal
state only after `submit_result` succeeds. The native text-completion gate
retries at most twice and can still stop early; that is recorded as incomplete.
This completion gate adds no ordering constraints;
all prerequisite rules remain in the same native contract library. There is
no symbolic execution. The model may emit multiple tool calls despite
`parallel_tool_calls=false`; the native loop verifies and executes them
sequentially, against each preceding call's committed state, in every condition.

The real registry always contains complete schemas. Arguments are checked
against those original JSON schemas and against the task's business ID, then
passed unchanged to the actual official mock tool methods. Only after those
methods succeed is the existing ACORN output-format relay used. This preserves
official semantic argument checks, including bank-account record matching;
the column relay alone is insufficient. Raw official returns are saved too.
No type coercion, fallback ID lookup or argument repair is allowed. Errors
return through native ToolResult feedback. Native
at-most-once monitors count a failed tool invocation, so a schema error can
make a workflow unrecoverable. Both the failure and incompleteness are recorded.

The ACORN pack loader applies `int(float(value))` to single-column numeric
outputs, which incorrectly truncates decimal risk scores. The isolated
experiment wrapper relays `float(row['risk_score'])`, matching the official
`tools.py`, consistently for every strategy. All other existing adapter
lookups are reused. A submitted verdict is never obtained from the label.

The official parser/comparator grades `escalation_status`, the official
metadata's output field. Actual `submit_result` JSON is serialized in the
official `<final_output>` format; otherwise actual final text is parsed. A
correct textual verdict can pass official grading without a completed tool
workflow. Therefore official success, actual submission/completion, strict
adapter grade, and completed-workflow success are reported separately.

A separate observe-mode native auditor and a Python prerequisite/count/risk
oracle replay the actual tool results after timing. Neither uses enforcement
verdicts to determine executed compliance. Conditional contract safety and
completed procedural compliance are separate metrics. Premature termination
does not become successful work merely because a conditional safety rule was
not triggered.

An initial 78-episode measurement attempt used the native column relay without
the official semantic checks. Offline inspection exposed a wrong bank account
that the relay accepted but the official tool rejects. That attempt, its source,
metadata and traces are retained under `results/excluded_relay_trial` and are
excluded from every final estimate. The fixed task selection and exposure rules
were unchanged before restarting measurement with the stricter common tools.
The official release also has some seven-digit bank values while its schema
requires eight characters. Neither the data nor schema is repaired or filtered;
the resulting failures are part of the reported benchmark limitations.

## Selection and measurements

First three sorted official IDs are integration tasks. Seed 20261103 selects
40 of the remaining 87 official tasks uniformly, before measurement. The first
10 selected IDs form the cache-disabled control. The primary design has 360
episodes (40 tasks x 3 strategies x 3 repetitions); the control adds 30
episodes (10 tasks x 3 strategies x one repetition). All six permutations of
strategy order are rotated, with task order shuffled by repetition. Pilot
episodes warm the server and are excluded from measurement.

One slot, temperature 0, seed 20261103, 768 output tokens per request, 16,384
context tokens, maximum 18 model-loop steps. Exact-prefix KV caching is
enabled; RAM prompt storage and non-prefix KV shifting are disabled. The slot
is erased before every episode and every first request must have zero reused
tokens. Preflight verifies cold/repeated/extended-prefix/reset requests with
caching off and on. Control requests explicitly disable caching.

Wall time includes native controller creation, exposure decisions,
serialization, inference, tools and finalization. It excludes slot erase,
post-hoc auditing, schema-token measurement, grading and output-file writes.
`prompt_n` is fresh prefill, `cache_n` is reuse, and their sum is checked against
logical input. `prompt_ms` and `predicted_ms` are native server timing fields.
Schema-token counts use the actual model tokenizer on serialized tool JSON,
outside the episode timer; they exclude chat-template wrapper tokens. Native
state transitions per committed action and state changes observed at model
request boundaries are both retained.

Primary comparisons average the three repetitions within each task and use
task-paired differences and descriptive task bootstrap intervals. Repetitions
are not treated as independent tasks. Matched successful subsets require
official success, completed submission and compliance in all three strategies
for the same task/repetition block and are explicitly outcome-selected.

## Artifacts

- `results/selection.json`, `results/schedule.json`: fixed tasks and order.
- `results/episodes.jsonl`: primary and control raw episodes, complete request
  and response bodies, exact exposed schemas, state/facts, tool arguments and
  results, feedback, policy decisions, native trace and timing counters.
- `results/request_metrics.csv`, `results/episode_metrics.csv`,
  `results/summary.csv`: scalar exports.
- `results/environment.json`, `results/original_hashes.json`: provenance and
  previous-experiment preservation evidence.
- `report.md`, `meeting.md`: findings and advisor summary.
- `plots/latency.png`, `plots/prefill_reuse.png`,
  `plots/success_compliance.png`, `plots/adaptive_decisions.png`: figures.

Official dataset/code: https://github.com/amazon-science/SOP-Bench
(CC BY-NC 4.0). ACORN and ContrAgent retain their original licenses.
