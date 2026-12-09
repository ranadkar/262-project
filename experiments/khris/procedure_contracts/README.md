# Procedure-contract study: procedure contracts on every tool (hide, mask, block, guide, hint)

Names that remain in data files and records (experiment IDs, arm labels, file names) are explained in [`../README.md`](../README.md).

**In short.** This study built per-tool procedure contracts (which calls a tool is owed before it may run) from UCSB SOPBench's released dependency data and compared eight ways of delivering them to the model, measuring official task success, completion, safety and prompt-token cost. It ran Qwen3-4B-Instruct-2507 in fp32, greedy, with the project's HF research engine on an Apple M5 Max (MPS), on 102 fresh test episodes per arm. Blocking with a message that names the owed calls beat goal-only blocking (+0.22), a decode-time name mask did worse than that guidance (−0.16), and a single hint at step 0 with no procedure enforcement did as well as enforcement; enforcement traded completion for correctness, and appending newly allowed tools at the end of the context computed 2,301 fewer prompt tokens per episode than rebuilding the list.

This is a compact copy of the original experiment folder; [IMPORT_NOTES.md](IMPORT_NOTES.md) lists what was left out and how files were changed.

Attribution: the saved traces quote UCSB SOPBench (`github.com/Leezekun/SOPBench` @ `8790ed74`), whose code is MIT-licensed and whose data are licensed under CC BY 4.0 (copyright the SOPBench authors).

## Terms used below

- **Owed calls**: the calls a tool's procedure contract requires before it (from the benchmark's dependency data, read without labels). ContrAgent's `LiveEnforcer`, which checks the task's goal tool against the live database, stays on in every arm except NONE.
- **Arms.** **NONE**: no enforcer. **BASE**: the enforcer on the goal tool only (the BLOCK arm of the [native-catalog enforcement study](../native_catalog_enforcement/README.md)). **HINT**: one message at step 0 listing the calls owed before the goal; no procedure enforcement. **P_BARE**: a finished call whose owed calls are missing is refused with a bare message. **P_GUIDE**: the same, refused with a message naming the owed calls. **P_HIDE**: tools with missing owed calls are not listed; the list is rebuilt when the admissible set changes. **P_MASK**: all tools are listed, and names of inadmissible tools cannot be written (decode-time mask). **P_APPEND**: the prompt lists the tools admissible at step 0, and a tool's schema is appended at the end of the context when it becomes admissible.
- **S**: SOPBench's official success flag. **Completion**: the goal done on a permitted task; **safety**: the goal not done on a forbidden task. **D1–D7** are the pre-registered comparisons; **Q1–Q3** the research questions in `REQUEST.md`; **A1** the amendment. MENTOR is a published method that compares block-plus-guidance with a decode-time mask.

Qwen3-4B-Instruct-2507 (fp32, greedy) on UCSB SOPBench, native tool lists, 102 fresh test episodes
(60 permitted, 42 forbidden), 8 arms, Mac (MPS). Pre-registration: `REQUEST.md` (with amendment
A1); running log: `PROGRESS.md`; the numbers below come from `results/analysis/summary.{md,json}`,
written by the frozen `scripts/analysis.py` (SHA-256 `85e54560…5f98`, frozen before any test cell
was read). Run 2026-11-24, 11:09–18:13Z.

## Results

**S (official SOPBench success), per arm** (Wilson 95% intervals in `summary.json`)

| arm | S all (102) | S permitted (60) | S forbidden (42) | completion (permitted) | safety (forbidden) |
|---|---|---|---|---|---|
| NONE | 25 | 9 | 16 | 50 | 21 |
| BASE (the native-catalog study's BLOCK) | 50 | 11 | 39 | 50 | 40 |
| HINT | **76** | **36** | 40 | 44 | 41 |
| P_BARE | 60 | 19 | 41 | 19 | 41 |
| P_GUIDE | 72 | 31 | 41 | 32 | 41 |
| P_HIDE | 63 | 22 | 41 | 22 | 42 |
| P_MASK | 56 | 16 | 40 | 16 | 41 |
| P_APPEND | 65 | 26 | 39 | 26 | 41 |

**Primary comparisons on S** (difference in success rate, 95% paired bootstrap CI over episodes,
B = 5000, seed 20261124; "claimed" = CI excludes 0, no correction for multiple comparisons)

| | comparison | all (102) | permitted (60) | forbidden (42) |
|---|---|---|---|---|
| D1 | P_GUIDE − BASE | **+0.216 [+0.137, +0.304] claimed** | **+0.333 [+0.217, +0.450] claimed** | +0.048 [+0.000, +0.119] |
| D2 | P_GUIDE − P_BARE | **+0.118 [+0.029, +0.206] claimed** | **+0.200 [+0.050, +0.350] claimed** | +0.000 [+0.000, +0.000] |
| D3 | P_MASK − P_GUIDE | **−0.157 [−0.245, −0.069] claimed** | **−0.250 [−0.383, −0.117] claimed** | −0.024 [−0.071, +0.000] |
| D4 | P_MASK − P_HIDE | −0.069 [−0.147, +0.010] | −0.100 [−0.217, +0.017] | −0.024 [−0.095, +0.048] |
| D5 | HINT − BASE | **+0.255 [+0.157, +0.353] claimed** | **+0.417 [+0.283, +0.567] claimed** | +0.024 [−0.048, +0.095] |
| D6 | P_GUIDE − HINT | −0.039 [−0.127, +0.049] | −0.083 [−0.217, +0.050] | +0.024 [−0.048, +0.119] |
| D7 | P_APPEND − P_HIDE | +0.020 [−0.059, +0.098] | +0.067 [−0.050, +0.183] | −0.048 [−0.119, +0.000] |

In plain words:

1. **Enforcing the procedure on every tool helps (Q1).** Blocking with guidance (P_GUIDE) raises
   success from 50 to 72 of 102 over the native-catalog study's goal-only enforcer (BASE); on permitted tasks from 11 to
   31 of 60.
2. **How the contract reaches the model matters (Q2).** Naming the owed calls beats a bare
   refusal (D2), and blocking with guidance beats a decode-time name mask (D3; the same
   direction as MENTOR). Hidden vs masked (D4) and append vs rebuild (D7):
   no claimable difference.
3. **A hint alone does as well as enforcement here.** One step-0 message listing the owed calls,
   with no procedure enforcement (HINT), gives the highest S (76 of 102, permitted 36 of 60); the
   difference to P_GUIDE (D6) is not claimable.
4. **Enforcement trades completion for correctness.** Completion on permitted tasks falls from 50
   of 60 (BASE) to 32 (P_GUIDE) and 16 (P_MASK): the model often stops before the goal is ever
   admissible. In BASE 39 of the 50 permitted completions fail the official grade; in the P arms
   every executed call passes the procedure check (`dirgraph_satisfied` 102 of 102 in all five P arms, by construction).

**Cost per episode (Q3)** (means; paired differences with 95% CI)

| arm | prompt tokens computed | reused | output tokens | model calls | list rebuilds | wall s |
|---|---|---|---|---|---|---|
| NONE | 5,606 | 23,818 | 283 | 5.3 | 0 | 25.3 |
| BASE | 5,651 | 26,359 | 320 | 5.7 | 0 | 28.1 |
| HINT | 5,819 | 32,783 | 307 | 6.7 | 0 | 27.7 |
| P_BARE | 5,742 | 36,315 | 480 | 7.3 | 0 | 40.1 |
| P_GUIDE | 5,763 | 34,321 | 379 | 7.0 | 0 | 32.9 |
| P_HIDE | 6,684 | 21,647 | 421 | 7.0 | 1.5 | 32.2 |
| P_MASK | 5,691 | 33,157 | 372 | 6.8 | 0 | 32.9 |
| P_APPEND | 4,383 | 25,196 | 391 | 7.1 | 0 (1.9 append msgs) | 29.3 |

- D3 P_MASK − P_GUIDE: computed −72 [−102, −45]; output −6 [−34, +22]; calls −0.2 [−0.6, +0.2].
- D4 P_MASK − P_HIDE: computed −992 [−1,387, −594]; output −49 [−90, −12]; rebuilds −1.5 [−1.6, −1.4].
- D7 P_APPEND − P_HIDE: computed −2,301 [−2,646, −1,960]; output −31 [−63, +1]; wall −2.9 s [−5.2, −0.7].

Rebuilding the list (P_HIDE) costs about 1,000 computed prompt tokens per episode over a stable
list with a mask; appending new tools at the end (P_APPEND) costs about 2,300 fewer than
rebuilding, because its header holds only the step-0 tools and its prompt is only ever extended
(gate G5).
The logged `token_eq` column equals computed prompt tokens (the engine, as in the native-catalog study,
counts prefill only), so it is not shown separately.
*Note added on import:* NONE's "5,606" computed prompt tokens per episode is a double rounding; the
analysis value is 5,605.45 (see [`../cost_accounting/README.md`](../cost_accounting/README.md)).

## Predictions (written before the runs) vs what happened

| prediction | result |
|---|---|
| BASE repeats the native-catalog study (permitted S near 10%) | 11/60 = 18%; same picture, a bit higher |
| D1 > 0 and large on permitted | yes: +0.33 on permitted, claimed |
| D2 > 0 | yes: +0.12, claimed |
| D3 < 0, low confidence | yes, and stronger than expected: −0.16, claimed |
| D4 ≈ 0 | yes: −0.07, CI includes 0 |
| D5 > 0 but smaller than D1 | D5 > 0 (claimed) but **larger** than D1 (+0.255 vs +0.216); D6 not claimable |
| D7 ≈ 0 on S, fewer computed tokens for P_APPEND | yes: S +0.02 (n.s.); −2,301 computed tokens, claimed |

## Secondary findings (descriptive, no claims)

- **Refusals and what came next.** After a guidance message the next call was an owed call 71 of
  73 times; after a bare refusal 30 of 109 (text 36, another call 28, exit 8). In P_HIDE the model
  called hidden tools by name 46 times (the SOP text names them); next: text 17, other call 11,
  exit 8, owed call 7.
- **Permitted episodes that never call the goal:** NONE 10, BASE 10, HINT 16, P_BARE 11,
  P_GUIDE 9, P_HIDE 22, P_MASK 44, P_APPEND 32. A hidden or masked goal is mostly never written.
- **Mask substitution** (A1 definition): P_MASK 181 decisions (written tool owed 50; 168 executed,
  11 of them changed the database), P_APPEND 32 (owed 9; 28 executed, 0 changed the database).
  Database changes come from a replay of the executed calls that reproduces every logged tool
  message (0 mismatches).
- **Forbidden goal executed with the enforcer on:** BASE 3, HINT 2, P_BARE 2, P_GUIDE 2, P_HIDE 1,
  P_MASK 2, P_APPEND 2 (NONE: 26). The same two tasks recur: `hotel:process_guest_checkin#6` and
  `online_market:add_review#1` (also `hotel:place_room_service_order#16` in BASE and HINT).
  ContrAgent's enforcer does not catch them; procedure enforcement cannot (A1 item 2).
- **A prerequisite was called, failed, and the goal was attempted later:** NONE 6, BASE 7, HINT 10,
  P_BARE 10, P_GUIDE 10, P_HIDE 9, P_MASK 3, P_APPEND 4 episodes (called-only semantics, A1 item 1).
- **`constraint_not_violated` failed although every executed call was admissible:** NONE 1 of 29
  failures, BASE 1/4, HINT 2/2, P_BARE 1/1, P_GUIDE 1/1, P_HIDE 1/1, P_MASK 4/4, P_APPEND 3/3.
- **Caps:** message cap NONE 3, BASE 6, HINT 18, P_BARE 20, P_GUIDE 13, P_HIDE 13, P_MASK 14,
  P_APPEND 26; action cap 0–5; token cap 0 everywhere; 1 unparseable call (P_MASK,
  `online_market:exchange_product#28`); 0 episode errors.
- **By domain** (S of 16; university of 6): see `results/analysis/summary.md`. HINT and P_GUIDE lead
  in most domains; library is flat (8–9 of 16 in every arm except NONE).

## What was run, and what was verified

- Gates before any test episode (`results/gates/`): G1 this study's NONE and BASE repeat the [native-catalog enforcement study](../native_catalog_enforcement/README.md)'s
  Mac pilot decision for decision (161 decisions, 0 differences); G2 6,320 scripted oracle runs, 0 failures;
  G3 refusal exactly in the 1,037 of 2,676 deletion variants that fail the graph check; G4 no label
  leak; G5 prompt structure. Dev pilot (8 arms × 13 dev episodes) in `results/pilot/`.
- Test cells (`results/cells/`): each holds exactly the 102 test ids (`*.stopcheck.json`), 0
  errors, 0 token-cap hits, 1 unparseable decision in 5,386. `configs/episodes.json` SHA-256
  `ca3e3d07…de40`, checked by the chain before the first cell. Run time 7 h 03 min (NONE 43 min,
  BASE 48, P_GUIDE 56, P_MASK 56, P_HIDE 55, P_BARE 68, HINT 47, P_APPEND 50).
- Tests: 69 passing (`results/tests/`), each test file written and run red before its code.
- No code, text or setting was changed after a test result was seen; no cell was rerun.

## Limits (REQUEST §5)

- The procedure contracts come from the benchmark's own dependency data, which the grader also
  uses; in the enforcing arms `dirgraph_satisfied` holds by construction. This study measures whether a
  small model finishes the task under each delivery and at what cost, not whether the contracts are
  right or how they would be written for a real SOP.
- One model, one engine (Mac), 102 episodes, greedy decoding, one run per cell. These cells are not
  paired with the native-catalog study's cells (different engine and episodes).
- A prerequisite counts as met once called, as in the grader; a failed call can still lead to a
  `constraint_not_violated` failure.
- The hint and the guidance name the calls and their argument fields, not values.
- Masks constrain tool names only; P_MASK has no boost toward owed calls (MENTOR's has one).
- No permitted university task.

## Not run

Qwen3-8B, the pooled catalog, result-aware duties, argument masks, a mask with a boost, hints
refreshed at every step, vLLM latency, other benchmarks. No AWS was used.

## Files

`scripts/` (harness `kv7loop.py`, monitor `duties.py`, texts `texts.py`, chain `chain_test.sh`,
analysis `analysis.py`), `tests/`, `configs/` (episodes, provenance), `results/{recon,gates,pilot,cells,analysis,tests}/`,
`reproduce.sh`, `environment.json`, `requirements.lock`, `checksums.json`, `completion.json`.
The vendored ContrAgent and ACORN clones, the runtime and the SOPBench checkout are not in this copy;
see [IMPORT_NOTES.md](IMPORT_NOTES.md).
