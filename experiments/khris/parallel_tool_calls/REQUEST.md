# P1 — Parallel tool calls: is there slack, and does the contract allow using it?

Written 2026-11-16, before any replay or oracle run. Requested by the advisor (minutes relayed
2026-11-15): "if KV reuse has no room left, check whether tool-call (CPU) time is the bottleneck
and try running calls in parallel". The user asked for "a small experiment" on 2026-11-16.

No model inference and no GPU. Everything is computed from the KV4 and KV5 logs, by replaying
them through the vendored ACORN (`416bf99`, unmodified), and from scripted schedulers that stand
in for the model.

## 1. Questions

- **Q1.** How often do Qwen3-4B and Qwen3-8B already put several tool calls in one turn, and what
  happens to those calls?
- **Q2.** Which of those batches could have been approved as a whole and run at the same time
  without breaking a contract or a data dependency?
- **Q3.** How many rounds does an episode need if calls are batched as much as the contracts and
  the data flow allow (an upper bound that no model has to reach)?
- **Q4.** At what tool latency would any of this change episode time, given the LLM time we
  measured on the L40S?

## 2. What was already seen (disclosure)

Seen on 2026-11-16 before this file was written:

- Calls per turn in the 14 cells below. Example: 4B STABLE native has 412 proposed calls in 235
  turns, 96 turns with two or more calls; customer_service is 1.0 call per turn in every cell.
- One full 4B STABLE episode (aircraft `a_00127`): its first turn holds three calls.
- The five contract libraries and ACORN's `loop.py` / `control.py`. ACORN validates the calls of
  one turn in order, each against the state the earlier ones left, and executes them one by one.
- KV4's post-hoc latency table: 4B native cells take 6.3–6.4 s per episode on vLLM at
  concurrency 1.
- From the 2026-11-15 post-hoc reading: tools + controller are 0.1% of wall time.

Not seen: any per-call outcome by position, any `verify_batch` result, any oracle schedule, any
number in Part D. Part A is therefore descriptive. The gates in §4 and the thresholds in §6 were
fixed here, before Parts B–D were computed.

## 3. Inputs (read-only)

14 cells × 60 episodes (first 12 rows × 5 SOP-Bench domains), listed in `configs/cells.json`:

- KV4 native list, fast-forward on: 4B `FULLINV`, `HINT`, `STEP_M` (mps), `STABLE`, `STEP_M`
  (cuda); 8B `STEP`, `STEP_M`, `FULLINV`, `STABLE`, `HINT`.
- KV5 native list, fast-forward off: 4B `STEP`, `STEP_M`, `FULLINV`, `STABLE`.
- LLM time: `KV4/results/latency_{4b,8b}_c1.jsonl` (vLLM 0.31.0 replay on one L40S, bf16,
  concurrency 1), for the cells that file covers.

## 4. Method

Terms. A **call** is one tool call ACORN executed, including the final `submit_result`. A
**round** is a set of calls dispatched together. A **batch** is the executed calls of one model
turn when there are two or more.

### Part A — what the logs show (no replay)

Per cell and domain: turns, proposed calls, calls per turn, share of turns with ≥ 2 calls.

### Part B — replay through ACORN

Each logged episode is replayed with a model stub that returns the logged turns. The stub is the
only change; contracts, masking, validation, tools and the auditor are ACORN's.

- **Gate G1 (replay identity).** For every episode the replay must reproduce the logged
  admissible tool list at every decision and the logged `ok`, `submitted`, `status`,
  `model_calls`, `symbolic_steps`, `blocked`, `blocked_reasons`, `audit` and `final_text`. A cell
  with any mismatch is reported and dropped from Parts B–D.
- **B1 outcome by position.** Each proposed call gets its position in the turn (1, 2, …) and its
  outcome: executed, blocked by a contract, blocked by the workflow stage, unknown tool.
- **B2 batch classes.** For every batch, at the state before the turn:
  - *approvable in advance*: ACORN's `verify_batch` allows every call in the logged order. It
    steps the monitors as if each earlier call succeeded with no result, so a call that needs a
    sibling's result is not allowed.
  - *order-free*: `verify_batch` allows every call in every order (all permutations up to 5
    calls; above that the reversal plus 200 seeded random orders).
  - *data-independent*: no call has an input that is an output of a sibling. The data-flow graph
    comes from `toolspecs.json` (inputs), the adapter's `OUTPUT_COLUMNS` plus observed result
    keys (outputs), and `PROMPT_FIELDS` (task inputs, never a dependency).
  - **parallel-safe** = order-free and data-independent.
- **B3 extensional check.** Each episode is replayed again with every *clean* batch (all proposed
  calls executed) reversed. For a clean batch classed order-free, the reversed run must execute
  the same calls and reach the same controller state signature before every later decision, the
  same final facts and the same audit. Disagreements are counted.
- **B4 CPU time.** Controller and tool time per call from ACORN's own timers during the replay
  (Mac M5 Max), and the time of the order-free check per batch. Descriptive.
- **B5 guessed inputs.** For every executed call with an input that another tool produces:
  was the producer executed in an earlier turn, in the same turn, or not yet? When the producer
  ran, does the value the model passed equal the producer's real output? The simulated tools look
  results up by record key and ignore these inputs, so a wrong value changes nothing here.

### Part C — oracle schedules

A scripted scheduler replaces the model, under ACORN's `acorn` condition (fast-forward on, so
`submit_result` is executed by ACORN and the episode is graded). The **reference calls** of an
episode are the executed calls of a 60/60 cell, with their logged arguments: 8B `STABLE` and,
separately, 4B `STABLE` (cuda).

- `SEQ`: one reference call per turn, the first whose tool is exposed.
- `PAR`: every remaining reference call whose tool is exposed and whose inputs are available
  (producer executed in an earlier round, or not part of the reference set), reduced greedily in
  reference order to an order-free set.
- `PAR-C`: as `PAR` without the input test (contract only).
- `DATA`: longest path in the data-flow graph over the reference calls (computed, not run).

`submit_result` counts as one more call and one more round in every schedule.

- **Gate G2 (oracle validity).** Every `SEQ`, `PAR` and `PAR-C` episode must end with `ok`, a
  clean audit, 0 blocked proposals and no reference call left; `PAR` and `PAR-C` also with each
  batch reversed and in 2 seeded random orders. Failing episodes are reported and excluded.

### Part D — time model (arithmetic on logged quantities, not a measurement)

Tool latency `t` ∈ {0.005, 0.1, 0.5, 1, 5} s per call, the same for every tool. `L` = the
episode's LLM time on the L40S (sum of `wave_s`). `n` = executed calls.

- `T_seq = L + n·t` — what the harness does today.
- `T_batch = L + r·t`, `r` = rounds when each parallel-safe batch of the model's own turns runs
  together and every other call runs alone.
- `T_oracle = L + R_PAR·t` on the reference cells, with `L` unchanged.
- Break-even latency `t* = L / n`: where sequential tool time equals LLM time.

Reported as medians and means over episodes, per cell and per domain.

## 5. Predictions (recorded before the runs)

1. At `t` = 5 ms no schedule changes episode time by more than 1%.
2. Oracle slack `n / R_PAR` by domain: aircraft ≥ 2.0; patient_intake ≥ 2.0; content_flagging
   1.3–2.0; warehouse 1.5–2.5; customer_service ≤ 1.3.
3. `R_PAR = max(R_PAR-C, R_DATA)` in at least 90% of episodes: the contracts add no ordering
   beyond the data flow.
4. Calls at position ≥ 2 are blocked more often than calls at position 1 in every cell with at
   least 20 multi-call turns.
5. B3 finds 0 disagreements.

## 6. Reading rule

"Parallel execution is worth a real run on this benchmark" only if, at `t` = 1 s, the median
`T_seq / T_batch` is ≥ 1.25 in both STABLE fast-forward-on cells, or the median
`T_seq / T_oracle` is ≥ 1.5 in at least 3 of 5 domains. Otherwise the report says how much slack
exists and stops. Either way the result is a model of time under injected latency; nothing is
executed concurrently.

## 7. Limits known in advance

- Simulated lookup tools: latency is injected on paper and is uniform.
- Five domains, 60 episodes, one stream. No load, no KV-cache eviction during tool waits.
- `L` comes from replays of the fast-forward-on cells. A model that batched more would also
  re-read less, so `T_oracle` slightly overstates LLM time.
- The data-flow graph is name-based. A dependency carried under a different parameter name is
  missed.
- `verify_batch` models a sibling as "succeeded, result unknown". A guard that depends on a
  sibling's result value is only caught by B3.

## 8. Out of scope

Real concurrent execution, speculative execution during decoding, 8B fast-forward-off cells (not
run yet in KV5), distractor cells, any change to ACORN.

## 9. Amendment A1 (2026-11-16, written before the new cells were replayed)

KV5's four 8B fast-forward-off cells finished on 2026-11-16 after P1 was closed (§8 left them out
as "not run yet"). The user asked for P1 to be redone with them. A1 adds them as input cells:
`8b_STEP_native_na_cuda_ffoff`, `8b_STEP_M_native_na_cuda_ffoff`,
`8b_FULLINV_native_far_cuda_ffoff`, `8b_STABLE_native_far_cuda_ffoff` (KV5, 60 episodes each),
giving 18 cells and 1,080 episodes.

- Same code, same gates. G1 must hold on the 240 new episodes; if it fails, stop and report.
- Nothing else changes: the reference cells, the oracle (Part C), the time model (Part D) and the
  reading rule stay on the fast-forward-on STABLE cells. The new cells have no vLLM latency log,
  so they get Parts A, B and the post-hoc table only.
- Seen before writing this: the new files' record count (60 each), `ok` counts (43, 41, 39, 42)
  and field names. No call-level content.
- Expectation: these cells repeat the 8B fast-forward-on decisions up to the hand-off and add the
  model's own `submit_result` turn, so calls per turn and batch classes should match the
  fast-forward-on 8B cells closely. Prediction 4 and the post-hoc duplicate count are re-read on
  the new cells; predictions 1–3 and the reading rule cannot change.
- The 14-cell outputs are kept unchanged in `results/v1_14cells/` (`g1.json`, `summary.json`,
  `tables.md`, `checksums.json`, `completion.json`, `README.md`). The 14 existing
  `results/replay/*.jsonl` files are not rewritten: the new cells are replayed with
  `replay.py --cell`.
