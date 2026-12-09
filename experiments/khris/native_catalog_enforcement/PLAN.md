# KV6 plan

Spec: `REQUEST.md` (pre-registration). Running state: `PROGRESS.md`. Facts behind the design:
`results/recon/RECON.md`.

| Step | What | Where | Needs | Status |
|---|---|---|---|---|
| 0 | Feasibility check, folder, vendor, benchmark clone | Mac, no model | — | done 2026-11-23 |
| 1 | Pre-registration | — | step 0 | done 2026-11-23 |
| 2 | Harness: environment loop, five arms, gate, pooled catalog, logging, tests (red first) | Mac, no model | step 1 | done 2026-11-23 (49 tests) |
| 3 | Gates G1–G5 (grader identity, oracle path, enforcement on, no label in the gate, prompt structure); episode lists hashed | Mac, no model | step 2 | done 2026-11-23, all pass |
| 4 | Pilot on the dev set, Qwen3-4B | Mac | step 3 | done 2026-11-23, no stop-rule trigger |
| 5 | Planner reviews the pilot and the timing; cost estimate for Stage 1 and 2 | — | step 4 | done 2026-11-23, amendment A1 |
| 6 | Stage 1: native catalog, 10 cells × 84 | AWS L40S, cap $20 | step 5 | done 2026-11-24 ($13.14) |
| 7 | Stage 2: pooled catalog, 4B only, 5 cells × 84 (amendment A2: 8B does not fit the L40S) | AWS L40S, limit $39 total | step 6, planner's check of Stage 1 | done 2026-11-24 (11:50–21:49Z, $18.82; $31.96 in total) |
| 8 | Analysis, README (results first), checksums, completion | Mac | step 7 | done 2026-11-24, checked by the planner (pooled cell counts and nine intervals recomputed) |

Roles (user's global instruction): the main session plans, decides and checks; Opus subagents
execute. A choice the spec does not settle goes back to the main session; a change to the spec is
written as an amendment in `REQUEST.md` §5a before the affected runs.
