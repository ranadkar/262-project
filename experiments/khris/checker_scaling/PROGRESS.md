# RV1 progress log

Resume here. Dates absolute. Long runs: one variant per process, sequential, nothing else
running while anything is timed.

## 2026-12-07

- Brief from the planning session (Fable): CPU-only scaling of the runtime check with K, T, N for
  ContrAgent and ACORN; stop at the checkpoint after the pilot gates.
- Folder, runtime (`~/ucb-capstone-runtime/RV1_checker_scaling/.runtime`: symlinks to KV2's venv
  and SOP-Bench packs; no new packages), `vendor/` copied from P1 (ACORN) and KV6 (ContrAgent).
  `results/gates/vendor.json`: RV1, KV6 and P1 copies of `acorn/` and `contragent/` byte-identical
  to `416bf99` / `e517b35` (P1's ContrAgent lacks `benchmarks/`, which P1 never used).
- Recon: API map and template expressibility in REQUEST.md §3, §4.2. Findings that changed the
  brief's design: (1) neither checker builds an automaton (lazy formula progression), so there
  is no state count; residual formula size is reported instead; (2) ContrAgent has two runtime
  paths (core `guard_before`, incremental; and the SOPBench `LiveEnforcer` path KV6 ran, which
  re-grounds the whole trace per contract per probe), both timed (CA_G, CA_L); (3) ContrAgent has
  no admissible-set API, and every rollback of a probe resets its verifier; (4) OBL has no native
  ACORN builder, ACORN's own form is a fact; AC_LTL added as a control.
- Recon feasibility probe, single runs (`results/recon/feasibility_2026-12-07.txt`). CA_L built
  its state with a check per commit (O(T^2)); changed to an unchecked append (state identical, G1
  compares verdicts separately).
- Tests written first and run red (`results/tests/red_2026-12-07.txt`: 3 collection errors,
  modules missing), then implemented; 30 tests pass.
- REQUEST.md (pre-registration) and PLAN.md written before the pilot gates.
- G2 fidelity (no timing reps): ACORN 60 of 60 P1 oracle SEQ episodes, 398 positions, 0
  differences, every verify ALLOW; ContrAgent 97 of 97 KV6 episodes, 397 positions, 0
  differences, 0 probe/enforcer mismatches. Both PASS.
- G1 PASS (`results/gates/g1.json`): 84 rule sets (PREC / ATMOST / OBL / mixed x N 8, 32 x K
  1-64 x 3 seeds) x 4 variants, 344,736 verdicts (admissible sets on a long-lived session + verify
  on fresh sessions, CA_G also cold), 0 disagreements with the oracle; the oracle blocks 16.6% of
  (position, tool) pairs. 716 s.
- 21:5x: started the timed chain (nothing else running): pilot grid, all 4 variants
  (`results/pilot/*.jsonl`), then G3 (base point twice, `results/gates/g3_run{1,2}/`), then the
  Part A pilot (`results/pilot/part_a/`). Log: `results/pilot/run.log`.
- 21:37-21:48 timed chain done, 0 errors.
  - Pilot grid (9 points x 4 variants, 10 reps; corner K=256,T=256 5 reps): 189 timed points,
    0 verdicts differing from the oracle. Development data only: `results/pilot/summary.txt`.
  - G3 PASS (`results/gates/g3.json`): base point twice in separate processes, largest ratio of
    medians 1.088 (CA_G session, 5 us); CA_G admissible 1.076; all others <= 1.03.
  - G4 PASS (`results/gates/g4.json`): 12 processes, empty-op median 42-83 ns, start/end within 2x.
    9 points flagged (< 10x floor): CA_L session at every pilot point (0.6-0.8 us).
  - Part A pilot (reps 10; ContrAgent 27 episodes, ACORN 10): G2 again PASS on those episodes.
    KV6's recon probe re-timed: 16.2 ms (KV6 16.0) at T=0 and 77.1 ms (KV6 72.6) at T=4.
    Per-domain dev table: `results/pilot/part_a/summary_dev.txt`.
  - Run-time estimate for grid_full.json, 30 reps: about 0.9 h for Part B (CA_L admissible about
    37 min of it, the K=T=256 point alone about 22 min) plus about 15 min for Part A.
- analysis.py drafted (not frozen); tested only after approval.
- STOPPED at the checkpoint. Waiting for the planning session's answers to the open choices
  below. Do not run the full sweep, write the results README or edit the root AGENTS.md first.

## Open choices (checkpoint 2026-12-07)

1. Variants in the full sweep: AC, CA_G, CA_L, and AC_LTL as a control (proposed: all four).
2. Which ContrAgent path is "ContrAgent" in the headline: CA_G (core online API) or CA_L (the
   LiveEnforcer path KV6 ran; source of 16.0 / 72.6 ms). Proposed: report both, named so.
3. CA_G verify regimes: warm (after a committed call) primary, cold (after an undone probe or a
   block) secondary; blocked proposal secondary for all variants.
4. Rule-set seeds: 1 (as pilot) or 3 per point (bootstrap over rule sets too; about 3x run time).
5. Per-template K sweeps (pure PREC / ATMOST / OBL sets) in addition to the mixed set.
6. Formula-size axis expressible natively in both: PREC with m alternative prerequisites,
   m in {1, 2, 4, 8, 16} (ACORN requires_before(*tools); ContrAgent disjunction). Not added.
7. Part A ACORN: condition "acorn" (fast-forward on, as P1) or "mask"; admissible timed with the
   probe cache off (now) and/or on (the adapter's real setting).
8. Part A ContrAgent: all 97 episodes (test + dev) or the 84 test episodes; report goal and
   non-goal calls apart (goal calls deep-copy the DB in LiveEnforcer's grounding).
9. Extend K beyond 256 for ACORN only (it never reaches 12 ms for verify inside the grid).
10. Confirm the slope reading thresholds (grows: lower end > 0.1; flat: inside [-0.1, 0.1]).

## 2026-12-07, after approval

- Planning session approved the design with answers to the ten choices and timing-hygiene rules;
  recorded in REQUEST.md §12 (pre-run section) before any timed run of the full design.
- Code added: template PRECM (`generator.rules_precm`, own seed stream), variant AC_C (ACORN
  probe cache on, shared warm cache per point), reduced-repetition rule (`timing.measure_adaptive`),
  randomised point order per seed, load average in every process, `make_grids.py` full grid
  (193 points), `gate_g1_ext.py`, cache-on column in `part_a_acorn.py`, `run_full.sh`, the
  analysis rewritten for per-seed pooled slopes, labels, CSVs, crossings and predictions.
  Existing rule sets unchanged: 84 hashes in `configs/rules_sha256_before_ext.json` reproduce,
  and `rules(32, 1024, s)[:256] == rules(32, 256, s)`. 38 tests pass.
- A smoke run of the new sweep (70 points, 3 reps, scratchpad, development only) and of the
  analysis on it ran without errors; not results.
- Frozen before the full run: `results/frozen_before_full_run.sha256` (analysis.py 58a531cb…,
  sweep.py 6119ceb0…, timing.py ef360f13…, grid_full.json a9079545…).
- Bash heredocs containing triple quotes hung the shell twice (the edit had already been
  written); no effect on files; avoided since.
- G1-ext PASS (`results/gates/g1_ext.json`): 33 rule lists (PRECM m 1-16, pure templates at
  K 256, K 512 / 1024, AC_C on the mixed lists), 88,416 verdicts, 0 disagreements, 384 s.
- 22:05-23:33 full chain (`results/run_full.log`; nothing else of ours running; desktop processes
  only, load average 2.3-3.4 at the process boundaries):
  - G3 start PASS (largest ratio 1.035), G4 start PASS.
  - Sweeps: AC 22:05, AC_C 22:10, AC_LTL 22:11, CA_G 22:17-22:38, CA_L 22:38-23:17. 3,942 timed
    rows, 0 verdicts differing from the oracle, 28 rows with reduced repetitions (>1 s rule).
  - Part A ContrAgent 23:17-23:31 (97 episodes, 397 positions, G2 PASS in the timed run);
    Part A ACORN 23:31-23:32 (60 episodes, 398 positions, G2 PASS, cache off and on).
  - G3 end PASS (largest ratio 1.063). The G4 part of the same gate script then crashed on a
    relative path (`Path.relative_to` with a relative `results/sweep`), so the chain printed
    STOP. Fixed (`.resolve()`), re-ran only `gate_g3_g4.py --tag end --g4-dirs results/sweep` on
    the recorded data, no new timing: G3 end PASS, G4 end PASS (163 rows flagged, all CA_L
    session creation at 0.5-0.7 us).
- Analysis (frozen script, sha256 58a531cb… unchanged): `results/analysis/` (tables.md,
  slopes.json, predictions.md, kxt_crossings.json, csv/ per curve family). Predictions: 1, 3, 5,
  6 held (5 with the post-hoc reading of "linear"); 2 partly (flat in T held; K slope 0.50 below
  0.6-1.0); 4 not as written (AC and CA_L verify slightly grow in N).
- README.md written (results first). Removed the README draft in report/.
- Root AGENTS.md not edited (left to the planning session).
