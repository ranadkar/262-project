# RV1: How the runtime check's CPU time scales with contracts, trace length and tools

Pre-registration. Written 2026-12-07, before the pilot gates ran. Status: **design awaiting
approval** (the planning session approves the design before the full sweep). Everything the
full sweep needs is fixed here except the items listed in §10 (open choices); any change after
approval is an amendment in §11 with its date and reason.

Language: English. Dates absolute. No LLM, no GPU. Apple M5 Max, Python 3.12.10.

## 1. Question

How does the CPU time of the runtime contract check, per tool call, change with

- (a) the number of contracts K,
- (b) the trace length T (calls already made in the session),
- (c) the number of tools N,

for each of the two checkers the project uses (ContrAgent `e517b35`, ACORN `416bf99`), for three
operations: **verify** one proposed call, compute the **admissible set** over all N tools, and the
one-time **setup** (load / compile the contract set)?

Context: the systems-class proposal promises "how verification overhead changes with contract
complexity, number of tools, trace length". Existing data: ACORN 0.41–0.50 ms per executed call
(P1, no breakdown); one KV6 probe, ContrAgent 26 tools × 56 contracts, 16.0 ms per full probe at
an empty trace and 72.6 ms after 4 calls (`../KV6_native_catalog/results/recon/probe_cost.txt`).

## 2. Inputs (read-only)

- Upstream code, unmodified, copied into `vendor/` (ACORN from P1, ContrAgent from KV6, which
  carries `benchmarks/SOPBench/contragent_eval`). `results/gates/vendor.json`: every tracked file
  of `acorn/` and `contragent/` (and the SOPBench harness) is byte-identical (git blob hash) to the
  pinned commits in KV2's clones; the same holds for KV6's and P1's vendor copies, which Part A
  imports read-only.
- Part A paths: KV6's oracle paths (`../KV6_native_catalog/configs/episodes.json`, 97 episodes,
  logged outcomes in `results/gates/g2.json`); P1's oracle SEQ paths (`../P1_parallel_tool_calls/
  results/replay/8b_STABLE_native_far_cuda.jsonl` reference calls, logged rows in
  `results/oracle.jsonl`, 60 episodes).
- Runtime: `.runtime` → `~/ucb-capstone-runtime/RV1_checker_scaling/.runtime` (symlinks to KV2's
  venv and SOP-Bench packs). KV2's venv has editable installs of KV2's vendor; `scripts/common.py`
  puts RV1's vendor first and `check_vendor()` raises otherwise. All scripts run with `python -I -B`.

## 3. Checkers and operations (what each timed call is)

No checker builds an explicit automaton. ACORN's "DFA monitor" is ContrAgent's
`DFAEvaluator`, a lazy formula-progression monitor (`contragent/formulas/dfa_evaluator.py:1-32,
436-532`): its state is the residual formula; nothing is enumerated at setup. Both checkers
therefore share the formula AST and the progression engine; they differ in what surrounds it.

| Variant | Verify | Admissible set | Commit (untimed, builds state) | Setup |
|---|---|---|---|---|
| **AC** ACORN | `Controller.verify` (controller.py:277) → `SymbolicController.validate` (control.py:325-337): deep-copies the grounding, probes every monitor with snapshot/restore (backend.py:104-108, 134-152) | `Controller.mask` (controller.py:243) → `admissible_actions` (control.py:253-278), one probe per tool, probe cache off | `Controller.commit(call, ToolResult(ok=True))` (controller.py:288) → `update` (control.py:588-657) | `compile_contracts` (contracts.py:393-436); session = `Controller(...)` (one `DFAEvaluator` per contract, backend.py:131-132) |
| **CA_G** ContrAgent core | `ContrAgent.guard_before(tool, {})` (core.py:339, 421-463) → `Supervisor.check_action` (supervisor.py:170-211): append the event, `TraceVerifier.sync` (verifier.py:376-419, incremental) and every contract's DFA (backend `"dfa"`, supervisor.py:96; verifier.py:494-532) | **no API**; one `guard_before` per tool, each allowed probe undone with `supervisor.rollback_last_event()` (supervisor.py:147-155); a blocked probe is rolled back by `guard_before` itself (core.py:635-646). Every rollback resets the verifier (verifier.py:352-374), so the next probe re-grounds the whole trace | `guard_before` of an allowed call (it stays in the trace) | `load_config` + `config_to_system` (config.py:278-339, 495-528; YAML + formula parse); session = `ContrAgent(system=...)` |
| **CA_L** ContrAgent, SOPBench `LiveEnforcer` path (what KV6 ran) | `LiveEnforcer._violations_on(events + [candidate])` (enforce.py:142-161) → per contract `eval_runner._eval_contract_on_trace` (eval_runner.py:296-308): ground the whole trace, stateless evaluator | the same probe per tool (KV6 `recon_probe_cost.py`) | append the grounded event (enforce.py:275-279) | `load_config` + `resolve_entry` per contract (enforce.py:54-82) |
| **AC_LTL** control | ACORN, every rule a `CustomRule` holding the ContrAgent formula | as AC | as AC | as AC |

CA_G has a second verify regime, **verify_cold**: the call right after a probe that was undone
(or a call that was blocked), when the verifier must re-ground all T events and replay every
DFA. It is timed separately because it is what an admissible-set loop or a block-and-retry
causes. For each verify, two proposals are timed: **allowed** (the next call of the trace;
primary) and **blocked** (the first tool, in tool order, that the oracle forbids at T; secondary,
skipped where none exists).

## 4. Design

### 4.1 Part A, real contracts

- **ContrAgent**: `scripts/part_a_contragent.py`. KV6's own `loop.run_episode`, arm BLOCK, native
  catalog, KV6's `OraclePolicy` and the episode's oracle variant, all 97 KV6 oracle episodes (84
  test + 13 dev; 7 domains, 18–32 tools). Before each call, at the enforcer's state, time verify
  (the call with its arguments) and the admissible set (every native tool, empty arguments).
  Contract count per episode = `len(LiveEnforcer.parsed)` (YAML + live overlay + the task's
  compiled SOP tree). Also re-times KV6's recon probe (bank `transfer_funds#6`).
- **ACORN**: `scripts/part_a_acorn.py`. P1's `oracle_episode` logic, policy SEQ, condition
  `acorn` (fast-forward on, as P1 ran it), 60 episodes, 5 domains. A pre-execution hook (runs
  before every executed call, symbolic ones included) times verify and the admissible set over
  all registered tools at the controller state before the call. Per domain: contract, tool, fact
  and obligation counts.
- Reported per domain: median verify and admissible time by trace position T (median over
  episodes of each (episode, position)'s median), with K and N.
- ACORN on ContrAgent's SOPBench YAML is not run: KV6's recon found ACORN marks all 355 of those
  contracts argument-dependent, so its mask returns every tool (`../KV6_native_catalog/results/
  recon/RECON.md` §3d).

### 4.2 Part B, synthetic sweep: rule templates

`scripts/generator.py`. Tools `t000..t{N-1}`; the first ⌈N/2⌉ are *constrained* (may be the
guarded side of a rule), the rest *free* (never guarded), so a trace never dead-ends. Rule i uses
template PREC, ATMOST, OBL in turn; parameters from one seeded stream, duplicates rejected, so
rule lists are prefix-nested in K and all rules are distinct (ContrAgent's verifier shares one
monitor between structurally equal formulas; a duplicate would be free there and not in ACORN).

| Template | Meaning | ContrAgent (YAML `ltl:`) | ACORN (own builders) | Same AST? |
|---|---|---|---|---|
| PREC {a, b} | b only after a | `(!called(b) U called(a)) \| G(!called(b))` | `action(b).requires_before(a)` | yes |
| ATMOST {t, c} | t at most c times (c = 1 + earlier ATMOST rules on t) | `G(called(t) -> count(t) <= c)` | `action(t).at_most(c)` | yes |
| OBL {a, b, g} | after a, g is forbidden until b | `G(called(a) -> X((!called(g) U called(b)) \| G(!called(g))))` | facts: `after(a).asserts(f)`, `after(b).invalidates(f)`, `action(g).forbidden_when(f)` | no: ACORN's builders have no conditional precedence; its native form is a fact. AC_LTL holds the ContrAgent formula |

Not expressible in both, so not used: an eventuality ("b must eventually be called").
ContrAgent decides liveness only at session end (a pending `?` never blocks, verifier.py:527-532);
ACORN's `when(fact).obligates(tool)` is operational (fast-forward or a narrowed tool set), not
a verify-time rule. Argument-dependent rules: ACORN keeps them out of the mask
(contracts.py:81-116); not used here.

Independent oracle: `scripts/oracle.py` (plain Python over the call list, shares no code).

### 4.3 Part B grid (`configs/grid_full.json`, from `scripts/make_grids.py`)

- **main family**, N = 32: one rule list of K_ref = 256 rules and one random admissible trace of
  T_max = 256 calls (+1 proposal), seed 1. Point (K, T) uses the first K rules and first T calls.
  The trace is admissible under all 256 rules, hence under every prefix, so the K and T sweeps
  change one factor at a time.
  - K sweep: K ∈ {1, 2, 4, 8, 16, 32, 64, 128, 256} at T = 16
  - T sweep: T ∈ {0, 1, 2, 4, 8, 16, 32, 64, 128, 256} at K = 16
  - K × T grid: K ∈ {1, 4, 16, 64, 256} × T ∈ {0, 4, 16, 64, 256}
  - 34 distinct points; base point K = 16, T = 16, N = 32.
- **N sweep**: N ∈ {8, 16, 32, 64, 128, 256} at K = 16, T = 16; per N its own 16 rules and a
  trace drawn under them.
- Every point × variant × op: 30 timed repetitions after 3 warm-up runs.

## 5. Timing method (`scripts/timing.py`)

`time.perf_counter_ns` (mach_absolute_time on macOS), one process, main thread, one variant per
process, nothing else running. Each sample: build the state (untimed; a fresh session with the T
calls committed, or the probe-and-undo for verify_cold), `gc.collect()`, `gc.disable()`, time one
call of the operation, `gc.enable()`. The first 3 samples are discarded. Reported per point:
median, p95, IQR (q1, q3), min, max, n; all samples are kept in the JSONL. A state is rebuilt for
every sample for every op (some ops mutate: CA_G guard_before commits or resets, ACORN's mask
logs to its tracer); Part A reuses the state because its two ops are read-only there. Noise
floor: the same loop around an empty operation, 200 samples, at the start and end of every
process. Machine, OS, Python and clock are written into every output.

## 6. Gates (stop on failure)

- **G1 equivalence** (`scripts/gate_g1.py`, red tests first in `tests/`). Templates PREC, ATMOST,
  OBL, mixed × N ∈ {8, 32} × K ∈ {1, 4, 16, 64 (N = 32)} × 3 seeds, 40-call traces. For every
  position and every tool: (a) the admissible set from one long-lived session per variant that
  keeps committing after each probe, and (b) verify on a fresh session (CA_G also cold) must equal
  the oracle for AC, AC_LTL, CA_G, CA_L. In addition every timed call in the pilot and the sweep
  records whether it returned the oracle's verdict. **Pass = 0 disagreements.**
- **G2 real-contract fidelity.** ContrAgent: on all 97 KV6 oracle episodes, the episode run with
  the timing wraps reproduces KV6's logged BLOCK-native outcomes list, S and grader fields, and
  every timed verify verdict equals the enforcer's own decision at that call. ACORN: on all 60 P1
  oracle SEQ episodes, the run with the timing hook reproduces P1's logged fields (valid, n,
  rounds, round_tools, ok, status, blocked, left, symbolic_steps, proc_clean) and every timed
  verify returns ALLOW. **Pass = 0 differences.**
- **G3 repeatability.** The base point (N 32, K 16, T 16), all variants and ops, 30 reps, run in
  two separate processes. **Pass = for every (variant, op), max/min of the two medians ≤ 1.15.**
- **G4 noise floor.** Pass = the harness's empty-op median is ≤ 1 µs and its start and end values
  in each process are within 2× of each other. Every reported median below 10× its process's
  noise floor is **flagged** in every table.

## 7. Analysis (frozen before the sweep; `scripts/analysis.py`, to be written after approval)

- Per variant × op × axis (K at T = 16; T at K = 16; N at K = T = 16): OLS slope b of
  log(median) on log(x) over the sweep points with x ≥ 1 (T = 0 is excluded from the T slope and
  reported separately). 95% interval: 2,000 bootstrap draws, each resampling the 30 samples within
  every point and refitting. Secondary: the same slope over x ≥ 16 (large-size behaviour), and
  local slopes between neighbouring points (descriptive).
- Reading of a slope: **grows** if the interval's lower end > 0.1; **flat** if the interval lies
  inside [−0.1, 0.1]; otherwise **unclear**.
- K × T grid: medians as a table per variant × op; descriptive only.
- **LLM-share arithmetic (labelled arithmetic, not a measurement):** one LLM decision = 1.20 s
  (KV4, Qwen3-4B STEP+M on vLLM, L40S, warm mean per decision, `../KV4_distractor_scaling/
  README.md:133`). For each variant × op: the smallest grid point whose median reaches 12 ms (1%)
  and 120 ms (10%), and the K, T or N at which the fitted power law along each axis reaches them,
  stated only within 4× beyond the measured range.
- Part A: per-domain tables (K, N, verify and admissible medians by T); the KV6 recon probe
  re-timed next to its 16.0 / 72.6 ms.
- Diagnostics reported with every curve: residual formula size at T (AC, AC_LTL, CA_G), share of
  constrained tools in the prefix, admissible-set size.

## 8. Predictions (written before the pilot; informed by the recon probe of 2026-12-07)

A single-run recon probe at four corner points (`results/recon/feasibility_2026-12-07.txt`,
development data) was run before these were written.

1. (planning session) ContrAgent's per-call time grows with T and with K. Refined: CA_L verify
   grows with both (T slope 0.7–1.2, K slope 0.8–1.1); CA_G warm verify grows with K (0.6–1.1)
   and is flat or weakly growing in T (< 0.3); CA_G verify_cold and admissible grow with T
   (0.7–1.2).
2. (planning session) ACORN's verify is flat in T and grows with K. Refined: AC verify T slope in
   [−0.1, 0.1], K slope 0.6–1.0.
3. AC_LTL verify grows with T (residual copies of the OBL formula pile up while an obligation is
   open; ACORN's fact form has no such growth).
4. Admissible set ≈ N × verify for AC and CA_L (N slope 0.8–1.2); verify is flat in N for every
   variant.
5. Setup is linear in K for every variant; ContrAgent's setup (YAML + parse) costs more than
   ACORN's per contract.
6. At the base point every variant's verify is below 12 ms (1% of an LLM decision); the
   admissible set of CA_G and CA_L passes 12 ms at the base point and 120 ms within the grid.

These are predictions, not targets.

## 9. Outputs

`results/gates/` (vendor, g1–g4), `results/pilot/` (development data), `results/sweep/` (after
approval), `results/part_a/`, `results/tables.md`, `README.md` (results first), `checksums.json`,
`completion.json`.

## 10. Open choices for the planning session

Asked at the checkpoint (2026-12-07); answered the same day, see §12.

## 11. Amendments

None after the run started. §12 is the pre-run section written after approval and before any
timed run of the full design.

## 12. Pre-run section, 2026-12-07 (approved design; written before the full run)

The planning session approved the design on 2026-12-07 and accepted the recon changes: no
automaton in either checker, so residual formula size is reported; two ContrAgent paths (CA_G,
CA_L); the AC_LTL control; CA_G verify_cold; free tools and the shared satisfying trace; CA_L
state built without per-commit checks; ACORN not run on ContrAgent's SOPBench YAML. Answers to
the ten open choices, and what they mean in the code:

1. All four variants: AC, CA_G, CA_L, AC_LTL.
2. CA_G and CA_L are reported under their own names everywhere: CA_L is the path KV6's
   experiments ran (LiveEnforcer), CA_G is ContrAgent's core incremental API. No single
   "ContrAgent" number.
3. CA_G: warm verify is primary; cold verify and the blocked-proposal cost are secondary and
   reported next to it. The README states, from the code and not as a measurement, how often a
   deployment that probes for the admissible set every step is on the cold path.
4. Three rule-set seeds (1, 2, 3) for the one-factor sweeps (K, T, N); one seed (1) for the
   K × T grid. Slopes: fitted per seed, pooled as the mean of the per-seed slopes (equal to OLS
   with one intercept per seed); the bootstrap resamples repetitions within each (seed, point);
   the per-seed slopes are printed as the spread.
5. Pure-template K sweeps: all PREC, all ATMOST, all OBL rule sets, K ∈ {1, …, 256}, seeds 1–3,
   at T = 16, N = 32 (`generator.rules(32, 256, seed, mix=(tpl,))`, trace of 16 calls drawn under
   the 256 rules; K uses the first K rules).
6. Formula-size axis: template PRECM "b only after one of a_1..a_m", m ∈ {1, 2, 4, 8, 16}, at the
   base point (N 32, K 16, T 16), seeds 1–3. Each rule set is 16 PRECM rules, all with the same m
   (pure, so the axis changes formula size only; `generator.rules_precm`, its own seed stream).
   ACORN `action(b).requires_before(a_1, …, a_m)`; ContrAgent `(!called(b) U (called(a_1) | … |
   called(a_m))) | G(!called(b))`; both compile to the same AST (checked). G1 covers these exact
   rule sets before they are timed (`scripts/gate_g1_ext.py`).
7. Part A ACORN: fast-forward on (condition "acorn", as P1 ran it and G2 checked). The
   admissible set is timed with the probe cache off (primary, comparable to Part B) and on
   ("as the adapter runs": a copy of the episode's own per-episode cache as it stands before the
   call, hit share recorded; the episode's cache is never touched). Part B: cache off is primary;
   variant AC_C (ACORN with `Controller(cache=...)`, a configuration switch only) adds the
   admissible set with the cache on for the three mixed one-factor sweeps. AC_C shares one cache
   across the sessions of a point, so the warm-up reps fill it and the timed calls are cache
   lookups (a warm cache; hit counts recorded). Verify is never cached in ACORN.
8. Part A ContrAgent: all 97 episodes, each row marked dev or test; goal and non-goal calls
   reported apart.
9. K extension for AC and AC_LTL only: K ∈ {256, 512, 1024} at T 16, N 32, seeds 1–3, rules
   `generator.rules(32, 1024, seed)` (the first 256 are byte-identical to `rules(32, 256, seed)`;
   the generator is unchanged for every existing template, checked against the hashes in
   `configs/rules_sha256_before_ext.json`), trace of 16 calls drawn under the 1024 rules. Labelled
   "extension", kept out of the common-grid fits. G1 runs on these rule sets too.
10. Labels: "grows" when the 95% interval's lower end is above 0.1; "flat" when the whole
    interval lies inside [−0.1, 0.1]; anything else "not determined". The slope and its interval
    are always printed beside the label.

Full grid (`configs/grid_full.json`, 193 points): mixed K sweep, T sweep, N sweep × 3 seeds (AC,
AC_LTL, CA_G, CA_L, and AC_C for the admissible set); K × T grid, seed 1; pure-template K sweeps
× 3 seeds; PRECM m axis × 3 seeds; K extension × 3 seeds (AC, AC_LTL). 30 timed reps after 3
warm-ups, except as below.

**Timing hygiene, fixed before the run:**

- Order: within each process (one variant), points run grouped by seed (1, 2, 3), in an order
  shuffled within each seed by `random.Random(f"{order_seed}|{variant}|{seed}")`, order_seed =
  20261207. Every row records its position ("order") and the first noise-floor row the full order.
- G3 is run at the start and at the end of the chain (base point, all variants and ops, two
  separate processes each time, tolerance 1.15 on max/min of the medians). If the end-of-chain
  repeat fails, stop and report instead of writing results.
- Load average (`os.getloadavg`) recorded at the start and end of every process and of the
  chain; anything else heavy that ran is noted in PROGRESS.md. Nothing else of ours runs.
- **Reduced repetitions for slow operations:** at every (point, op), the first warm-up sample
  decides. If it takes over 1.0 s, there is no further warm-up and the point gets 10 timed reps
  (never below 10); otherwise 2 more warm-ups and 30 timed reps. Rows carry `reduced_reps` and
  every table flags them (R).
- Run-time estimate from the pilot: about 1.25 h for Part B, about 15 min for Part A, a few
  minutes for the two G3 repeats; within the 4 h limit, so nothing is cut. If the actual run
  passes 4 h, the K × T grid's slowest CA_L corner (K 256, T 256) is cut first and said so.
- Chain order: G1-ext (must pass) → G3 start → sweep AC, AC_C, AC_LTL, CA_G, CA_L → Part A
  ContrAgent (97 episodes) and ACORN (60 episodes), 30 reps after 3 warm-ups, with the G2 checks
  → G3 end → G4 → analysis.

**Analysis** (`scripts/analysis.py`, frozen before the run; sha256 recorded in PROGRESS.md): per
operation and variant, median, p95, IQR per point; pooled slopes with intervals and labels; setup
against K; residual formula size against T; crossing points of 12 ms and 120 ms as labelled
arithmetic, "not reached inside the grid" where so; each §8 prediction against its outcome, one
line each (prediction 5 says "linear" without a number; it is read as a slope over K ≥ 16 within
0.8–1.2, stated in that line); one tidy CSV per curve family (`results/analysis/csv/`).
