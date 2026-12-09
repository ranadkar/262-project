# RV2 — Cost accounting from existing logs (pre-registration)

Written 2026-12-07, before any of the three figures below was computed. No model runs, no GPU.
Everything is recomputed from raw logs that KV4, KV6, KV7 and KV8 already saved; those folders are
read only. Before writing this file the logs were opened only to learn their field names and to
read the loop code (no time share, refusal share or token share was computed). One check was run
before this file because it decides how Figure C can be done at all (§5.4): the 8B prompt token
ids that KV4 logged were decoded and re-encoded with the local 4B tokenizer (498 of 498 prompts,
1.29 M tokens, identical).

Purpose: three cost figures for the class project "Runtime Verification Overheads in Tool-Using
LLM Agents", each with a results file and the code that produced it, so they can be cited.

## 1. Sources (read only)

| exp | files | engine | device / precision | prefix reuse |
|---|---|---|---|---|
| KV4 | `KV4_distractor_scaling/results/cells/*_cuda.jsonl` (23 cells), `*_mps.jsonl` (3 cells, kept apart) | project's HF research engine (`scripts/engine.py`: explicit-KV forward, eager attention, greedy, max 256 new tokens) inside ACORN `acorn` condition | L40S CUDA fp32, TF32 off / Mac MPS fp32 | on (CUDA) / off (MPS), per the cell's `prefix_reuse` field |
| KV6 | `KV6_native_catalog/results/cells/*.{episodes.jsonl,decisions.jsonl.gz}` (15 cells) | same engine, KV6 loop (`scripts/loop.py`), max 1024 new tokens, stop at first `</tool_call>` | L40S CUDA fp32 | on |
| KV7 | `KV7_procedure_duties/results/cells/*` (8 arms) | same engine, `kv7loop.py` | Mac MPS fp32 | on |
| KV8 | `KV8_hint_plus_enforcement/results/cells/*` (12 arms) | same engine, `kv8loop.py` | Mac MPS fp32 | on |

Excluded: KV4 `g2_4b_STABLE` (a 5-episode gate run), KV4's vLLM replay files (another engine),
KV2/KV5 cells (not in the brief), every pilot/dev folder. Episodes that carry an `error` field
are left out of every number and counted.

Engine caveat carried into every output: the wall clock is that of the project's research engine
(a hand-written fp32 forward pass with a Python decode loop, one request at a time), not of a
serving engine. The source READMEs say so (KV4: latency claims come only from the vLLM replay;
KV6: "No latency claim: the engine is the research HF engine"; KV8: wall seconds carry run-order
and machine-state effects). Shares of wall time describe where this engine's time went, not what
a production server would spend.

## 2. Figure A — where the time goes

Per cell (KV4 CUDA, KV4 MPS, KV6, KV7, KV8), over the episodes without `error`:

- `W` = episode wall seconds. KV4: `wall_s` (time.time around `run_episode`, rounded to 0.01 s).
  KV6/KV7/KV8: `seconds` (time.time around `run_episode` in `run_cell*.py`).
- `P`, `D` = sums over the episode's decisions of `t_prefill` and `t_decode` (perf_counter with a
  device synchronize; `engine.py`).
- Residual `R = W − P − D`.
- **Shares** = ΣD/ΣW, ΣP/ΣW, ΣR/ΣW over the cell (ratio of sums, not mean of per-episode ratios).
  95% interval: bootstrap over episodes (resample episodes with replacement, recompute the ratio
  of sums), B = 5000, seed 20261207, percentile.
- Means per decision: ΣP/n_dec, ΣD/n_dec, ΣR/n_dec (n_dec = number of logged model decisions).
- **Residual per executed call** = ΣR / n_exec, where
  - KV4: n_exec = calls the model wrote that ACORN executed + ACORN fast-forward (symbolic) steps.
    Calls executed = Σ over decisions of `len(calls)` − `blocked` (ACORN's blocked proposals:
    stage + contract) − `blocked_reasons.unknown` (unknown tool names, which ACORN does not count
    in `blocked`). Fast-forward steps (`symbolic_steps`) execute a tool without a model call; they
    are included because their tool and controller time is inside R. Also reported: residual per
    model-written call (Σ len(calls)).
  - KV6/KV7/KV8: n_exec = decisions with `outcome == "executed"` (one call per turn).
- KV6/KV7/KV8 also log `wall` per decision (perf_counter around `policy.generate`), so R splits into
  - R_gen = Σ wall − P − D (inside generate, outside the two timers), and
  - R_loop = W − Σ wall (everything outside generate).
  Both are reported as shares of W and per decision / per executed call.
- Row labels: experiment, model, arm/condition, catalog or N, device, GPU or machine host, dtype,
  prefix reuse, engine.

What the residual contains (from reading the loop code; stated in the output):

- KV4 (`closedloop.py`, `collect.py`, vendored ACORN `acorn/loop.py`): ACORN's controller
  (contract validation, LTLf monitors, stage boundary), the observe-mode auditor, the tracer,
  fast-forward (symbolic) steps with their binders, the simulated SOP-Bench tools, chat-template
  rendering (`apply_chat_template`), tokenization, KV buffer allocation (`new_kv`) and prefix copy
  (`clone_prefix`, GPU/MPS work outside the prefill timer), detokenization, call parsing, grading,
  logging, Python. ACORN keeps its own `time_controller_s` / `time_tools_s`, but KV4 did not save
  them, so **nothing in R has its own timer**. The decode-time name mask's CPU work (it decodes
  the whole output at every step) is **inside** `t_decode`, not in R.
- KV6/KV7/KV8 (`loop.py`, `kv7loop.py`, `kv8loop.py`, `run_cell*.py`): R_gen = rendering,
  tokenization, KV allocation/copy, detokenization (timed together by the per-decision `wall`);
  R_loop = TaskEnv construction, ContrAgent `LiveEnforcer` construction and `on_call`, gate state,
  arm view / list building, KV7/KV8 `DutyMonitor` (admissibility, open duties, observe), message
  deep copies, call parsing, simulated tools, hint/append messages, the SOPBench grader (`E.grade`,
  called inside `run_episode`), the end-of-episode cache flush, Python. Only the R_gen / R_loop
  split has a timer; the enforcer, monitor, tools and grader have none of their own. The name
  mask's CPU work is inside `t_decode`.

## 3. Figure B — cost of refused calls (KV6, KV7, KV8)

Each decision is one model turn with at most one call (all three loops stop at the first
`</tool_call>`). Its `outcome` is one of `executed`, `blocked` (ContrAgent's LiveEnforcer refused
the finished call), `refused_procedure` (KV7/KV8 only: the procedure monitor refused it),
`refused_unlisted` (the name was not in the current list), `other_domain` (KV6 pooled only: a
tool of another domain), `text`, `exit`.

**Primary definition — refused by the enforcer or gate.** A decision is refused iff
- `outcome ∈ {blocked, refused_procedure}`, or
- `outcome == refused_unlisted` and the called name is one of the task domain's native tools
  (the arm withheld a real tool: KV6 STEP hides the goal while the gate is closed, KV6 APPEND
  before the goal is appended; KV7/KV8 P_HIDE/H_HIDE hide inadmissible tools, P_APPEND/H_APPEND
  before a tool is appended).
The domain's native tool set is the `tools_shown` of the experiment's arm that always lists the
full native catalog (KV6 NONE native, KV7 NONE, KV8 BASE), united over its decisions per domain.

**Secondary definition — any refused call:** primary, plus `refused_unlisted` with a name outside
the domain's native tools (invented names) and `other_domain`. Reported next to the primary.

**Mask rewrites (not refusals), counted separately** in arms with a decode-time name mask (KV6
STABLE/APPEND, KV7 P_MASK/P_APPEND, KV8 P_MASK/P_APPEND/H_MASK/H_APPEND), from
`mask_override_log` (entries `{pos, seg, top, chosen}`):
- any override: the decision has ≥ 1 entry;
- name rewrite: ≥ 1 entry where `seg + top` starts with `<tool_call>\n{"name": "` and is longer
  than it, i.e. the rejected top token would have written into the tool-name field.

Per arm: episodes, decisions, mean decisions per episode, refused decisions (primary, secondary),
mask-rewrite decisions (both counts), and the share of the arm's
(i) generation time Σ(t_prefill + t_decode), (ii) output tokens Σ n_out, (iii) computed prompt
tokens Σ prompt_computed that the refused decisions account for (ratio of sums over the arm).
Interval for each share: bootstrap over episodes as in §2.

Paired contrasts on the share of generation time (primary definition), paired bootstrap over
episodes matched by task id (resample task ids, recompute both arms' ratio of sums, take the
difference; B = 5000, seed 20261207):
- KV6, for 4B native, 8B native and 4B pooled: BLOCK − STABLE (mask arm), BLOCK − STEP (hide arm).
- KV7: P_BARE − P_MASK, P_GUIDE − P_MASK, P_BARE − P_HIDE, P_GUIDE − P_HIDE (both procedure
  blocking arms; the brief says "a blocking arm", so both are reported).
- KV8: the same four, and their hinted versions H_BARE − H_MASK, H_GUIDE − H_MASK,
  H_BARE − H_HIDE, H_GUIDE − H_HIDE.
"Excludes 0" is reported; nothing is claimed beyond that (no multiplicity correction).

Scope statement carried into the output: only the refused decision itself is counted; the later
turns the refusal causes (re-planning, the owed calls, extra decisions) are not attributed to it.
The mean decisions per episode is shown so a reader can see extra turns across arms.

## 4. Figure C — output tokens fixed by the grammar (KV4)

Cells: the four native KV4 CUDA cells 4b_STEP_M, 4b_STABLE, 8b_STEP_M, 8b_STABLE (primary), and
every other KV4 cell whose tokenizer is local (all 4B cells, CUDA and MPS) at no extra cost.

Per decision, `text` (KV4's decoded output with eos removed; special tokens kept) is re-tokenized
with the cell's tokenizer (`add_special_tokens=False`, offsets on). Characters are labelled first,
then tokens:

1. Tool-call spans follow KV4's own parser (`common.parse_calls`): each match of
   `<tool_call>\s*(.*?)\s*</tool_call>` (non-greedy, DOTALL). The match is well formed iff the
   inner blob parses as a JSON object with a string `name` (as `json.loads` + `obj["name"]`).
   - Well formed: `<tool_call>`, `</tool_call>`, the whitespace around the blob, all JSON
     punctuation and whitespace, the top-level keys `"name"` and `"arguments"` with their quotes
     and colons, and the quotes around the name value → **wrapper**. The name's characters
     (without quotes) → **tool name**. Each top-level key of the `arguments` object, from its
     opening quote through its colon → **argument key**. Each argument value's JSON text (strings
     with their quotes; nested objects/arrays whole, nested keys included) → **argument value**.
     If `arguments` is not an object, its whole JSON text → argument value. Any other top-level
     key/value pair → argument value (content the model chose).
   - Not well formed: the whole match → **malformed**.
   - An opening `<tool_call>` with no closing tag after it → from there to the end of the text →
     **malformed**.
2. Outside tool-call spans: a maximal segment that is all whitespace and touches a tool-call span →
   **wrapper** (the template's newline between calls); every other outside segment → **free text**.
3. Tokens: **primary** = fractional, a token counts toward each category in proportion to its
   characters (empty-span tokens take the category of the character at their start offset, or of
   the previous character at the end of the text). **Sensitivity** = majority vote, ties to the
   category of the token's first character.
4. End of turn: KV4's `n_out` includes the `<|im_end|>` (or eos) token when generation stopped on
   it. It is its own category **end-of-turn**, in the denominator and in no sum. A decision ended on
   eos iff `n_out < 256`, or `n_out == 256` and retokenized count + 1 == 256.
   Denominator = retokenized tokens + end-of-turn tokens.

Reported per cell: share of each of the 7 categories (6 of the brief + end-of-turn), and the two
sums S1 = wrapper + argument keys, S2 = wrapper + tool names + argument keys, both primary and
majority; also the same with end-of-turn left out of the denominator.

Fidelity diagnostic: per decision, retokenized count + end-of-turn vs logged `n_out` (greedy
decoding under a mask can produce non-canonical token sequences). Count of differing decisions and
the summed absolute difference are reported.

## 5. Gates (stop on failure)

- **G1 reader check**, before any figure. My readers must reproduce numbers the sources state, at
  the printed precision: |mine − stated| ≤ half a unit of the last printed digit (+1e-9). Checks:
  - KV7 README cost table: per arm (8) mean computed prompt tokens, reused, output tokens, model
    calls, wall s per episode.
  - KV8 README cost table: the same five per arm (12).
  - KV6 `results/final/summary.md` cell table: per cell (15) computed/ep, reused/ep, out/ep,
    calls/ep; and the README's native ranges (computed 5.5k–5.6k in NONE/BLOCK/STABLE/APPEND for
    both models, STEP 6.9k (4B) and 7.2k (8B); reused 25.7k–32.9k; output 341–386 (4B), 213–286
    (8B); calls 5.7–7.0) as min/max over the native cells at the printed precision.
  - KV4 PROGRESS (2026-11-02 03:04): 4B STEP_M CUDA mean 24.5 s per episode, 5.2 decisions per
    episode, decode 4.4 s and prefill 0.32 s per decision. KV4 README: 4B output tokens per
    decision 94 (STEP+M), 126 (STABLE native), 82–86 (STABLE 25 and 50 far, the cells meant by
    "25–50"; min/max). KV4 `results/tables.md`: mask overrides and blocked unknown/stage/contract
    per KV4 cell (all cells in that table that are KV4 files).
- **G2 counts**: episodes and decisions per cell equal the source: KV4 60 episodes per cell, 312
  decisions (4B STEP+M) and 235 (4B STABLE native); KV6 84 episodes and decisions per cell
  (summary.md / stopcheck.json); KV7 102 episodes and decisions per arm (stopcheck.json); KV8 96
  episodes and decisions per arm (README: BASE 542 … H_APPEND 737, 8,044 total).
- **G3 source integrity**: every file read has its SHA-256 compared with the source folder's
  `checksums.json`; any mismatch or missing entry is listed. A mismatch stops the run.
- **G4 retokenization fidelity (Figure C only)**: if in any cell more than 10% of decisions have a
  retokenized count (+ end-of-turn) different from `n_out`, Figure C stops and is reported before
  being interpreted.

## 5.4 Figure C and the 8B tokenizer (open, needs a decision)

The 8B cells were generated by `Qwen/Qwen3-8B` rev `b968826d`, whose tokenizer is not on this
machine (only the 4B Instruct-2507 tokenizer is). Evidence collected before this file: all 498
logged 8B prompts of 8b_STEP_M_native and 8b_STABLE_native (1,290,567 tokens, both directions of
the chat, max id 151,668) decode with the 4B tokenizer and re-encode to the identical id
sequence. Options, not chosen here: (a) download the 8B tokenizer files (tokenizer.json about
11 MB plus small configs) for the pinned revision; (b) use the 4B tokenizer for the 8B rows on
that evidence, labelled; (c) a character-based version. Until decided, the 8B rows of Figure C are
"pending" and the code takes the choice as a flag.

## 6. Earlier quoted numbers, and how they are compared (fixed now)

| quote | source | compared with |
|---|---|---|
| decode 90–96%, prefill 4–9%, tools + controller + Python 0.1%, under 5 ms per call | AGENTS.md, "four native cells" on the L40S | Figure A over 4b_STEP_M, 4b_STABLE, 8b_STEP_M, 8b_STABLE native CUDA (interpretation of "four native cells": the only native KV4 cells run on CUDA for both models in both 2×2 conditions with a mask) |
| 90.5–95.6% / 4.3–9.4% / 0.11–0.13%, 4.5–5.5 ms per executed call | read-only check, 2026-11-30 week | same four cells, my definition |
| refused-decision share of generation time (KV7, KV8, KV6 per arm) | read-only check, definition unknown | Figure B primary share of generation time |
| 40–58% of output tokens are scaffold + names + keys | AGENTS.md 2026-11-15 | Figure C S1 and S2 range over the four native cells |

A quoted number is "reproduced" if my value rounded to the quote's printed precision equals it
(ranges: min and max over the same cells); otherwise it "changes", and the difference is given.
No definition above is changed after seeing these comparisons; if one has to change, the change is
written as a dated amendment below with its reason.

## Amendments

### A1 (2026-12-07, written before any figure was computed; decided by the planner)

**Why.** The first gate run (`results/gates.{json,md}`, kept unchanged; diagnosis in
`results/gates_diagnosis.md`) failed G1 on 4 of 284 checks. In all four the reader equals the
source's own machine-computed output exactly, and the mismatch is in a hand-written README number:
double rounding in KV7 NONE and KV8 H_GUIDE computed prompt tokens (5605.45 → 5605.5 → "5,606";
5852.46 → "5,853"); a KV6 README range ("5.5k–5.6k") that holds only for 4B; a KV4 README range
("82–86") that covers far and near cells, where §5 read it as far only.

**What changes (G1 only).**
- KV7 and KV8: the reference values for the five per-arm cost means are taken from each source's
  `results/analysis/summary.json` (`per_arm[arm].cost`: prompt_computed, prompt_reused,
  output_tokens, model_calls, seconds) instead of the README table. The tolerance is the same as
  before: half a unit of the README's last printed digit for that column.
- KV6: the README's "5.5k–5.6k" range for NONE/BLOCK/STABLE/APPEND is checked over the 4B native
  cells only. The 60 per-cell checks against KV6's `results/final/summary.md` stay as they are.
- KV4: "82–86" is checked as min/max over the 4B STABLE 25 and 50 cells, far and near.

**What does not change.** Tolerances, every definition for Figures A–C, the comparison rules in §6,
G2, G3, G4, and the stop rule (any failing check under A1 stops the run). The A1 gate run is saved
as `results/gates_A1.{json,md}` beside the original; Figures read `gates_A1.json`.

**Figure C tokenizer (decided with A1, REQUEST §5.4): option (b).** The 8B rows use the local 4B
tokenizer, labelled as such; no download. Evidence: `scripts/tok8b_roundtrip.py` →
`results/tok8b_roundtrip.json` (all logged 8B prompts of the two 8B native CUDA cells decode with the
4B tokenizer and re-encode to identical ids).
