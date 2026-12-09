# Checker scaling sweep: how the runtime check's CPU time scales with contracts, trace length and tools

Names that remain in data files and records are explained in [`../README.md`](../README.md).

Status on 2026-12-07: **done.** CPU only, no LLM, no GPU. Pre-registration: `REQUEST.md`
(§1–§9 before the pilot, §12 the approved pre-run section). Running log: `PROGRESS.md`. All
generated tables: `results/analysis/tables.md`; one tidy CSV per curve family in
`results/analysis/csv/`.

Question (from the CS 262A project proposal: "how verification overhead changes with contract complexity,
number of tools, trace length"): for each checker, how does the CPU time of one runtime check
change with the number of contracts K, the trace length T (calls already made) and the number
of tools N, for three operations: **verify** one proposed call, compute the **admissible set**
over all N tools, and the one-time **setup**.

The checkers are reported under their own names throughout; there is no single "ContrAgent"
number:

- **AC**: ACORN (`416bf99`), contracts written with its own builders.
- **AC_LTL**: ACORN running the exact ContrAgent formulas (control).
- **CA_G**: ContrAgent's core incremental API (`ContrAgent.guard_before`, `e517b35`).
- **CA_L**: the ContrAgent path that the [native-catalog enforcement study](../native_catalog_enforcement/)
  ran (the `LiveEnforcer` of ContrAgent's UCSB SOPBench integration, which re-grounds and
  re-evaluates the whole trace for every contract on every check).
- **AC_C**: ACORN with its probe cache on (secondary column, admissible set only).

**Neither checker builds an explicit automaton.** ACORN's monitor, which its own documentation
calls a DFA monitor, is ContrAgent's lazy formula-progression monitor (the class is named
`DFAEvaluator`): its state is the residual formula still to be
satisfied, rewritten once per event. Nothing is compiled into states at setup, so there are no
automaton state counts; residual formula size (AST nodes) is reported instead.

## Results first

Apple M5 Max, Python 3.12.10. Medians of 30 timed repetitions (10 for 28 rows whose single call
took over 1 s, flagged R in the tables). Base point: N = 32 tools, K = 16 contracts (precedence, at-most and
obligation rules in turn), T = 16 calls; one-factor curves pool 3 rule-set seeds.

### 1. Base point

| Variant | Verify (allowed call) | Verify, blocked call | CA_G cold verify | Admissible set (32 tools) | Setup |
|---|---|---|---|---|---|
| AC | 0.095 ms | 0.096 ms | | 2.59 ms | 0.072 ms |
| AC_LTL | 0.103 ms | 0.105 ms | | 2.86 ms | 0.285 ms |
| CA_G | 0.219 ms | 0.262 ms | 1.11 ms | 34.9 ms | 1.50 ms |
| CA_L | 3.23 ms | 3.23 ms | | 102 ms | 1.51 ms |
| AC_C (cache on, warm) | | | | 0.212 ms | |

One LLM decision is 1.20 s (Qwen3-4B on vLLM, the changing-list warm mean from the
[tool-count scaling study](../tool_count_scaling/)). At the base point every verify costs under
0.3% of that, and the admissible set costs 0.2% (AC), 2.9% (CA_G) and 8.5% (CA_L).

### 2. Scaling, per variant

Slope = pooled log-log slope over the curve (time ∝ x^slope), with its 95% bootstrap interval
over repetitions; the per-seed slopes are in `results/analysis/tables.md`. "grows": the interval's
lower end > 0.1; "flat": the interval inside [−0.1, 0.1]; otherwise "not determined". The
intervals are narrow because they reflect timing noise only; the spread between seeds is larger
where noted.

**AC (ACORN).**
- Verify grows with K but is **flat in T** and nearly flat in N.
  - K: 0.50 [0.50, 0.50]; 0.76 over K ≥ 16; 0.96 over the K extension 256–1024. A fixed cost of about 40 µs dominates at small K. 0.044 ms at K = 1, 0.73 ms at K = 256, 2.86 ms at K = 1024.
  - T: 0.04 [0.04, 0.04], flat; 0.080 ms at T = 0, 0.105 ms at T = 256. At K = 256 verify even falls slightly with T (0.83 → 0.72 ms) as residuals discharge.
  - N: 0.10 [0.10, 0.10], labelled "grows" by a hair: 0.071 ms at N = 8, 0.105 ms at N = 256.
- Admissible set ≈ N probes.
  - N: 1.11 [1.11, 1.11]; 23.4 ms at N = 256.
  - K: 0.56 [0.56, 0.56] (0.81 over K ≥ 16); 22.9 ms at K = 256, 90.7 ms at K = 1024.
  - T: flat, 0.04 [0.04, 0.05].
- Setup: about 4 µs per contract.

**AC_LTL (ACORN engine, ContrAgent formulas).**
- Verify is as AC in K (0.53) and N (flat, 0.03).
- Verify **grows in T**: 0.13 [0.13, 0.13]. Per-seed slopes 0.16, 0.03 and 0.20, so the trend depends on the trace. 0.076 ms at T = 0, 0.179 ms at T = 256; 1.78 ms at K = 256, T = 256.
- The cause is the obligation formula: every trigger leaves a copy of the residual "g is forbidden until b" until b comes, and copies are not merged. Residual size at K = 16 grows from 138 nodes (T = 0) to 309 / 117 / 511 nodes (T = 256, seeds 1 / 2 / 3). ACORN's own fact form stays at 82–103 nodes.
- Setup: 17 µs per contract, because it parses the formula text.

**CA_G (ContrAgent core, `guard_before`).**
- Warm verify grows with K and is **flat in T**.
  - K: 0.77 [0.77, 0.77] (0.93 over K ≥ 16); 0.042 ms at K = 1, 2.78 ms at K = 256.
  - T: 0.07 [0.07, 0.07]; 0.20–0.30 ms across T = 1–256.
  - N: flat, 0.00.
- Cold verify (after an undone probe or a block) grows with **T and K**.
  - T: 0.84 [0.84, 0.84] (1.12 over T ≥ 16); 0.19 ms at T = 0, 26.9 ms at T = 256.
  - K: 0.76 [0.76, 0.76].
  - 304 ms at K = 256, T = 256.
- Blocked-call verify: T slope 0.23 [0.23, 0.24]; 0.26 ms at the base point, 0.75 ms at T = 256, 6.3 ms at K = 256, T = 256. ContrAgent re-evaluates the trace prefix to decide whether the violation is fresh before it rolls back.
- Admissible set grows with K, T and N.
  - K: 0.77 [0.77, 0.77]; T: 0.85 [0.85, 0.85]; N: 1.04 [1.04, 1.04].
  - 834 ms at T = 256, 435 ms at K = 256, 270 ms at N = 256; 9.5 s at K = T = 256.
- Setup: 83 µs per contract (YAML and formula parsing).
- **How often a deployment is on the cold path (from the code, not a measurement).** A deployment that computes CA_G's admissible set at every step makes N probes per step.
  - The first probe after a committed call is warm. Every probe is then undone: an allowed probe by `rollback_last_event`, a blocked one by `guard_before` itself. Each undo resets the verifier.
  - So probes 2..N are cold, and so is the check of the call the model then writes: N of the N + 1 checks per step, 32 of 33 (97%) at N = 32.
  - A deployment that only verifies the model's calls is cold only on the check after a blocked call.

**CA_L (ContrAgent, LiveEnforcer path as the native-catalog enforcement study ran it).**
- Verify grows **linearly in K and slightly faster than linearly in T**.
  - K: 0.98 [0.98, 0.98]; T: 1.06 [1.06, 1.07] (1.17 over T ≥ 16).
  - 0.16 ms at T = 0, 81 ms at T = 256; 50 ms at K = 256.
  - **1.26 s at K = 256, T = 256, about one whole LLM decision.**
  - N: 0.12 [0.12, 0.12], "grows": 2.5 ms at N = 8, 3.8 ms at N = 256. N-sweep rule sets and traces differ by N.
- Admissible set = N full probes.
  - K: 0.99; T: 1.07; N: 1.12.
  - 1.6 s at K = 256, 2.6 s at T = 256, 0.96 s at N = 256; **40 s at K = T = 256**.
- Setup: 83 µs per contract, the same code as CA_G.

**AC_C (ACORN admissible set, probe cache on and warm).**
- 0.21 ms at the base point, 12× below uncached AC.
- Flat in T (−0.01); grows with K (0.86) and N (1.05). 2.8 ms at K = 256, 1.8 ms at N = 256.
- The timed calls are cache lookups at a state seen in the warm-up. This is the best case, not a first visit.

**Template and formula size.**
- Pure precedence, at-most and obligation rule sets give similar K slopes. For verify, the admissible set and setup they are within about 0.1 of each other in every variant; the largest gap is AC_LTL verify (0.47–0.58, obligation steepest). The blocked-call verify differs more (up to 0.19). Template choice changes the K scaling little.
- The formula-size axis (m alternatives per precedence rule, m = 1–16) changes setup:
  - AC 0.08 → 0.35 ms; CA_G and CA_L 1.5 → 3.2–3.3 ms.
- Verify does not track formula size:
  - It **falls** for AC and AC_LTL (0.095 → 0.049 ms). With more alternatives, more rules are already discharged by T = 16: at m ≥ 8 all 16 residuals are `True` (16 nodes).
  - It **rises** for CA_G (0.20 → 0.38 ms). A reading of the code, not profiled: every `guard_before` re-walks every formula to collect its content atoms (`TraceVerifier.sync_from_contracts`), whatever the residual.
  - CA_L is flat (3.4–3.7 ms).
  - The m axis therefore mixes formula size with how early the trace discharges the rules.

### 3. Crossings of 1% and 10% of a 1.20 s LLM decision (12 ms, 120 ms)

Labelled arithmetic on the measured medians: the first grid point whose pooled median reaches the
threshold, with the other two factors at the base point. Fitted power-law crossings are in
`results/analysis/tables.md`.

| Variant, operation | 12 ms (1%) | 120 ms (10%) |
|---|---|---|
| AC verify | not reached inside the grid (max 0.83 ms; 2.9 ms at K = 1024, extension) | not reached |
| AC_LTL verify | not reached (max 1.78 ms at K = T = 256; 3.3 ms at K = 1024, extension) | not reached |
| AC admissible | K = 256 or N = 256 | not reached inside the grid (90.7 ms at K = 1024, extension) |
| AC_C admissible | not reached (max 2.9 ms) | not reached |
| CA_G warm verify | not reached (max 3.8 ms at K = T = 256) | not reached |
| CA_G cold verify | K = 256 or T = 256; in the K × T grid also K = 64 at T = 64 and K = 256 at T = 16 | only K = T = 256 (304 ms) |
| CA_G admissible | K = 4, T = 4 or N = 16 | K = 64, T = 64 or N = 128 |
| CA_L verify | K = 64 or T = 64 | not reached on the one-factor curves (max 81 ms); in the K × T grid at K = 64, T = 256 (317 ms) and K = 256, T = 64 (268 ms) |
| CA_L admissible | K = 2, T = 2 or N = 8 | K = 32, T = 32 or N = 64 |

### 4. Real contracts (Part A)

**ContrAgent, CA_L path.** The UCSB SOPBench contracts of the
[native-catalog enforcement study](../native_catalog_enforcement/) on all 97 of that study's
oracle episodes (84 test + 13 dev, each row marked), 39–70 contracts and 17–31 tools per domain,
as that study's LiveEnforcer applied them. An oracle episode follows the benchmark's reference
path of calls, with no model.

| Measure | Non-goal calls | Goal calls |
|---|---|---|
| Verify at T = 0 | 0.58 ms | |
| Verify at T = 5 | 3.8 ms | 4.6 ms |
| Verify at T = 6 | | 5.4 ms |
| Verify, per-domain medians | 0.85–2.1 ms | 2.8–7.7 ms (also deep-copies the live database) |

The admissible set over all tools costs 10–16 ms at T = 0 and 49–103 ms at the last position
(T = 4–6). Re-timed, that study's feasibility probe gives 15.7 ms (16.0 in the original) at T = 0 and
73.7 ms (72.6 in the original) after 4 calls.

CA_G was not run on the real contracts. The approved design's Part A uses the LiveEnforcer path
only (see Deviations).

**ACORN (AC).** ACORN's five Amazon SOP-Bench libraries (8–23 contracts, 5–11 tools) on the 60
oracle paths of the [parallel tool call study](../parallel_tool_calls/), with fast-forward on
(ACORN itself executes the steps its contracts fully determine, without the model).
- Verify: 0.06–0.10 ms, flat in T (0.064 ms at T = 0, 0.081 ms at T = 7).
- Admissible set, cache off: 0.23–0.93 ms.
- Admissible set, cache on (a copy of the episode's own cache, as the adapter runs): 0.02–0.05 ms, with a 100% hit share in four domains.
- customer_service is the exception: 0.80 ms at a 26% hit share. A plausible reading of the code, not checked: steps where an obligation is due skip the mask, so the cache holds no entries for those states.

### 5. Predictions (REQUEST.md §8) against outcomes

1. ContrAgent grows with T and K, in the refined ranges: **held.**
   - CA_L verify: T 1.06, K 0.98.
   - CA_G warm verify: K 0.77, T 0.07 (predicted < 0.3).
   - CA_G cold verify: T 0.84. CA_G admissible set: T 0.85.
2. ACORN verify flat in T, grows with K at slope 0.6–1.0: **partly.** Flat in T held (0.04). The K slope is 0.50 over the whole curve, below the range, because a fixed ~40 µs dominates at small K. It is 0.76 over K ≥ 16 and 0.96 at K = 256–1024.
3. AC_LTL verify grows with T: **held** (0.13), but one of three seeds is nearly flat (0.03).
4. Admissible N slope 0.8–1.2 for AC and CA_L, and verify flat in N for every variant: **did not hold as written.** The admissible slopes fit (1.11, 1.12), and AC_LTL and CA_G verify are flat in N. AC verify (0.10) and CA_L verify (0.12) are labelled "grows". The N-sweep rule sets and traces change with N.
5. Setup linear in K, and ContrAgent costs more per contract: **held**, with "linear" read as a slope over K ≥ 16 within 0.8–1.2. That reading was fixed after the prediction, which gave no number.
   - Slopes over K ≥ 16 are 0.95–0.98.
   - Per contract: 4.0 µs (AC), 17 µs (AC_LTL), 83 µs (CA_G and CA_L).
6. At the base point every verify < 12 ms, and CA_G / CA_L admissible ≥ 12 ms there and ≥ 120 ms inside the grid: **held** (verify 0.095–3.2 ms; admissible 35 and 102 ms; 120 ms reached by both).

## How to read this

- ACORN's per-call cost depends on the number of contracts and hardly at all on how long the
  session has run: the monitors keep residual formulas in memory and a check probes each one.
- ContrAgent's core API is the same in a session that only verifies the model's calls. It
  becomes trace-length dependent as soon as calls are probed and undone (cold path),
  and computing the admissible set that way puts almost every check on the cold path.
- The LiveEnforcer path the native-catalog enforcement study ran is linear in K × T for every
  check by construction. Its
  admissible set passes 10% of an LLM decision at about 32 contracts × 32 calls with 32 tools.
- For hiding or masking tools (an admissible set every step), the cost ranking at the base point
  is AC_C 0.2 ms < AC 2.6 ms < CA_G 35 ms < CA_L 102 ms.

## Method

### What is timed

Each timed sample is one call into the pinned upstream code. The run used `vendor/` copies that
were byte-identical to the pinned commits (`results/gates/vendor.json`); `vendor/` is not part of
this copy (see `IMPORT_NOTES.md`).

| Variant | Verify | Admissible set | Setup |
|---|---|---|---|
| AC | `Controller.verify` → `SymbolicController.validate`: snapshot, probe and restore of every monitor | `Controller.mask`, one probe per tool, probe cache off | `compile_contracts` |
| AC_LTL | as AC, rules are `CustomRule`s with the ContrAgent formula | as AC | as AC (parses the formula text) |
| CA_G | `ContrAgent.guard_before`: appends the call, syncs the verifier incrementally (backend "dfa"), steps each contract's monitor; a blocked call is rolled back | no API; one `guard_before` per tool, each allowed probe undone with `supervisor.rollback_last_event()` | `load_config` + `config_to_system` (YAML + parse) |
| CA_L | `LiveEnforcer._violations_on(events + [candidate])`: for each contract, ground the whole trace, then stateless evaluation | the same probe per tool | `load_config` + `resolve_entry` |
| AC_C | (not cached) | `Controller.mask` with one probe cache shared by all sessions of a point, warmed by the warm-up repetitions | |

File and line references are in REQUEST.md §3. CA_G has a second verify regime. **Warm**
(primary) is the call after a committed call. **Cold** is the call right after an undone probe;
the rollback reset the verifier, so it re-grounds all T events and replays every monitor.

### Rule sets (Part B)

`scripts/generator.py` writes each rule set in both languages: a ContrAgent YAML library and
ACORN builder calls.

| Template | Meaning | ContrAgent | ACORN |
|---|---|---|---|
| PREC | b only after a | `(!called(b) U called(a)) \| G(!called(b))` | `action(b).requires_before(a)` |
| PRECM | b only after one of a_1..a_m | `(!called(b) U (called(a_1) \| … \| called(a_m))) \| G(!called(b))` | `action(b).requires_before(a_1, …, a_m)` |
| ATMOST | t at most c times | `G(called(t) -> count(t) <= c)` | `action(t).at_most(c)` |
| OBL | after a, g is forbidden until b | `G(called(a) -> X((!called(g) U called(b)) \| G(!called(g))))` | a fact: `after(a).asserts(f)`, `after(b).invalidates(f)`, `action(g).forbidden_when(f)` |

PREC, PRECM and ATMOST compile to the same formula in both checkers. OBL does not, because
ACORN's builders have no conditional precedence. AC_LTL runs ContrAgent's formula inside ACORN.

Other details of the rule sets:
- Half of the tools are never the guarded side of a rule, so traces never dead-end.
- Rule lists are prefix-nested in K.
- Each trace is a random admissible walk drawn under the largest rule set of its curve. A point
  uses the first K rules and the first T calls, so a sweep changes one factor at a time.

Grid (`configs/grid_full.json`, 193 points):
- Mixed K sweep (K = 1…256, T = 16), T sweep (T = 0…256, K = 16) and N sweep (N = 8…256,
  K = T = 16), each with seeds 1–3.
- Pure-template K sweeps (precedence, at-most, obligation), seeds 1–3.
- The m axis (m = 1…16), seeds 1–3.
- The K extension (K = 256, 512, 1024; AC and AC_LTL only; outside the common fits), seeds 1–3.
- The K × T grid (K, T ∈ {0/1, 4, 16, 64, 256}), seed 1.

### Timing

- `time.perf_counter_ns`, one process per variant, main thread.
- Before every sample (untimed): the state is rebuilt (fresh session with T committed calls),
  then `gc.collect()`; GC is disabled only during the timed call.
- Repetitions: 3 warm-ups and 30 timed. A point whose first warm-up took over 1 s got 10 timed
  repetitions (28 rows, flagged R).
- Point order is shuffled within each seed (order seed 20261207, recorded).
- Noise floor and load average are recorded at the start and end of every process.
- Slopes are OLS fits per seed of log(median) on log(x), pooled as the mean of the per-seed
  slopes. The 95% interval comes from 2,000 bootstrap draws resampling repetitions within each
  (seed, point).
- The analysis script was frozen before the run (`results/frozen_before_full_run.sha256`).

### Part A

- ContrAgent: the native-catalog enforcement study's own episode loop, arm BLOCK (check the
  finished call and refuse it), native catalog, with its oracle policy. Before
  each call, verify and the all-tools probe are timed at the enforcer's state.
- ACORN: the parallel tool call study's oracle episodes, run one call at a time (SEQ). A pre-execution hook times `verify` and `mask` at the
  controller's state, with the cache off and with a copy of the episode's cache.
- Both import the source studies' code read-only. Their vendor copies were byte-identical to
  this study's.

## Gates

| Gate | Result |
|---|---|
| G1 equivalence (pilot battery) | PASS: 84 rule sets × 4 variants, 344,736 verdicts, 0 disagreements with the independent oracle (`results/gates/g1.json`) |
| G1 on the post-checkpoint rule sets (PRECM, pure K = 256, K = 512 / 1024, AC_C) | PASS: 33 rule lists, 88,416 verdicts, 0 disagreements (`results/gates/g1_ext.json`) |
| G1 inside the sweep | every one of the 3,942 timed rows returned the oracle's verdict on every repetition |
| G2 real-contract fidelity | PASS in the timed run: ContrAgent 97 of 97 native-catalog enforcement episodes (397 positions) reproduce that study's logged outcomes and grader fields, 0 probe / enforcer mismatches; ACORN 60 of 60 parallel-tool-call episodes (398 positions) reproduce that study's logged fields, every verify ALLOW (`results/part_a/*_g2.json`) |
| G3 repeatability (base point, two processes, tolerance 1.15) | PASS before the pilot (largest ratio 1.088), PASS at the start of the full chain (largest ratio 1.035, CA_G session at 5 µs; `g3_start.json`), PASS at its end (largest ratio 1.063, CA_L session at 0.7 µs; all others ≤ 1.030; `g3_end.json`) |
| G4 noise floor | PASS: empty-op median 42–83 ns in every process (two ticks of the 41.7 ns clock), start / end within 2×. 163 rows below 10× the floor are flagged: all CA_L session creation (0.5–0.7 µs) |

Unit and equivalence tests: 38 pass (`sh reproduce.sh test`).

## Deviations

- The end-of-chain gate script crashed in its G4 part on a relative path (my bug), after G3-end
  had passed. The chain printed STOP. I fixed the path handling and re-ran only the gate
  evaluation on the recorded data, with no new timing; G4 passed.
- Part A times only the CA_L path for ContrAgent, because that is how the SOPBench contracts are
  applied (LiveEnforcer grounding). CA_G on the real contracts was not part of the approved
  design and was not run.
- AC_C uses a cache shared across the sessions of a point. It is a configuration switch; it
  measures warm lookups, not first visits. A per-session cache would only add misses.
- PRECM rule sets are pure: all 16 rules have the same m.
- Prediction 5's "linear" was operationalised after the fact (slope over K ≥ 16 within 0.8–1.2).

## Limits

- Synthetic rule templates. Real libraries (Part A) are small: 8–70 contracts and up to 6 calls.
- One machine (Apple M5 Max), Python 3.12.10; both checkers are Python implementations, and the
  numbers say nothing about a compiled monitor.
- ACORN and ContrAgent express the obligation template differently (fact vs temporal formula).
  The AC_LTL control shows the encoding matters for T scaling.
- The N sweep uses a different rule set and trace for each N; the m axis mixes formula size with
  how early the trace discharges the rules.
- Desktop processes were running during timing (WindowServer, a wallpaper extension and the
  Claude Code session that ran the experiment; load average 2.3–3.4 at the process boundaries). No other experiment ran.
  G3 at start and end agree within 6%.
- Bootstrap intervals cover timing noise within a seed only; rule-set variation shows in the
  per-seed slopes (for example AC_LTL's T slope 0.16 / 0.03 / 0.20).
- Crossing points are arithmetic against one fixed LLM latency (1.20 s, Qwen3-4B on an L40S).
- Only the 30 (or 10) timed repetitions per point; no CPU pinning or frequency control is
  available on macOS.

## Layout

```
REQUEST.md PLAN.md PROGRESS.md README.md reproduce.sh environment.json requirements.lock
checksums.json completion.json
configs/   grid_full.json grid_pilot.json grid_g3.json rules_sha256_before_ext.json
scripts/   generator.py oracle.py checkers.py timing.py sweep.py make_grids.py analysis.py
           gate_g1.py gate_g1_ext.py gate_g3_g4.py part_a_contragent.py part_a_acorn.py
           run_full.sh verify_vendor.py summarize_pilot.py common.py
tests/     test_oracle.py test_generator.py test_equivalence.py
results/   sweep/ (raw JSONL per variant + rule libraries), part_a/, analysis/ (tables.md,
           slopes.json, predictions.md, csv/), gates/, pilot/ (development data), recon/,
           run_full.log, frozen_before_full_run.sha256
```

Not in this copy: `vendor/` (ACORN `416bf99`, ContrAgent `e517b35`, unmodified). ACORN at the
same commit is in [`dependencies/sources/ACORN`](../../../dependencies/sources/ACORN/); the
ContrAgent revision is recorded by commit in `IMPORT_NOTES.md`.

`sh reproduce.sh full` reruns the timed chain (about 1.5 h). `sh reproduce.sh analysis` rebuilds
the tables from the raw JSONL. Both expect the original `.runtime` environment and `vendor/`
copies; `IMPORT_NOTES.md` says what a rerun from this copy needs.
