# KV8 plan

Spec: `REQUEST.md` (pre-registration, planner, 2026-11-30). Running state: `PROGRESS.md`. KV8 is
KV7's harness (copied with provenance, `configs/provenance.json`) plus five H arms, each = KV7's P
arm of the same delivery plus KV7's HINT message at step 0; no text new or changed.

| Step | What | Where | Needs | Status |
|---|---|---|---|---|
| 1 | Pre-registration | — | — | done 2026-11-30 (planner) |
| 2 | Setup: folders, runtime (APFS clone of the HF cache), copy KV7's harness, tests and vendor with provenance; KV7's suite green in KV8's folder | Mac, no model | 1 | done |
| 3 | Harness: `kv8loop.py` (12 arms on kv7loop's code), `run_cell8.py`; tests first (red, green) | Mac, no model | 2 | done |
| 4 | Episode list (`make_episodes.py`, seed 20261130, hashed before any inference) | Mac, no model | 3 | done |
| 5 | Gates G2–G5 (`gates.py`, scripted + tokenizer, 790 tasks, 12 arms) | Mac CPU | 4 | done, all pass |
| 6 | G1 (7 rerun arms vs KV7's pilot, decision for decision) and the dev pilot of the 5 H arms (`pilot.sh`, `summarize_pilot.py`); run-time estimate | Mac MPS | 5 | done: G1 0 differences in 673 decisions; pilot no stop-rule trigger; estimate 9.1 h |
| 7 | Analysis script with tests on dev files (`analysis.py`, `tests/test_analysis8.py`); not frozen | Mac | 6 | done (146 + 69 tests green), not frozen |
| 8 | Chain script for the 12 test cells (`chain_test.sh`, `check_stop.py`); prepared, not started | — | 7 | prepared |
| 9 | Planner reviews gates and pilot; amendment if needed; freezes the analysis (SHA-256 in PROGRESS) | — | 8 | done: amendment A1, analysis frozen 05:53Z |
| 10 | Test chain (12 cells x 96 episodes, REQUEST §3.5 order), then the frozen analysis once | Mac MPS | 9 | done: chain 05:53:58–16:00:29Z, analysis 16:01:43Z |
| 11 | README (results first), checksums, completion; AGENTS.md by the planner | — | 10 | done (AGENTS.md: planner) |

Roles (user's global instruction): the main session plans, decides and checks; Opus subagents
execute. A choice the spec does not settle goes back to the main session; a change to the spec is
written as an amendment in `REQUEST.md` §5a by the planner before the affected runs. No AWS in KV8.
