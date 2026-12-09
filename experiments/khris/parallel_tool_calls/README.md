# Parallel tool call study: is there slack, and does the contract allow using it?

Names that remain in data files and records (experiment IDs, arm labels, file names) are explained in [`../README.md`](../README.md).

**In short.** This study asked whether tool and contract-check time is the bottleneck of the agent and whether running a turn's tool calls in parallel would pay. It used no model: 18 logged cells (1,080 Amazon SOP-Bench episodes of Qwen3-4B-Instruct-2507 and Qwen3-8B) were replayed through the vendored ACORN on an Apple M5 Max, scripted schedulers stood in for the model, and tool latency was injected on paper against the LLM times of an earlier vLLM replay on one L40S. Contract checking cost 0.41–0.50 ms per call against about 1 s of LLM time, tools would need 0.9–1.5 s per call before tool time equals LLM time, and parallel execution would speed an episode up only 1.07–1.12× at 1 s per call, so a real run was judged not worth it.

This is a compact copy of the original experiment folder; [IMPORT_NOTES.md](IMPORT_NOTES.md) lists what was left out and how files were changed. The replay inputs are the episode logs of the [tool-count scaling study](../tool_count_scaling/README.md) (ten cells, in that folder and, for two of them, in [`../live_vllm_tool_lists/data/`](../live_vllm_tool_lists/data/)) and of a fast-forward ablation that is not otherwise in this repository (eight cells, copied here under `inputs/fastforward_off_cells/`).

Attribution: the saved traces quote Amazon SOP-Bench material (Hugging Face dataset `amazon/sop-bench`); they retain the upstream attribution and CC BY-NC 4.0 terms.

## Terms used below

- **ACORN** is the contract controller that ran the logged episodes. Its contracts are checked by a lazy formula-progression monitor; it verifies every call before it runs and executes a turn's calls one at a time. `verify_batch` is its check of a whole batch.
- **Arms** (as logged by the [tool-count scaling study](../tool_count_scaling/README.md)): **STEP**, the prompt lists only the tools admissible at the current step; **STEP_M**, the step list plus a decode-time mask on the tool name; **FULLINV**, the full tool inventory, no mask; **STABLE**, the full inventory plus the name mask; **HINT**, the full inventory plus ACORN's text hint (`mask_granularity=hint`).
- **Fast-forward**: in ACORN's default condition the final `submit_result` call is filled in by the benchmark adapter (fast-forward on). The fast-forward ablation reran four arms with it off (cells named `*_ffoff`), so the model writes that report itself.
- **Oracle**: a scripted scheduler that issues the reference calls, either one per turn or in the largest batches the contracts and the data flow allow. **Amendment A1** added the four 8B fast-forward-off cells to the original 14.

Status on 2026-11-16: done, redone the same day with the fast-forward ablation's 8B fast-forward-off
cells (amendment A1, `REQUEST.md` §9). No model inference and no GPU: 18 logged cells of the tool-count
scaling study and the fast-forward ablation (1,080 episodes) were replayed through the vendored ACORN,
and scripted schedulers stood in for the model.

**What A1 changed: nothing in the results below.** The four new 8B cells replay identically to
their logs and repeat the 8B fast-forward-on decisions up to the hand-off: the same batches
(48 of 48, 48 of 48 and 62 of 62 parallel-safe; FULLINV 28 of 50), the same 37 forced duplicates
in STABLE, the same guessed inputs. The only difference is one more LLM turn per episode for the
model's own report (STABLE 4.07 → 5.07 turns for the same 6.63 calls and 5.03 rounds). That turn
holds one call and cannot be batched, so with fast-forward off the gain from parallel execution
can only be smaller than the table in result 1; it is not computed because those cells have no
vLLM latency log. The 14-cell outputs are kept in `results/v1_14cells/`.

Spec and pre-registration: `REQUEST.md`. Running log: `PROGRESS.md`. All tables:
`results/tables.md`. Asked by the advisor (relayed 2026-11-15): "check whether tool-call (CPU)
time is the bottleneck and try running calls in parallel".

## Results first

**1. Tool and controller time is not the bottleneck here, and parallel execution would not pay
on this benchmark.** By the rule fixed in `REQUEST.md` §6, a real run is not worth it.

| Cell (L40S, vLLM, one stream) | LLM s / episode | Calls / episode | Break-even tool latency | Speedup at 5 ms | at 0.1 s | at 1 s | at 5 s |
|---|---|---|---|---|---|---|---|
| 4B STABLE, model's own batches | 6.20 | 6.60 | 1.00 s | 1.001 | 1.02 | 1.12 | 1.24 |
| 4B STABLE, oracle ceiling | | | | 1.002 | 1.03 | 1.21 | 1.45 |
| 8B STABLE, model's own batches | 10.16 | 6.63 | 1.53 s | 1.001 | 1.01 | 1.07 | 1.17 |
| 8B STABLE, oracle ceiling | | | | 1.001 | 1.03 | 1.19 | 1.43 |
| 4B STEP_M, model's own batches | 5.94 | 6.17 | 0.93 s | 1.001 | 1.02 | 1.11 | 1.20 |
| 8B STEP_M, model's own batches | 9.89 | 6.63 | 1.42 s | 1.001 | 1.01 | 1.09 | 1.18 |

Speedup = sequential episode time over batched episode time, median over 60 episodes, under an
injected uniform tool latency. This is arithmetic on logged quantities, not a measurement.
"Break-even" is the latency per call at which sequential tool time equals LLM time. The
thresholds were 1.25 at 1 s for the models' own batches (got 1.12 and 1.07) and 1.5 at 1 s in
three of five domains for the oracle (best domain: aircraft, 1.33 and 1.23).

Measured CPU cost in the replay (Mac M5 Max, ACORN's own timers): contract checking 0.41–0.50 ms
per executed call across the 18 cells, the simulated tools 0.002 ms per call. LLM time is about
1 s per call.

**2. The models already batch, and ACORN runs those batches one call at a time.**

| Cell | Proposed calls per turn | Turns with ≥ 2 calls |
|---|---|---|
| 4B STEP_M | 1.33 | 20% |
| 4B FULLINV | 1.43 | 25% |
| 4B STABLE | 1.76 | 41% |
| 4B HINT | 1.10 | 9% |
| 8B STEP / STEP_M | 1.33 / 1.33 | 19% / 19% |
| 8B FULLINV | 1.36 | 17% |
| 8B STABLE | 1.55 | 27% |
| 8B HINT | 1.21 | 13% |

Turns counted are those with at least one call. customer_service is 1.00 call per turn in every
cell; aircraft is the highest, up to 2.77. The table lists the fast-forward-on cells. With
fast-forward off the report turn adds one single-call turn per episode, so the same batches give
lower averages: 8B STEP 1.26, STEP_M 1.27, FULLINV 1.29, STABLE 1.44 (`results/tables.md`, A).

**3. With a mask or a step-masked list, every batch the models wrote could have run
concurrently.** A batch is two or more executed calls from one turn. "Parallel-safe" means
ACORN's `verify_batch` approves it in every order at the state before the turn, and no call
takes an input that a sibling produces.

| Arm | Batches (4B / 8B) | Parallel-safe (4B / 8B) |
|---|---|---|
| STEP (step list) | 46 / 48 | 46 / 48 |
| STEP_M (step list + mask) | 48 / 48 | 48 / 48 |
| STABLE (full list + mask) | 61 / 62 | 61 / 62 |
| HINT (full list + text hint) | 28 / 35 | 27 / 35 |
| FULLINV (full list, no mask) | 60 / 50 | 34 / 28 |

In the three masked or step-list arms that is 313 of 313. Without a mask and with the full list,
43–44% of batches are unsafe: a call needs a sibling's result before it is admissible.

Check of the classifier: every clean batch (all proposed calls executed) was replayed in reverse
order. All 374 order-free ones gave the same executed calls, controller state, facts and audit;
0 disagreements. Of the 49 batches that were not order-free, 43 diverged when reversed and 6
sat after an earlier divergence and could not be tested. These counts are over the ten distinct
arm × model cells. Over all 18 cells, which include the repeats, the figures are 688 confirmed,
0 disagreements, 85 diverged and 12 untested.

**4. The oracle ceiling is 1.5× fewer rounds, and the models already capture most of it.**
With a scheduler that batches as much as the contracts and the data flow allow:

| Domain | Calls | Rounds, one call each | Rounds, maximal batches | Data-flow depth | Calls ÷ rounds |
|---|---|---|---|---|---|
| aircraft | 8.00 | 8.00 | 4.00 | 4.00 | 2.00 |
| patient_intake | 7.00 | 7.00 | 4.00 | 4.00 | 1.75 |
| warehouse | 6.75 | 6.75 | 4.50 | 2.75 | 1.60 (1.00–1.60) |
| content_flagging | 5.00 | 5.00 | 4.00 | 4.00 | 1.25 |
| customer_service | 6.42 | 6.42 | 5.92 | 4.00 | 1.00 (1.00–1.40) |
| all 60 | 6.63 | 6.63 | 4.48 | 3.75 | 1.60 |

Reference calls from 8B STABLE; 4B STABLE gives the same rounds. `submit_result` is one call and
one round. All 120 oracle episodes end correct with a clean audit and no blocked call, also
when each batch is executed reversed or shuffled (gate G2).

The models' own safe batches bring STABLE from 6.60 to 4.90 rounds (4B) and from 6.63 to 5.03
(8B), which is 80% and 74% of the reduction the oracle reaches.

**5. The contract ordering contains the data-flow ordering, and adds to it.** In all 60 episodes
the contract-only schedule needs the same rounds as the contract-plus-data schedule, so data
flow never adds a constraint the contracts lack. In customer_service (10 of 12 episodes) and
warehouse (12 of 12) the contracts need more rounds than the name-based data flow: 5.92 against
4.00 and 4.50 against 2.75. These are steps the SOP makes conditional on an earlier result
(open a session only if authenticated; classify only after the barcode check), which a
parameter-name graph cannot see.

**6. Post-hoc: under the full list, the name mask produces duplicate calls that are then
blocked.** Not pre-registered; found while reading B1.

| Cell | Proposed calls | Blocked | At position 1 | At position ≥ 2 | Same tool again, stopped by its count bound | Output characters in blocked calls |
|---|---|---|---|---|---|---|
| 4B STABLE | 412 | 76 | 0 | 76 | 76 | 18.4% |
| 8B STABLE | 375 | 37 | 0 | 37 | 37 | 9.2% |
| 4B / 8B STEP_M | 324 / 338 | 0 / 0 | 0 | 0 | 0 | 0% |
| 4B FULLINV | 400 | 99 | 71 | 28 | 0 | 13.2% |
| 8B FULLINV | 400 | 67 | 66 | 1 | 0 | 22.0% |

In STABLE the first call of a turn is never blocked. Every blocked call is a later call that
repeats a tool already called in that turn, with identical arguments (76 of 76 in 4B), and in
every such turn the mask overrode the model's token (55 of 55 turns in 4B, 35 of 35 in 8B).
Example, 4B aircraft `a_00155`: after `ReportCrossCheck` the model's top token was `submit`
four times; `submit_result` is not admissible until the result is back, so the mask rewrote
each attempt into another `ReportCrossCheck`. The mask is computed once per turn and is not
advanced after each call. STEP_M has none because its prompt does not list the later tools.
The fast-forward-off STABLE cells show the same calls (76 in 4B, 37 in 8B, all forced
duplicates, mask override in 55 of 55 and 35 of 35 turns); their share of output characters is
lower, 11.8% and 7.3%, because the model's own report adds output.

**7. Without a mask, batches carry guessed inputs.** For executed calls with an input that
another tool produces:

| Arm | Producer ran in an earlier turn: match / mismatch | Producer ran earlier in the same turn: match / mismatch |
|---|---|---|
| 4B / 8B STEP_M | 220 / 0 and 247 / 1 | 0 / 0 |
| 4B / 8B STABLE | 246 / 0 and 247 / 1 | 0 / 0 |
| 4B FULLINV | 199 / 0 | 10 / 13 |
| 8B FULLINV | 203 / 1 | 11 / 25 |

When the producer ran in the same turn, the model wrote the value before seeing it and was
wrong in 13 of 23 cases (4B) and 25 of 36 (8B). ACORN let these calls run: the contract asks
that the producer has run, not that the argument equals its output. The simulated tools ignore
these inputs, so nothing changed here.

## How to read this

- For the advisor's question: on SOP-Bench with simulated tools, CPU time is under 0.5 ms per
  call against about 1 s of LLM time. Tool time would have to reach 0.9–1.5 s per call to equal
  LLM time, and even at 5 s per call the gain from batching is 1.17–1.24× with the models' own
  batches and 1.43–1.45× at the ceiling.
- Batching exists and is safe when the mask is on, so "run the batch concurrently" needs no new
  mechanism: `verify_batch` plus one name-based input check matched the extensional test on
  every batch. The check took 0.9–1.8 ms per batch on average (largest 4.9 ms).
- The limit is the SOPs. Calls per round at the ceiling is 1.0 to 2.0; customer_service is a
  chain.
- Results 6 and 7 are about the main thread of the project, not about speed. Advancing the mask
  after each call in a turn would remove about 18% (4B) and 9% (8B) of STABLE's output
  characters. The tool-count scaling study measured 126 output tokens per decision for 4B STABLE
  against 94 for STEP_M.

## Predictions recorded before the runs

| Prediction | Outcome |
|---|---|
| 1. At 5 ms no schedule changes episode time by more than 1% | Yes: largest median speedup 1.002 |
| 2. Oracle slack: aircraft ≥ 2.0; patient ≥ 2.0; content 1.3–2.0; warehouse 1.5–2.5; customer ≤ 1.3 | 3 of 5: aircraft 2.00, warehouse 1.60, customer 1.00 in range; patient 1.75 and content 1.25 below |
| 3. Maximal-batch rounds = max(contract-only rounds, data depth) in ≥ 90% of episodes | Yes, 60 of 60. But the gloss written with it ("contracts add no ordering beyond the data flow") is wrong: they add ordering in 22 of 60 |
| 4. Later calls in a turn are blocked more often than first calls, in every cell with ≥ 20 multi-call turns | No. True for STABLE (0% → 43% in 4B, 0% → 28% in 8B) and by one call in 8B STEP; STEP_M has no blocks; FULLINV and 4B HINT go the other way. Same pattern in the four 8B fast-forward-off cells (A1) |
| 5. The reversal check finds no order-free batch that diverges | Yes, 0 of 374 |

## Gates

| Gate | Result |
|---|---|
| G1 replay identity | PASS: 1,080 of 1,080 episodes reproduce the logged tool lists, outcome fields, audit and final text (`results/g1.json`); 840 of 840 before A1, 240 of 240 added |
| G1b classification commits nothing | PASS: the replay with `verify_batch` calls is identical to the plain replay in 1,080 of 1,080 |
| G2 oracle validity | PASS: 120 of 120 episodes × 3 policies, in 4 execution orders for the batched ones (`results/g2.json`) |

Unit and integration tests: 26 passed (`sh reproduce.sh test`).

## Limits

- Nothing ran concurrently. Latency is injected on paper and is the same for every tool.
- One stream. Under load a tool wait can evict the KV cache and an LLM turn costs more than its
  tokens; that would favour fewer turns and is not modelled.
- LLM time is held fixed when rounds change. A model that batched more would re-read less.
- The 4B and 8B fast-forward-off cells repeat the fast-forward-on episodes up to the hand-off,
  and the two 4B STEP_M cells are the same decisions on two machines. Ten arm × model cells are
  distinct; the headline counts (313 of 313, 374) use those ten.
- The time model (Part D) and the oracle (Part C) use the fast-forward-on STABLE cells only. No
  vLLM latency log exists for the fast-forward-off cells.
- The data-flow graph is name-based (`toolspecs.json` inputs against tool outputs). The simulated
  tools look results up by record key and ignore dependent inputs.
- `verify_batch` treats a sibling as "succeeded, result unknown". No guard that depends on a
  sibling's result value was missed in these five contract libraries; a library with a
  `forbidden_when` on a fact that a co-admissible tool sets could behave differently.
- "Output characters" in result 6 is a character count of the logged text, used in place of a
  token count.
- Results 6 and the per-reason breakdown behind it were added after the replay was read.

## Run record

Apple M5 Max, Python 3.12.10, ACORN `416bf99` and ContrAgent `e517b35` unmodified in `vendor/`
(copied from the fast-forward ablation; not in this copy). Replay of 14 cells: about 11 s, plus under
1 s for each of the four A1 cells; oracle: 21 s. LLM times come from the tool-count scaling study's
vLLM 0.31.0 replay on one L40S (bf16, concurrency 1), Qwen3-4B-Instruct-2507 @ `cdbee75` and
Qwen3-8B @ `b968826`. Seed 20261116 (order sampling and shuffles).

## Layout

```
REQUEST.md  PLAN.md  PROGRESS.md  reproduce.sh  environment.json  requirements.lock
configs/    cells.json (the 18 input cells, reference cells, latency grid), data_sha256.json
scripts/    common.py, depgraph.py (data-flow graph), batching.py (batch classes),
            budget.py (time model), harness.py (hooked ACORN episode, replay, oracle),
            replay.py (Part B), oracle.py (Part C), analysis.py (tables)
tests/      test_units.py, test_harness.py
results/    replay/<cell>.jsonl, oracle.jsonl, g1.json, g2.json, summary.json, tables.md,
            v1_14cells/ (outputs as they stood before amendment A1)
vendor/     ACORN + ContrAgent copied from the fast-forward ablation (not in this copy)
inputs/     fastforward_off_cells/ (added on import: the eight fast-forward-off input cells)
```

`sh reproduce.sh all` reruns the tests, the replay, the oracle and the analysis from the
result files of the tool-count scaling study and the fast-forward ablation. The scripts read them
from the original sibling folders (`scripts/common.py`); in this repository they are
`../tool_count_scaling/results/cells/` (gzipped), `../live_vllm_tool_lists/data/` and
`inputs/fastforward_off_cells/` (gzipped), so a rerun needs the paths adjusted.
