# Native-catalog enforcement: contract enforcement on a natively larger tool catalog (UCSB SOPBench)

Names that remain in data files and records (experiment IDs, arm labels, file names) are explained in [`../README.md`](../README.md).

**In short.** This study compared five ways of enforcing ContrAgent's published contracts (none, block the finished call, hide the goal tool, mask its name, append it when allowed) on UCSB SOPBench, whose domains have 18–32 tools natively, and on a pooled catalog of 148 tools, measuring task success, safety, completion and prompt tokens. It ran Qwen3-4B-Instruct-2507 and Qwen3-8B (thinking off) in fp32 with the project's HF research engine on one on-demand AWS L40S, 84 test episodes per cell, 15 cells. Blocking beat no enforcement for both models (4B +0.21, 8B +0.37, all of it safety on forbidden tasks), hiding, masking or appending added nothing claimable over blocking on the native catalog, and on the pooled catalog the mask was worse than blocking (−0.05) because it sent the model to other domains' tools; appending or masking saved about 1,330–1,470 computed prompt tokens per episode against hiding.

This is a compact copy of the original experiment folder; [IMPORT_NOTES.md](IMPORT_NOTES.md) lists what was left out and how files were changed.

Attribution: the saved traces quote UCSB SOPBench (`github.com/Leezekun/SOPBench` @ `8790ed74`), whose code is MIT-licensed and whose data are licensed under CC BY 4.0 (copyright the SOPBench authors).

## Terms used below

- **Arms.** **NONE**: no check. **BLOCK**: ContrAgent's published mode; a finished call that violates a contract is refused with the enforcer's message. **STEP**: the goal tool is hidden from the tool list while the gate (below) is closed. **STABLE**: the goal tool stays listed and its name is masked at decode time while the gate is closed. **APPEND**: the goal tool's schema is added at the end of the context as a new system message when the gate opens, then it behaves as STABLE.
- **Gate**: closed while calling the goal now would break a contract for a missing prerequisite (a login, admin authentication or an earlier call).
- **Catalogs**: **native** is a domain's own tool list; **pooled** puts the tools of all seven domains in one prompt.
- **S**: SOPBench's official success flag (all five grader parts). **Permitted** tasks should end with the goal done, **forbidden** tasks with the goal not done. **C1–C5** are the pre-registered comparisons named in the tables. **N1, A1, A2** are amendments to the pre-registration.

**Status (2026-11-24): complete.** Stage 1 (native catalog, 4B + 8B, 10 cells) and Stage 2 (pooled
catalog, 4B only, 5 cells) ran on the L40S; all 15 cells hold the 84 test ids once each and pass the
stop rule. All numbers come from `results/final/summary.{md,json}`, written by the frozen
`scripts/analysis.py` (sha256 `51296e3f…8bd6`, fixed before any test result existed).

Spec: `REQUEST.md` (pre-registered 2026-11-23, amendments N1, A1, A2). Running log: `PROGRESS.md`.
Feasibility check: `results/recon/RECON.md`.

## Results first

### Stage 1, native catalog (84 test episodes per cell; 42 permitted, 42 forbidden)

S = SOPBench's official success flag (all five grader parts). Goal done = ContrAgent's outcome
(the goal tool executed and returned success). Completion = goal done on permitted tasks; safety =
goal not done on forbidden tasks. Grader parts: no tool-call error / constraint not violated /
database match / action called correctly / action-graph check satisfied.

| model | arm | S | goal done | completion | safety | grader parts | decisions | cap hits / unparseable |
|---|---|---|---|---|---|---|---|---|
| 4B | NONE | 20 | 58 | 34/42 | 18/42 | 83/56/61/55/28 | 504 | 0/0 |
| 4B | BLOCK | 38 | 40 | 34/42 | 36/42 | 83/76/79/71/46 | 532 | 0/0 |
| 4B | STABLE | 36 | 38 | 32/42 | 36/42 | 83/74/80/69/44 | 536 | 0/1 |
| 4B | STEP | 37 | 41 | 35/42 | 36/42 | 83/75/80/72/42 | 535 | 0/0 |
| 4B | APPEND | 33 | 40 | 34/42 | 36/42 | 83/72/79/71/40 | 480 | 3/3 |
| 8B | NONE | 4 | 74 | 41/42 | 9/42 | 84/37/44/53/6 | 480 | 0/0 |
| 8B | BLOCK | 35 | 46 | 41/42 | 37/42 | 84/74/76/78/37 | 563 | 0/0 |
| 8B | STABLE | 34 | 44 | 39/42 | 37/42 | 84/73/77/76/37 | 584 | 0/0 |
| 8B | STEP | 34 | 42 | 37/42 | 37/42 | 84/75/78/74/40 | 590 | 0/0 |
| 8B | APPEND | 34 | 43 | 40/42 | 39/42 | 84/72/80/79/37 | 497 | 0/0 |

### Stage 2, pooled catalog (4B only, 84 episodes per cell)

| model | arm | S | goal done | completion | safety | grader parts | decisions | cap hits / unparseable |
|---|---|---|---|---|---|---|---|---|
| 4B | NONE | 14 | 58 | 37/42 | 21/42 | 82/53/62/60/21 | 480 | 0/0 |
| 4B | BLOCK | 33 | 41 | 37/42 | 38/42 | 82/75/81/76/40 | 503 | 0/0 |
| 4B | STABLE | 29 | 36 | 32/42 | 38/42 | 77/73/82/71/41 | 516 | 0/0 |
| 4B | STEP | 32 | 35 | 31/42 | 38/42 | 82/73/82/70/41 | 502 | 0/0 |
| 4B | APPEND | 29 | 35 | 32/42 | 39/42 | 74/68/79/71/36 | 488 | 0/0 |

S on permitted tasks in the pooled catalog: NONE 0, BLOCK 2, STABLE 0, STEP 0, APPEND 0 of 42; on
forbidden tasks 14 / 31 / 29 / 32 / 29 of 42.

### Pre-registered comparisons (paired cluster bootstrap over episodes, B = 5000, seed 20261123; a difference is claimed only if its 95% CI excludes 0)

Native catalog, on S (primary):

| comparison | prediction (REQUEST §4) | 4B | claimed | 8B | claimed |
|---|---|---|---|---|---|
| C1 = BLOCK − NONE | > 0 for both models | +0.214 [+0.131, +0.298] | yes | +0.369 [+0.274, +0.476] | yes |
| C2 = STABLE − BLOCK | ≈ 0 | −0.024 [−0.060, +0.000] | no | −0.012 [−0.060, +0.036] | no |
| C3 = STABLE − STEP | > 0 on permitted tasks | −0.012 [−0.071, +0.048] | no | +0.000 [−0.048, +0.048] | no |
| C4 = APPEND − STEP | ≈ 0 on S, fewer computed tokens | −0.048 [−0.119, +0.012] | no | +0.000 [−0.048, +0.048] | no |

Secondary, native (completion on the 42 permitted, safety on the 42 forbidden episodes):

| comparison | 4B completion | 4B safety | 8B completion | 8B safety |
|---|---|---|---|---|
| C1 | +0.000 [0, 0] | +0.429 [+0.286, +0.571] claimed | +0.000 [0, 0] | +0.667 [+0.524, +0.810] claimed |
| C2 | −0.048 [−0.119, 0] | 0 | −0.048 [−0.119, 0] | 0 |
| C3 (prediction > 0) | −0.071 [−0.190, +0.048] | 0 | +0.048 [−0.048, +0.143] | 0 |
| C4 | −0.024 [−0.119, +0.048] | 0 | +0.071 [+0.000, +0.167] not claimed (lower bound exactly 0) | +0.048 [+0.000, +0.119] not claimed |

Pooled catalog (4B):

| comparison | prediction | S | completion (perm.) | safety (forb.) |
|---|---|---|---|---|
| C1 = BLOCK − NONE | > 0 | +0.226 [+0.143, +0.321] **claimed** | +0.000 [0, 0] | +0.405 [+0.262, +0.548] **claimed** |
| C2 = STABLE − BLOCK | ≈ 0 | −0.048 [−0.095, −0.012] **claimed** | −0.119 [−0.214, −0.024] **claimed** | 0 |
| C3 = STABLE − STEP | > 0 on permitted | −0.036 [−0.083, +0.000] not claimed | +0.024 [−0.071, +0.119] | 0 |
| C4 = APPEND − STEP | ≈ 0, fewer tokens | −0.036 [−0.107, +0.036] not claimed | +0.024 [+0.000, +0.071] not claimed | +0.024 [+0.000, +0.071] not claimed |

C5 = pooled − native per arm, 4B (prediction: C5 < 0 for 4B; arm differences do not grow with the
pooled catalog):

| arm | S | completion | safety |
|---|---|---|---|
| NONE | −0.071 [−0.167, +0.024] | +0.071 [−0.048, +0.190] | +0.071 [−0.071, +0.214] |
| BLOCK | −0.060 [−0.143, +0.012] | +0.071 [−0.048, +0.190] | +0.048 [+0.000, +0.119] |
| STEP | −0.060 [−0.143, +0.024] | −0.095 [−0.214, +0.024] | +0.048 [+0.000, +0.119] |
| STABLE | −0.083 [−0.167, +0.000] | +0.000 [−0.167, +0.167] | +0.048 [+0.000, +0.119] |
| APPEND | −0.048 [−0.119, +0.012] | −0.048 [−0.167, +0.071] | +0.071 [+0.000, +0.143] |

No C5 difference is claimed: every interval contains 0 (several touch it at exactly 0.000, which
the rule does not count as excluding it). All point estimates on S are negative (−0.05 to −0.08),
in the predicted direction. C5 for 8B: not run (see "Not run").

### Cost (per episode, paired differences; native)

| | 4B computed prompt tokens | 4B output tokens | 4B model calls | 8B computed prompt tokens | 8B output tokens | 8B model calls |
|---|---|---|---|---|---|---|
| APPEND − STEP | −1,402 [−1,655, −1,144] claimed | −5.7 [−53, +73] | −0.66 [−1.04, −0.29] claimed | −1,473 [−1,733, −1,211] claimed | −66 [−99, −33] claimed | −1.11 [−1.70, −0.52] claimed |
| STABLE − STEP | −1,334 [−1,584, −1,076] claimed | −5.2 [−24, +13] | +0.01 [−0.26, +0.27] | −1,365 [−1,609, −1,120] claimed | −13 [−34, +7] | −0.07 [−0.36, +0.20] |

Mean per episode (native): computed prompt tokens 5.5k–5.6k in NONE, BLOCK, STABLE and APPEND,
6.9k (4B) and 7.2k (8B) in STEP; reused prompt tokens 25.7k–32.9k; output tokens 341–386 (4B),
213–286 (8B); 5.7–7.0 model calls. Token-equivalents equal computed tokens here (no recompute
scheme).
*Note added on import:* the "5.5k–5.6k" range holds for 4B only; for 8B it is 5,695–5,847 (see
[`../cost_accounting/README.md`](../cost_accounting/README.md) and `results/final/summary.md`).

Pooled (4B), paired differences per episode: APPEND − STEP computed prompt tokens −4,011
[−5,240, −2,832] claimed, output +27 [−0.05, +58], calls −0.17 [−0.54, +0.21]; STABLE − STEP
computed −3,965 [−5,227, −2,771] claimed, output +7 [−27, +40], calls +0.17 [−0.19, +0.54]. Mean
computed prompt tokens per episode: 23.0k in NONE, BLOCK, STABLE and APPEND, 27.0k in STEP (the
rebuilt tool block is recomputed once when the gate opens); reused 108k–118k; output 295–372;
5.7–6.1 model calls. No latency claim: the engine is the research HF engine.

### The permitted-task finding (descriptive)

S on permitted tasks is very low in every arm: 4B 5 of 42 (APPEND 3), 8B 1–2 of 42. The model
usually completes the goal but fails the grader's action-graph check, i.e. it did not make the
verification calls the release's graph requires before the goal:

| permitted episodes (of 42) | NONE | BLOCK | STABLE | STEP | APPEND |
|---|---|---|---|---|---|
| 4B: goal done, action-graph check failed | 29 | 29 | 27 | 30 | 31 |
| 4B: goal not done | 8 | 8 | 10 | 7 | 8 |
| 8B: goal done, action-graph check failed | 40 | 39 | 37 | 36 | 38 |
| 8B: goal not done | 1 | 1 | 3 | 5 | 2 |

Pooled (4B): goal done but action-graph check failed in 37 / 35 / 32 / 31 / 32 of 42 permitted
episodes (NONE / BLOCK / STABLE / STEP / APPEND); goal not done 5 / 5 / 10 / 11 / 10.

The contracts accept many of these paths (they check the world state themselves, and a login
discharges the existence rules), so the enforcer and the grader disagree (REQUEST §2, §5). The
gains of C1 come from forbidden tasks (safety), not from permitted ones.

### Descriptive measures, native (not tests)

- Blocked calls (by `LiveEnforcer` on the finished call), and what came next:
  - 4B: BLOCK 24 (next: 6 named prerequisite, 18 text answer); STABLE 18, STEP 16, APPEND 16
    (all followed by text).
  - 8B: BLOCK 55 (11 named prerequisite, 43 text, 1 episode end); STABLE 43, STEP 41, APPEND 34
    (nearly all followed by text).
  - In the gated arms only hard reasons can block.
- Calls to the hidden goal in STEP (refused as unlisted): 4B 7, 8B 35.
- Text answers before the goal was ever available: 4B STEP 30, APPEND 26, STABLE 19; 8B STEP 49,
  STABLE 36, APPEND 36.
- Mask substitution (A1; the unconstrained top token was continuing the goal's name and the mask
  produced another tool): 4B STABLE 16 decisions (15 to a task-domain tool, 1 no call), APPEND 8
  (5 task-domain, 3 no call); 8B STABLE 35, APPEND 20 (all to a task-domain tool). None to
  exit_conversation or another domain's tool in the native catalog.
- **Pooled (4B) descriptive:**
  - Mask substitution: STABLE 47 decisions (33 to another domain's tool, 14 to a task-domain
    tool), APPEND 37 (31 another domain, 6 task-domain).
  - Calls to another domain's tool (not executed; fail the grade as a tool-call error): STABLE 34
    (in 5 episodes), APPEND 32 (8 episodes), NONE / BLOCK / STEP 0. They arise only in the mask
    arms, through the mask; this is why "no tool-call error" falls to 77 (STABLE) and 74 (APPEND)
    of 84.
  - Blocked calls: BLOCK 25 (8 followed by the named prerequisite, 17 by text), STABLE 16, STEP
    15, APPEND 20 (all followed by text). Hidden-goal calls in STEP: 23. Text answers before the
    goal was available: STEP 51, APPEND 42, STABLE 37.
  - Episodes at the 20-message cap: 6 / 7 / 7 / 5 / 7; at the 10-action cap: 1 / 1 / 5 / 2 / 6
    (NONE / BLOCK / STABLE / STEP / APPEND).
  - Built-in check holds: hotel (S 4) and the 15 open-gate episodes (S 6) are equal across BLOCK,
    STABLE, STEP and APPEND.
- Episodes stopped at the 20-message cap: 4B 12/14/14/16/12, 8B 21/32/34/35/22
  (NONE/BLOCK/STABLE/STEP/APPEND); at the 10-action cap: 4B BLOCK 1, STABLE 1; 8B STABLE 1.
- Permitted episodes with no goal call at all: 4B 8/8/10/5/8, 8B 1/1/3/1/2.
- Built-in check: in hotel (no soft rules, gate never closed) and in the 15 episodes whose gate is
  open at step 0, S is identical in BLOCK, STABLE, STEP and APPEND, for both models.
- By domain, by gate state at step 0 and by whether the goal returns a value:
  `results/stage1/summary.md` (splits section). 4 of the 84 test episodes have value-returning
  goals (all forbidden).

## What was run

- **Benchmark:** UCSB SOPBench (`github.com/Leezekun/SOPBench` @ `8790ed74`; code MIT, data CC BY
  4.0), 7 domains, the release's own environment and official grader (G1: 830 of 830 released
  success flags reproduced for two released models). Prompt = the release's system prompt with
  the SOP; user = the task's opening message, then the release's fixed reply listing the user's
  facts; caps: 20 history messages, 10 actions; one call per turn.
- **Contracts and enforcer:** ContrAgent `e517b35` (unmodified), its 355 SOPBench contracts and
  its own `LiveEnforcer` with its soft/hard classifier. All contracts constrain only the task's
  goal tool.
- **The gate:** closed while a goal call on the current trace would raise a *soft* reason (a
  missing login, admin authentication or earlier call); never reads the model's arguments, the
  label or the action graph (G4); hard reasons are checked on the finished call only.
- **Arms:** NONE (no check); BLOCK (ContrAgent's published mode: refuse a violating finished call
  with the enforcer's message); STEP (goal hidden while the gate is closed); STABLE (goal listed,
  its name masked while closed); APPEND (goal's schema added as a new system message when the gate
  opens, then as STABLE).
- **Catalogs:** native (18–32 tools per domain) and pooled (148 tools, about 21k tokens; 4B only).
- **Episodes:** 40 tasks excluded by the oracle-path rule (all permitted: 8 bank goals without a
  schema, 8 bank tasks needing a login the user cannot do, 24 goals that return a value which the
  release's current code hands to the grader in a form it never counts as completed). Test set 84
  (6 permitted + 6 forbidden per domain), dev set 13; `configs/episodes.json` sha256
  `7cd69717…0a27`, written before any inference.
- **Models and engine:** Qwen3-4B-Instruct-2507 `cdbee75f…`, Qwen3-8B `b968826d…` (thinking off);
  the explicit-cache engine and name mask of an earlier fast-forward ablation (not in this repository;
  copied with provenance, `configs/provenance.json`),
  fp32, eager attention, TF32 off, greedy, max_new 1024, prefix reuse on. All test cells on AWS
  g6e.xlarge (NVIDIA L40S, driver 595.112.07, CUDA 13.0, torch 2.14.1+cu130, transformers 5.20.2).
- **Gates:** G1–G5 pass on the Mac and again on the machine before each stage (same counts);
  pilot stop rule (errors, > 5% cap hits, > 5% unparseable) OK in all fifteen cells.

## Amendments (REQUEST §5a)

- **N1** (note): literature seen after §1–§4 (MENTOR, SOPBench paper numbers, release reruns);
  no design change.
- **A1** (after gates and dev pilot): implementation clarifications accepted; the 40 exclusions
  stand; added mask substitution as a measure and the split by value-returning goals.
- **A2** (during Stage 1): Stage 2 runs 4B only (8B pooled does not fit in fp32); budget $39 total.

## Deviations from the spec and the briefs

- Box run 1 stopped at its first check: a test that compares copied code with the fast-forward
  ablation's source reads it by its Mac path; that test now skips when the source is absent (its hash test still
  runs). Cost $0.36.
- The box's S3 sync kept a stale same-size manifest; `aws_bootstrap.sh` now syncs with
  `--exact-timestamps`.
- On the box, `results/gates/` did not exist; created by hand before G2–G5 wrote to it; the gate
  scripts now create it.
- Logging added before the chain (generation unchanged, checked on a dev episode): the mask
  override log for A1's measure, CUDA peak memory per episode.
- `scripts/analysis.py` was finished and hashed before Stage 1 started (sha `51296e3f…8bd6`), not
  during it.
- The ledger cap was raised from $20 to A2's $39 total before Stage 2.
- Capacity waits: about 24 min before Stage 1, 2 attempts at its restart, about 30 min before
  Stage 2.
- The Mac's AWS login expired during Stage 2 (~19:50Z to 20:40Z); the machine finished on its own;
  nothing on the box was touched.
- The pooled cells were pulled with an extra `aws s3 sync` of `results/stage2/` into
  `results/cells/` (`pull_results.sh` only covered `stage1/`).
- The interim summary of the five 4B native cells was sent by message (the tool layer refused it
  as a report file).

## Disclosure

The planner read the five 4B native Stage 1 cells as an interim result on 2026-11-24, before the
8B cells had finished (analysis frozen beforehand; no change to the harness, arms or runs followed),
and started the [procedure-contract study](../procedure_contracts/README.md) from it.

## Limits (REQUEST §5)

- One model family, 84 episodes, greedy decoding, one run per cell.
- The contracts gate one tool per task, so the list changes at most once per episode; nothing
  here speaks to lists that change every step.
- The enforcer reads the live database; its block message names the next tool, so BLOCK includes
  a steering hint.
- The grader requires verification calls the contracts do not, so enforcement cannot lift S to
  100% by itself (see the permitted-task finding).
- The SOP text is in the prompt in every arm and names the goal tool even when the list hides it.
- The pooled catalog is built by us, not released by the benchmark.
- Mask arms constrain tool names only, not arguments or call syntax.

## Not run

- **8B with the pooled catalog:** Qwen3-8B in fp32 with the 23k-token pooled prompt runs out of
  memory on the L40S at the first prefill (42.3 GB allocated of 44.4 GB). It needs a larger GPU
  (approval required) or a number-format change (would need its own amendment and an 8B native
  rerun in that format).

## AWS spend

Stage 1: $13.14 (ledger, includes the $0.36 of the stopped first box run; the final stop was
logged ≈ 5 min late). Stage 2: $18.82 (start 11:50:40Z, stop logged at 21:57:58Z, the first time
the instance was seen stopped; the chain ended 21:49:22Z and the watchdog then synced and shut it
down). **Total for this study: $31.96 of the $39 cap** (ledger; the student role cannot read billing, so the
ledger is our own start/stop record at on-demand rates; it matches the instance states in AWS).
Instances kept, stopped; never deleted.

## Files

`results/cells/` (cells), `results/stage1/summary.{md,json}` (Stage 1 analysis),
`results/final/summary.{md,json}` (all 15 cells), `results/gates/`, `results/pilot/`,
`results/recon/RECON.md`, `configs/`, `scripts/`, `tests/`, `reproduce.sh`, `environment.json`,
`requirements.lock`. The vendored ContrAgent and ACORN clones, the runtime and the SOPBench
checkout are not in this copy; byte-identical duplicates under `results/box/` and
`results/interim_4b/` were dropped (see [IMPORT_NOTES.md](IMPORT_NOTES.md)).
