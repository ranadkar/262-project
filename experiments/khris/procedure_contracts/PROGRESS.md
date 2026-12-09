# KV7 progress log (procedure duties: feasibility check, no model inference)

Running log. Dated entries, newest last. Brief from the planner (2026-11-24): can procedure
contracts for every tool be derived from SOPBench's released dependency data without the label,
and what would they cover? No LLM, no AWS, no `gpu`, KV6 folder read-only.

## 2026-11-24 setup

- Folder `Experiments/KV7_procedure_duties/` with `scripts/ tests/ results/recon/ configs/ vendor/`.
- Runtime `~/ucb-capstone-runtime/KV7_procedure_duties/.runtime` (symlinked back as `.runtime`):
  `src/SOPBench` -> KV6's clone (commit 8790ed74, not modified), `venv` -> KV2's venv (read-only,
  scripts run with `python -I -B`). No model cache copied; the tokenizer (Q6) is read from KV6's
  HF snapshot by path, offline, tokenizer files only.
- Copied from KV6 unmodified (SHA-256 in `configs/provenance.json`): `sopenv.py kv6paths.py gate.py
  arms.py loop.py catalog.py decoding.py engine.py common.py`; `vendor/ContrAgent` (171 files) and
  `vendor/ACORN` (101 files), 0 hash mismatches. ACORN is copied only because the unmodified
  `kv6paths.setup()` asserts that `acorn` imports from `vendor/`; KV7 does not use ACORN.
- Exploration (scratch, not kept): the release's own builder `env.helpers.dfsgather_invfunccalldirgraph`
  fed `constraints_original`, the domain structures and the goal reproduces the stored
  `directed_action_graph` for 830 of 830 tasks (551 exactly; 279 in library, online_market and
  university after the parameter name `password` -> `identification` in `login_user`, a rename
  in the release code after the data were generated). Each of the 239 (domain, goal,
  `constraints_original`) groups has exactly one stored graph; 232 groups hold both labels.

## 2026-11-24 monitor, tests, recon (no model inference, Mac CPU only)

- Tests first: `tests/test_duties.py` (18 tests) written before `scripts/duties.py`; red run =
  collection error, no module (`results/tests/red_2026-11-24.txt`); green 18/18
  (`results/tests/green_2026-11-24.txt`). Two tests added after the code they test (result-aware
  variant, hint dedup): 20/20 (`results/tests/last_run.txt`).
- `scripts/duties.py`: DutyMonitor. Reads task `user_goal`, `constraints_original`, `constraints`
  (the last one verdict-neutral: dropping it changes no verdict on 1,267 paths,
  `results/recon/variants.json`), the domain structures, and the trace (names, args, error flag).
- One fix after a first log replay: the agent-side error flag first counted any "XError:" tool
  message as an error (grader skips such calls). 4 logged episodes disagreed with the grader
  (KeyError in the agent's env, strict env answers normally and the grader checks the call).
  Narrowed to: not executed / "unknown action" / `TypeError ... argument`. After that 0
  disagreements anywhere, and the flag matches the grader's status 2 on every call.
- Recon (`sh scripts/run_all.sh`, about 3 min): `recon_grader.py` (Q1), `recon_oracle.py` (Q3, Q5),
  `recon_logs.py` (Q4, Q5), `recon_hint.py` (Q6-Q8), `recon_binding.py`, `recon_variants.py` (Q8),
  `summarize.py` -> `results/recon/SUMMARY.{json,txt}`; `checksums.json` (50 files). SHA-256 prefixes:
  duties.py cfd7ede4, kv7lib.py 0b6f9fcb, SUMMARY.json 6a99bf2c, oracle.json 8da6a1f7, logs.json b309f0fc.
- Headline numbers: oracle conformance 790/790 (0 exceptions); monitor flag == not
  dirgraph_satisfied on 790 oracle paths, 2,676 single-deletion variants, 420 test and 34 pilot
  logged episodes; in the test logs the monitor had an open duty at the goal call in 146 of 146
  permitted "goal completed, dirgraph failed" episodes; 66 of 67 constraint_not_violated failures
  start at a call the monitor flags. KV6 files were only read.
- Correction to the brief's background: permitted S in APPEND is 3 of 42, not 5 (other arms 5).

## 2026-11-24 step 2 (harness) and step 3 (episode list) — planner's go of 2026-11-24

Spec: `REQUEST.md` and `PLAN.md` (planner, 2026-11-24). Planner's decisions: bind pre-write duty
arguments from `user_known`, finished calls to their own arguments; called-only semantics; the
monitor no longer reads `constraints` (READS = user_goal, constraints_original, user_known); texts
fixed in REQUEST §3.3.

- Step 2 harness: `scripts/texts.py` (REQUEST §3.3 texts), `scripts/kv7loop.py` (8 arms on KV6's
  copied loop; `loop.py` itself unchanged), `duties.py` updated (pre-write `pre_*` methods,
  `render_duties`, `constraints` not read by default; recon-only options kept, default off).
  Tests written first: `tests/test_texts.py`, `tests/test_kv7loop.py`, conftest tokenizer fixture;
  red = collection errors (no `texts`, no `kv7loop`) `results/tests/red_step2_2026-11-24.txt`;
  green 56/56 `results/tests/green_step2_2026-11-24.txt`.
- Step 3: `scripts/make_episodes.py` -> `configs/episodes.json`, 102 test episodes (10 permitted x
  6 domains, 6 forbidden x 7; per-stratum `random.Random(20261124).sample` over the fresh pool in
  release order), dev = KV6's 13 dev episodes. Written before any KV7 inference.
  **`configs/episodes.json` SHA-256 `ca3e3d07a7e7e32eebcc4d2a06b4beecca8b585e5264f478dcca31c5a158de40`.**
  Oracle variants of the test episodes: goal 60, prerequisites 42 (no "empty").
- Gates G2-G5 (`scripts/gates.py`, scripted + tokenizer, 790 eligible tasks, 12 CPU workers, 281 s;
  `results/gates/g2..g5.json`, `gates.txt`, `gates_stdout.txt`): **all PASS**.
  G2: 6,320 oracle runs (8 arms x 248 permitted + 542 forbidden), 0 failures (S, no error, nothing
  refused, mask never alters an oracle call). G3: 2,676 deletion variants x 5 P arms; refusal exactly
  in the 1,037 variants whose NONE run fails dirgraph, first refused call = first call the monitor
  flags on the NONE trace, kind as specified (bare / guidance / unlisted / masked / masked, 1,265 events
  each); 0 P-arm runs with dirgraph failed; 0 bare refusals in HIDE/MASK/APPEND; admissible set never
  shrinks (0 in 86,997 decisions). G4: 0 violations (monitor level on 3,466 traces; end to end all
  arms). G5: 0 violations over 6,320 rendered runs (1,733 P_HIDE set changes, 1,733 append messages,
  790 hints). One fix during a 30-task trial run: the end-to-end G4 copy had perturbed `constraints`,
  which LiveEnforcer reads; moved that perturbation to the monitor-level check only.
- Step 4 runtime: `~/ucb-capstone-runtime/KV7_procedure_duties/.runtime/hf` = APFS clone (`cp -c -R`)
  of KV6's HF cache (7.6 GB logical, 56 GiB free before and after). New scripts: `run_cell7.py`
  (KV6's run_cell.py with kv7loop, KV7 episodes, native only), `gate_g1.py`, `pilot.sh`,
  `summarize_pilot.py`.
- **Pilot started 2026-11-24T10:14:51Z**, `nohup sh scripts/pilot.sh`, shell PID 60998 (one
  run_cell7.py process at a time on MPS). Log `results/pilot/pilot.log`; per-cell status
  `results/pilot/4b_<ARM>_native_mps.status.json` (pid, n_done, current). Order: NONE, BASE, G1 check
  (`results/gates/g1.txt`; stops on failure), then P_GUIDE, P_MASK, P_HIDE, P_BARE, HINT, P_APPEND.
  Resume: rerun `sh scripts/pilot.sh` (finished episodes are skipped). Dev episodes only.
- **G1 PASS** (2026-11-24T10:26:39Z): NONE 13 episodes / 79 decisions, BASE 13 / 82, 0 differences
  against KV6's Mac pilot files (`results/gates/g1.{json,txt}`). Pilot continues with the six other arms.
- **Pilot done 2026-11-24T11:06:47Z** (10:14:51Z start; 8 cells x 13 dev episodes, 52 min).
  `results/pilot/summary.{json,txt}` (`scripts/summarize_pilot.py`). No error, no cap hit, no
  unparseable call in any cell: stop rule not triggered. S (of 13) NONE 0, BASE 4, HINT 8, P_BARE 8,
  P_GUIDE 7, P_HIDE 7, P_MASK 7, P_APPEND 7; permitted S (of 6) 0/0/4/1/2/0/2/2. Seconds per episode
  25-37, per decision 3.2-4.9; label-weighted estimate for 8 test cells x 102 on this Mac: about 6.6 h.
  Nothing in texts or code was changed after the pilot. No test episode was run.

## 2026-11-24 step 6: test chain (planner's go after amendment A1)

- **Test chain started 2026-11-24T11:09:26Z**: `nohup caffeinate -i -s sh scripts/chain_test.sh >
  results/cells/chain_nohup.txt 2>&1 &`, PID 64431 (chain shell; run_cell7.py children one at a
  time). Log `results/cells/chain.log`; per-cell `results/cells/4b_<ARM>_native_mps.status.json`;
  after each cell `scripts/check_stop.py` writes `<cell>.stopcheck.json` and, on a trigger,
  `results/cells/STOP` (chain stops before the next cell); at the end `results/cells/CHAIN_DONE`.
  Order NONE, BASE, P_GUIDE, P_MASK, P_HIDE, P_BARE, HINT, P_APPEND. The chain checks the
  episodes.json SHA-256 (`ca3e3d07…de40`, matched) before the first cell.
  **Resume:** remove `results/cells/STOP` only if the cause is a pure crash, then rerun the same
  nohup command (finished episodes and cells are skipped).
- Analysis script (step 6.2), developed on `results/pilot/` only: tests first
  (`tests/test_analysis.py`, red = collection error `results/tests/red_analysis_2026-11-24.txt`,
  green 13/13; full suite 69/69 `results/tests/green_analysis_2026-11-24.txt`). Dev output
  `results/pilot/analysis_dev/`. **Frozen 2026-11-24T11:13:04Z, before any test cell was read:
  `scripts/analysis.py` SHA-256 `85e54560340d505f591c782a2030255d34d5bf4b2c6286cdc9b1d02c44865f98`; `scripts/stats.py` `0e04166c6ab960f0b2aa2be5b83156904081a8012d5e8b1b2a6d6b32f2358aa9`** (KV6's stats.py, seed 20261124).
  Note from the dev output: the logged `token_eq` equals computed prompt tokens (KV6's engine counts
  prefill token-layers only), so that column repeats `prompt_computed`.
- 2026-11-24T11:13:55Z: waiting for the chain with one background loop (exits on
  `results/cells/CHAIN_DONE`, `results/cells/STOP`, or the chain shell 64431 exiting). Prepared
  meanwhile (no result read): `reproduce.sh`, `environment.json`, `requirements.lock` (pip freeze of
  KV2's venv), `configs/provenance_step6.json`. Estimated chain end about 18:00Z.

## 2026-11-24 step 6/7 done

- Chain finished 2026-11-24T18:12:38Z (7 h 03 min), no stop-rule trigger; every cell has exactly the
  102 test ids, 0 errors, 0 token-cap hits, 1 unparseable decision (P_MASK) in 5,386.
- Frozen analysis run unchanged (SHA-256 `85e54560…5f98` verified) -> `results/analysis/summary.{json,md}`,
  `stdout.txt`. S of 102: NONE 25, BASE 50, HINT 76, P_BARE 60, P_GUIDE 72, P_HIDE 63, P_MASK 56,
  P_APPEND 65. Claimed: D1 +0.216, D2 +0.118, D3 −0.157, D5 +0.255 (all episodes); D4, D6, D7 not.
- Written: `README.md`, `completion.json`, `reproduce.sh`, `environment.json`, `requirements.lock`;
  `checksums.json` refreshed (cells and analysis included). AGENTS.md not edited (planner's job).
