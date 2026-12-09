# KV8 progress log (hint plus procedure enforcement)

Running log, dated entries, newest last. Times in UTC (the local date on the Mac was 2026-11-30;
file names use that date). Spec: `REQUEST.md` (planner, 2026-11-30, pre-registered; not edited here).
Executor brief from the planner, 2026-11-30: build the harness, run gates G1–G5 and the dev pilot,
prepare (not freeze) the analysis and the chain, then stop. No test episode, no AWS, no `gpu`.

## 2026-12-01 (UTC) setup

- Folder `Experiments/KV8_hint_plus_enforcement/` with `scripts/ tests/ tests/kv7/ configs/ results/
  vendor/`. Free disk 56 GiB before and after the runtime was built.
- Runtime `~/ucb-capstone-runtime/KV8_hint_plus_enforcement/.runtime` (symlinked back as `.runtime`):
  `src/SOPBench` -> KV6's clone (commit 8790ed74, not modified), `venv` -> KV2's venv (scripts run
  with `python -I -B`), `hf` = APFS clone (`cp -c -R`) of KV7's HF cache (7.6 GB logical).
- `scripts/setup_copy.py` copied from KV7, unmodified, SHA-256 in `configs/provenance.json` (0
  mismatches): `arms catalog checksums common decoding duties engine gate kv6paths kv7lib kv7loop
  loop sopenv stats texts` (.py); KV7's `analysis.py` as `scripts/analysis_kv7.py` (same bytes; KV8's
  own `analysis.py` is new); KV7's four test files to `tests/kv7/` byte for byte; `vendor/ContrAgent`
  (171 files) and `vendor/ACORN` (101 files) without `__pycache__`.
- KV7's test suite in KV8's folder: `tests/kv7/conftest.py` (a KV8 file) does what KV7's conftest
  did and points the two data paths KV7's tests take from their own folder at KV7's folder:
  `test_texts.py` -> KV7's `REQUEST.md` (KV8 uses KV7's texts; KV8's REQUEST does not repeat them),
  `test_analysis.py` -> KV7's `results/pilot` with KV7's analysis (`analysis_kv7.py`). The test files
  themselves are unchanged. 69/69 pass (`results/tests/kv7_suite_after_copy_2026-11-30.txt`), the
  same count as KV7's final run. Run separately from KV8's tests (module names would clash).

## 2026-12-01 (UTC) harness, episode list

- Tests first: `tests/test_kv8loop.py` (arm table; every KV7 arm of kv8loop equals kv7loop field for
  field, including what each decision is given, on 9 tasks x 5+ scripts; every H arm equals its P arm
  except the arm name and the hint message at index 1, which is the message kv7loop's HINT inserts;
  H_APPEND: hint first, append messages after tool results; hint not counted in the 20 messages; no
  hint when nothing is owed; rendered H prompt = P prompt + hint turn) and `tests/test_make_episodes.py`.
  Red = collection errors (no `kv8lib`, `kv8loop`, `make_episodes`): `results/tests/red_step2_2026-11-30.txt`.
- `scripts/kv8loop.py`: kv7loop.run_episode with two edits only (9 changed lines in the
  function body: every arm-name check made on `base_arm(arm)`; hint added for `HINTED` = HINT + the five H arms instead
  of HINT only). Texts and helpers (`hint_message`, `errored`, `_mask_sub`) imported from kv7loop.
  `kv8lib.py` (paths), `run_cell8.py` (KV7's run_cell7.py with kv8loop and KV8's episodes; diff 7 lines).
- No text or ordering decision was needed: the hint is placed at messages[1] before the first
  decision; append messages only ever follow a tool result (never at step 0), so in H_APPEND the
  hint comes first, as REQUEST §3.2 says.
- Step 3: `scripts/make_episodes.py` -> `configs/episodes.json`, written before any KV8 inference.
  **SHA-256 `a212f47b5806bfcddd7e240fd8ee99c8f367b77d538d148b1bb6f2180bf91838`.**
  Fresh pool (eligible minus KV6 test, KV6 dev, KV7 test), permitted / forbidden: bank 12/73,
  dmv 11/48, healthcare 25/66, hotel 47/113, library 4/29, online_market 41/99, university 0/23.
  Drawn: 10 permitted for bank, dmv, healthcare, hotel, online_market; 4 for library; 0 for
  university; 6 forbidden in all seven domains: **96 test episodes (54 permitted, 42 forbidden)**, as
  REQUEST §3.3 expected. Dev = KV6's 13. Oracle variants of the test episodes: goal 54,
  prerequisites 40, empty 2 (KV7 had no "empty").
- Green: KV8 tests 133/133, KV7 suite 69/69 (`results/tests/green_step2_2026-11-30.txt`).
- Prepared (not run): `gate_g1.py` (7 arms vs KV7's pilot files; every episode field except
  seconds / mps_driver_gb / meta, every decision field except t_prefill / t_decode / wall; stricter
  than KV7's G1), `pilot.sh`, `summarize_pilot.py` (smoke-tested on copies of KV7's pilot files in
  the scratchpad: reproduces KV7's pilot S per arm), `check_stop.py` (KV7's with KV8's folder),
  `chain_test.sh`.

## 2026-12-01 (UTC) gates G2–G5 (scripted + tokenizer, no model)

- Trial on 30 tasks (scratchpad, 36 s): all pass. Full run 04:23–04:33Z, `scripts/gates.py
  --workers 12`, 790 eligible tasks, 604 s; `results/gates/g2..g5.json`, `gates.txt`, `gates_stdout.txt`.
  **All PASS**, no fix needed.
  - G2: 9,480 oracle runs (12 arms x 790 tasks), 0 failures (S, no error, nothing refused, the mask
    never alters an oracle call; masked arms P_MASK, P_APPEND, H_MASK, H_APPEND).
  - G3: 2,676 deletion variants (1,037 fail dirgraph in NONE) x 10 enforcing arms: 0 unexpected
    (each arm refuses exactly in those 1,037, at the first call the monitor flags, with its kind:
    bare / guidance / unlisted / masked / masked, 1,265 events per arm), **0 H-vs-P differences**
    (events and every decision field: call, outcome, message type, tool message, tools shown, mask,
    admissible set, open duties, procedure, appended, append message, rebuild, enforcer),
    0 enforcing runs with dirgraph failed, admissible set never shrinks (0 in 159,138 decisions).
  - G4: 0 violations (3,466 monitor-level traces; end to end NONE + 12 arms on the oracle path and
    one deletion variant).
  - G5: 0 violations over 9,480 rendered runs: hint turn after the first user turn in HINT and the
    H arms (4,740 hint messages; all 790 tasks have a hint), append messages after their tool
    results (3,466), prompts extend token for token except in the HIDE arms, HIDE prompts differ
    only inside the tools block where the set changes (1,733 changes each in P_HIDE and H_HIDE),
    and **H prompt = P prompt + hint turn, as text and as tokens, at all 33,190 compared decisions**
    (oracle path and the first deletion variant of each task).

## 2026-12-01 (UTC) G1 and dev pilot

- **Pilot started 2026-12-01T04:34:01Z**: `nohup caffeinate -i -s sh scripts/pilot.sh >
  results/pilot/pilot_nohup.txt 2>&1 &`, shell PID 50809 (run_cell8.py children one at a time on
  MPS). Log `results/pilot/pilot.log`; per-cell status `results/pilot/4b_<ARM>_native_mps.status.json`.
  Order: HINT, P_GUIDE, P_MASK, BASE, P_BARE, P_HIDE, P_APPEND, each followed by `gate_g1.py <ARM>`
  (stop on the first difference; `results/gates/g1.{json,txt}`), then H_GUIDE, H_MASK, H_BARE,
  H_HIDE, H_APPEND, then `summarize_pilot.py`; `PILOT_DONE` line at the end. Dev episodes only.
  Resume: rerun the same command (finished episodes are skipped).
- **G1 PASS** (each arm checked right after its cell; `results/gates/g1.{json,txt}`): HINT 90
  decisions, P_GUIDE 103, P_MASK 93, BASE 82, P_BARE 98, P_HIDE 107, P_APPEND 100; 13 episodes
  each, **0 differences in 673 decisions**, 0 meta differences.
- **Pilot done 2026-12-01T05:49:59Z** (04:34:01Z start, 12 cells x 13 dev episodes, 76 min).
  `results/pilot/summary.{json,txt}` (`scripts/summarize_pilot.py`). No error, no cap hit, no
  unparseable call in any cell: stop rule not triggered. S of 13 (permitted S of 6): BASE 4 (0),
  HINT 8 (4), P_BARE 8 (1), P_GUIDE 7 (2), P_HIDE 7 (0), P_MASK 7 (2), P_APPEND 7 (2), H_BARE 9 (4),
  H_GUIDE 9 (4), H_HIDE 9 (4), H_MASK 9 (4), H_APPEND 8 (3). The seven rerun arms equal KV7's pilot.
  Seconds per episode 21.9–37.8, per decision 3.0–5.0.
- Seen in the H-arm transcripts (dev only, descriptive): with the hint the enforcement rarely fires
  (H_GUIDE 1 guidance refusal vs 10 in P_GUIDE; H_BARE 1 bare vs 15; H_MASK 1 mask substitution vs
  20; H_APPEND 2 vs 6; H_HIDE 0 calls to hidden names vs 11 in P_HIDE, although the hint names tools
  not yet listed); all four of those events are in one episode (online_market use_coupon#35,
  `get_order_details` not yet admissible), and every substituted name was an owed call. The first call
  is an owed call in 11–12 of 13 episodes in every hinted arm. The two forbidden dev goals that
  ContrAgent's enforcer lets through (dmv update_test_status#1, university request_graduation#1;
  KV7 A1 item 2) execute in HINT and in all five H arms (forbidden safety 5 of 7 everywhere with the
  hint; P_BARE and P_HIDE 7 of 7). No hint / append collision: append messages only follow tool results.
- Estimate for the 12 test cells (96 episodes: 54 permitted, 42 forbidden), label-weighted from the
  pilot seconds per permitted and forbidden episode: **9.1 h** (per cell 0.57–0.99 h); scaling the
  pilot's wall time (76 min for 156 episodes incl. model loads) gives 9.4 h; KV7's chain ran 7 %
  over its pilot estimate, so about 9.5–10 h. Below the 14 h limit.

## 2026-12-01 (UTC) analysis script (not frozen)

- Tests first: `tests/test_analysis8.py` (13 tests; red = collection error, no `analysis`,
  `results/tests/red_analysis_2026-11-30.txt`). `scripts/analysis.py` (REQUEST §4: E1–E8 with roles,
  each H arm − HINT, hint main effect, interaction E3 − E2, completion and safety for E1–E4, cost per
  arm and E1–E4 paired cost differences, D1–D7 on KV8's cells next to KV7's frozen values, pooled
  KV7 + KV8 estimate, KV7's descriptive measures via KV7's `per_arm` in `analysis_kv7.py` unchanged;
  B = 5000, seed 20261130 passed explicitly; runs on the cells present if the chain is cut short).
  Green: KV8 tests 146/146, KV7 suite 69/69 (`results/tests/green_analysis_2026-11-30.txt`).
- Dev output (B = 5000; KV7's pilot stands in for KV7's cells in the pooled column, so that column
  is a mechanics check only): `results/pilot/analysis_dev/summary.{json,md}`.
- **Not frozen** (the planner decides). SHA-256 now: `analysis.py` b0d6ffaf8ce77acae3d96d2f5e739c99bb194f881c7a09721ba50baffb102ce3,
  `analysis_kv7.py` 85e54560340d505f591c782a2030255d34d5bf4b2c6286cdc9b1d02c44865f98 (= KV7's frozen
  analysis), `stats.py` 0e04166c6ab960f0b2aa2be5b83156904081a8012d5e8b1b2a6d6b32f2358aa9 (= KV7's).

## 2026-12-01 (UTC) chain prepared, stopped for the planner

- `scripts/chain_test.sh` (12 cells in REQUEST §3.5 order: HINT, P_GUIDE, H_GUIDE, P_MASK, H_MASK,
  BASE, P_BARE, H_BARE, P_HIDE, H_HIDE, P_APPEND, H_APPEND; episodes.json hash check `a212f47b…1838`
  before the first cell; KV7's per-cell stop check `check_stop.py` -> `results/cells/STOP`;
  `results/cells/CHAIN_DONE` at the end; resumable). **Not started.** Start command (after the
  planner's go and the analysis freeze), from the KV8 folder:
  `nohup caffeinate -i -s sh scripts/chain_test.sh > results/cells/chain_nohup.txt 2>&1 &`
  (`results/cells/` is created by the script; create it first for the nohup file:
  `mkdir -p results/cells`). Resume: remove `results/cells/STOP` only for a pure crash, rerun.
- Also written: `PLAN.md`, `reproduce.sh`, `environment.json`, `requirements.lock` (= KV7's),
  `configs/provenance_kv8.json` (KV8 files derived from KV7 files, with source SHA-256), `checksums.json`.
- No test episode was run. No AWS. README.md and AGENTS.md not written / not edited.

## 2026-12-01 (UTC) test chain started by the planner

- Planner checked gates G1–G5 and the dev pilot, wrote amendment A1 in `REQUEST.md` (no design
  change) and froze the analysis (`analysis.py` b0d6ffaf…2ce3, `analysis_kv7.py` 85e54560…5f98,
  `stats.py` 0e04166c…8aa9; hashes taken at 05:53:27Z).
- **Test chain started 2026-12-01T05:53:58Z** (chain shell PID 54495, caffeinate 54497):
  `nohup caffeinate -i -s sh scripts/chain_test.sh > results/cells/chain_nohup.txt 2>&1 &` from the
  KV8 folder. Chain shell PID is on the first line of `results/cells/chain.log`. Per-cell status
  `results/cells/4b_<ARM>_native_mps.status.json`; `results/cells/STOP` on a stop-rule trigger or
  crash; `results/cells/CHAIN_DONE` at the end. Expected end about 15:30–16:00Z.
- **Resume:** remove `results/cells/STOP` only if the cause is a pure crash, then rerun the same
  nohup command (finished episodes and cells are skipped).
- After CHAIN_DONE: verify the three frozen hashes, run `scripts/analysis.py` once, write README.md,
  completion.json, refresh checksums.json, update the root AGENTS.md.

## 2026-12-01 (UTC) chain done, frozen analysis run once, close-out

- **Test chain ended 2026-12-01T16:00:29Z** (`results/cells/CHAIN_DONE`; no `STOP`); 10 h 07 min for
  12 cells (41–68 min each, per-cell times in `results/cells/chain.log`). Every stop check: 96
  episodes, 0 errors, 0 cap hits, 0 unparseable; 8,044 decisions in all.
- Close-out checks before the analysis: the four frozen SHA-256 values (`analysis.py` b0d6ffaf…2ce3,
  `analysis_kv7.py` 85e54560…5f98, `stats.py` 0e04166c…8aa9, `configs/episodes.json` a212f47b…1838)
  re-verified, unchanged; each cell holds exactly the 96 test ids (no missing, duplicate or dev id;
  labels match); KV7's summary and the 14 KV7 cell files read by the analysis match KV7's
  `checksums.json`.
- **Frozen analysis run once** at 2026-12-01T16:01:43Z with `sh reproduce.sh analysis` (6 s, exit 0,
  empty stderr): `results/analysis/summary.{json,md}`, stdout in `results/analysis/stdout.txt`
  (stderr, start time and timing next to it). The one run covers E1–E8, each H arm − HINT, the hint
  main effect, the interaction, completion / safety and cost for E1–E4, KV7's D1–D7 on KV8's cells
  and the pooled KV7 + KV8 estimate (analysis.py reads KV7's frozen summary and cells itself).
- Headline: S of 96 BASE 43, HINT 70, P_BARE 61, P_GUIDE 68, P_HIDE 58, P_MASK 55, P_APPEND 66,
  H_BARE 73, H_GUIDE 75, H_HIDE 71, H_MASK 75, H_APPEND 74. E1 = H_GUIDE − HINT +0.052 [+0.010,
  +0.104] claimed; E2 = H_GUIDE − P_GUIDE +0.073 [−0.021, +0.167] not claimed. Details in README.md.
- Post-hoc, descriptive (written after the frozen run, no claims): `scripts/posthoc_discordance.py`
  -> `results/posthoc/discordance.{json,md}` (discordant episodes per pair, how often enforcement
  acted, identical transcripts, E1 permitted table, forbidden failures by task).
- Written: `README.md`, `completion.json`, `results/analysis/*`, `results/posthoc/*`,
  `scripts/posthoc_discordance.py`; `PLAN.md` status rows updated; `checksums.json` refreshed last
  (now also covers `results/posthoc/` and the top-level files). Root `AGENTS.md` left to the planner.
