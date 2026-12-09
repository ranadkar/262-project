# Adaptive exposure: contract state versus request-index scheduling

Focused ablation of the completed sibling `adaptive_tool_exposure` experiment.
All 40 official Amazon SOP-Bench Know Your Business task IDs, original task
order, three repetitions, instructions, complete native contracts, registry,
strict official-tool argument validation, independent auditors and official
evaluator are reused. Prior code/results are not modified. No paid inference.

## Prespecified design

- `fixed_name_masked`: original typed name-masked approximation, unchanged.
- `turn_schedule`: signatures on zero-based model request 0; full schemas on
  every subsequent request. The selector accepts no state, tools, failures or
  task data. The common native controller still determines admissible tools.
- `contract_adaptive`: original `Exposure('adaptive')`, unchanged; exact
  byte-identical source is retained under `snapshots/`.

The primary schedule maps the previous name/full/adaptive order to
fixed/turn/contract. This preserves the exact task/repetition ordering and six
balanced strategy permutations, each used 20 times. 360 fresh primary episodes
are run. No prior timings are reused as ablation measurements. Each arm
receives the same additional diagnostic observer; diagnostic features never
select the turn schedule's mode. Native model request bodies and episode code
are imported unchanged from the sibling experiment.

Variation screen: all 47 official KYB rows outside the 40 primary and three
pilot tasks, sorted by ID, one original-adaptive run each. This includes no
success/label/latency filtering. If any exposure sequence differs from names
on request 0 and full thereafter, that task enters a separately reported
three-policy, three-repetition diagnostic subset. Different contract-transition
timings are also recorded. This is a prespecified trajectory-selected subset,
not an independently representative performance estimate. No synthetic
benchmark task, changed contract, corrected argument or invented label is used.

The remaining domain has the same contract graph and schema dependencies on
every row; risk flags change values, not initial tool prerequisites. Screening
all remaining rows tests whether model trajectories nevertheless vary. It does
not prove that the broader multi-domain SOP-Bench cannot distinguish policies.

Before the new primary runs, `plan_transitions.py` also fixes a separate
transition-variation stratum from the previous original-adaptive first
repetition: any successful verification after request 1, risk scoring after
request 2, or submission after request 3. This selects 12 of the unchanged
40 tasks, using only historical tool-transition indices. Missing transitions
alone do not qualify; labels, correctness and timing costs are not consulted.
The new three-policy measurements on those tasks are reported separately.
Late submissions can follow text-only completion nudges; this is model
trajectory variation, not different exogenous contract graphs.

The screen selected one genuinely divergent task, biz_043. Its initial planned
three followup repetitions use the first three permutations, which are not
position-balanced for a single task. All nine measurements are retained; a
documented schedule-only extension executes the remaining three permutations,
giving six repeated measurements per policy with complete order balance.
This is one selected case. A task-population uncertainty interval and cost per
successful completion are not estimable when every workflow fails.

## Reproduction

Obtain the [pinned official benchmark](../../../dependencies/revisions.md#official-benchmark-inputs) for the sibling adaptive study before running these commands.

```bash
uv sync --frozen
uv run inspect_prior.py
uv run plan_transitions.py
uv run pytest -q
bash serve.sh > logs/server.log 2>&1
```

In a second terminal, from this directory:

```bash
uv run run.py > logs/run.log 2>&1
uv run balance_followup.py > logs/variation_balance.log 2>&1
uv run analyze.py
```

The runner refuses to overwrite `results/episodes.jsonl`. Archive this entire
directory before repeating. `--pilot-only`, then `--skip-pilot` separates the
nine integration episodes from measurement. `--screen-only` runs the planned
47-row variation screen after a completed primary run, and refuses to overwrite
its raw file. The previous local official dataset, CUDA llama.cpp binary and
GGUF are reused; uv creates an isolated environment with the same locked
dependencies. No repository modifications or sudo are needed.

One llama.cpp slot, context 16,384, temperature 0, seed 20261103, output limit
768 and native maximum 18 steps. Symbolic execution off. Exact-prefix caching
on, non-prefix KV shifting and RAM prompt cache off. The slot is erased before
every episode, outside its timer; cache persists between requests within it.
Cold/repeat/extended-prefix/reset probes validate actual cache counters before
pilots. All three policies run three official integration tasks, warming the
server before timed primary episodes. Server settings match the prior study.

## Definitions and analysis

Logical input is `prompt_n + cache_n`; fresh prefill is actual `prompt_n`.
Generation time and tokens come from actual server timings/usage. Complete raw
requests, responses, tool outputs, state signatures, decision reasons, exposure
modes and switch indices are retained. Model-call and preceding tool-call
indices are zero-based. An attempted invocation that fails argument validation
is counted in the tool index and reported separately from a prohibited action.

Official success uses the real SOP-Bench OutputParser/comparator. A correct,
complete, compliant success additionally requires an actual successful
`submit_result` and a clean independent native/Python trace audit. Conditional
safety alone can pass an incomplete workflow. Original at-most-once rules,
including their treatment of failed tool invocations, are unchanged. The
previously identified six selected bank-account schema/data conflicts remain
in the primary set, uncorrected and unfiltered.

Task-paired estimates average repetitions within each task before task bootstrap
resampling (5,000 draws). Repeated runs are not independent tasks. Report all
tasks and the common successfully completed subset, explicitly outcome-selected.
Cost per correct compliant completion is total measured resource divided by
correct completed episodes, charging failed runs too. All inference is local,
so cost means latency/tokens/calls, not dollars. Compare actual serialized model
requests, assistant content/calls and executed tool traces after removing random
response IDs. Behaviorally identical policies cannot establish an advantage
from a latency confidence interval or timing noise.

Offline constant-state and zero-failure replays inspect signal influence while
holding the recorded admissible schemas fixed. They are diagnostic
counterfactuals, never official episodes or performance results. Exact original
source and data commits are inherited from the previous environment manifest.
