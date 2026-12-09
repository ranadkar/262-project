# KV4: When does the stable full tool list stop winning?

Pre-registration. Written 2026-11-01, **before any KV4 inference**. The direction came from
the user in conversation (2026-11-01): add distractor tools to the existing SOP-Bench
domains, decompose STABLE into its two factors, and run Qwen3-8B on the AWS sandbox.
Choices the user did not make are marked **[call]** (the assistant's). Anything added after
results are seen will be labelled *post-hoc*.

## 1. Why

KV2 (`../KV2_acorn_kv_reuse/README.md`) and KV3 (`../KV3_staleness_vs_propagation/README.md`)
found that under ACORN step masking, every training-free KV reuse method lost to the simple
baseline **STABLE**: show the full tool inventory in a fixed prompt and restrict tool
*names* at decode time. STABLE reached 60/60 at 149 token-eq/decision; the step-masked
reference (FULL) 47/60; PC_H 33/60 at 454.

But those domains are tiny: 4–10 tools each, a median of **one** visible tool per ACORN
step, a 306-token tool block (KV2 Phase B, 269 decisions). Showing everything was nearly
free. The setting that motivates dynamic tool lists (hundreds of tools) was never tested.

Two questions:

- **Q1 (decomposition).** STABLE differs from FULL in two ways at once: the prompt shows
  the full inventory (*information*), and tool names are masked at decode time (*mask*).
  Which one produces 60/60 vs 47/60?
- **Q2 (scaling).** As the inventory grows with distractor tools, at what size N\* does
  STABLE stop winning, on task success and on real serving cost?

## 2. Key structural fact

ACORN's contracts only ever admit real SOP tools. A distractor is never in the step-masked
list, so **every step-list condition is independent of N**. Only full-list conditions grow.
If the model calls a distractor, ACORN blocks it at `acorn/loop.py:363` as an unknown tool
("unknown tool X: choose one of available_tools … no other tool exists") and returns the
admissible list. **No contract is added or changed.** Distractors exist only in the prompt
our adapter renders.

Where things live (verified in the pinned code): ACORN computes the admissible set,
fast-forwards determined steps and validates every call (`loop.py`, `control.py`). Our model
adapter (KV2 `scripts/closedloop.py::ReuseACORN`) chooses what list goes into the prompt and
whether `NameConstraint` (KV2 `scripts/engine.py:202`) restricts the decoded name. All KV4
conditions are switches in that adapter, plus ACORN's own `mask_granularity` argument.

## 3. Design

### 3.1 Fixed setup (identical to KV2/KV3 unless stated)

- ACORN `416bf99`, condition `acorn`; ContrAgent `e517b35`; both unmodified copies.
- The same 60 episodes: aircraft_inspection, content_flagging, customer_service,
  patient_intake, warehouse_package_inspection × the first 12 labeled rows.
- Greedy decoding, `max_new_tokens=256`, float32 for every correctness run.
- Models:
  - **4B**: `Qwen/Qwen3-4B-Instruct-2507` @ `cdbee75f17c01a7cc42f958dc650907174af0554`.
  - **8B**: `Qwen/Qwen3-8B` (no 8B Instruct-2507 exists; checked on HF 2026-11-01), revision
    pinned at first download, chat template with `enable_thinking=False`. It is a related
    model, not "the same model, bigger"; the write-up must say so.

### 3.2 Conditions

Two adapter switches: **list** shown in the prompt and **mask** at decode time.

| Name | Prompt list | Name mask | ACORN `mask_granularity` |
|---|---|---|---|
| STEP | admissible list (what ACORN passes) | off | step |
| STEP+M | admissible list | on (admissible names) | step |
| FULLINV | real inventory + N−native distractors | off | step |
| STABLE | real inventory + N−native distractors | on (admissible names) | step |
| HINT | what ACORN passes in hint mode (current stage's tools) + ACORN's "[ACORN] Currently permitted tools: …" message | off | hint |

Notes:
- STEP = KV2's FULL reference; STABLE at native N = KV2's STABLE. For 4B these two cells are
  **reused** from KV2 (`phaseA_episodes.jsonl`, `phaseC_STABLE.jsonl`), not rerun.
- In every condition ACORN still fast-forwards and validates; only neural steps differ.
- The real inventory is `agent.registry.schemas()` as KV2 captured it.
- HINT is ACORN's own cache-friendly variant. In these domains the flows are `GraphFlow`s, so
  hint mode exposes the current stage's tools, not necessarily the whole inventory. HINT is
  run at native N only **[call]**.

### 3.3 Distractors

- **N grid** (total tools in the prompt): native (4–10), 25, 50, 100, 200 **[call]**.
- **far arm:** tools of the other nine SOP-Bench domains (87 tools in all ten domains), then
  BFCL functions from the locally installed `bfcl_eval` data (1,853 distinct definitions,
  Apache-2.0; the 162 multi-turn class functions first) **[call]**. Converted to the
  `toolspecs.json` schema, deduplicated, no name equal to any real tool name.
- **near arm:** sibling operations of each domain's real tools, *not synonyms*: e.g.
  `VerifyAircraftClearance` → `RevokeAircraftClearance`, `ScheduleAircraftInspection`; never
  `CheckAircraftClearance`. Generated once by the assistant from a written rubric (saved in
  `configs/near_rubric.md`) **[call]**, frozen to `configs/distractors_near.json`, checked
  automatically (no name collision, no near-duplicate description), then **reviewed by the
  user by hand**. Near arm only up to N = 50.
- **Nesting:** per domain and arm, the N=25 set ⊂ N=50 ⊂ N=100 ⊂ N=200. Larger N only adds.
- **Placement:** distractors interleave with the real tools at positions drawn with a fixed
  seed **per domain** (not per episode), so all episodes of a domain share one STABLE prompt
  prefix. Inserting new tools for larger N keeps the earlier relative order. The rendered
  index of each real tool is logged.
- Distractors are never registered in ACORN and never executed.

### 3.4 Cells to run

| Model | Where | Cells |
|---|---|---|
| 4B | Mac (KV2 engine, unchanged) | STEP+M, FULLINV@native, HINT@native |
| 4B | AWS L40S (ported engine) | **STEP+M** (Q2 comparator); STABLE@{native, 25, 50, 100, 200} far; STABLE@{25, 50} near; FULLINV@{50, 200} far; FULLINV@50 near |
| 8B | AWS L40S | STEP, STEP+M, FULLINV@native, STABLE@native, HINT@native; STABLE@{25, 50, 100} far; STABLE@{25, 50} near; FULLINV@50 far, FULLINV@50 near |
| 8B | AWS H100 (only if the sandbox administrator approves) | STEP+M, STABLE@200 far, FULLINV@200 far |

60 episodes per cell. **Engines are never mixed inside a comparison [call]:** Q1 uses only
Mac cells for 4B (KV2's engine) and only L40S cells for 8B; Q2 compares each STABLE(N) only
with STEP+M from the same machine and engine (hence 4B STEP+M on the L40S, and STEP+M again
on the H100 if that row runs). 4B STABLE@native is rerun on the GPU as a cross-engine check
against KV2's 60/60. It is **reported, not gated**: the Q2 curve is defined on GPU cells only,
so a shortfall changes no rule; the write-up states both numbers. Every distractor N for 4B runs on the GPU (one engine along the whole curve)
**[call]**. 8B fp32 at N=200 likely does not fit next to its KV on a 48 GB L40S (weights
≈ 33 GB), hence the H100 row.

## 4. Metrics (pre-registered)

**Per episode:** task success (ACORN's grader), Wilson 95% CI; valid-call rate after the
first call; blocked proposals by reason (unknown tool / outside stage / contract);
**distractor-call attempts** (FULLINV cells: calls naming a distractor; STABLE cells: decode
steps where the mask overrode a distractor name, from `NameConstraint.masked_steps` plus the
overridden token); model calls; never-submit vs wrong-submit; `proc_clean` audit.

**Cost, three ways:**
1. Token-eq of prefill per decision, as in KV2 (recomputed tokens × layers / layers;
   STABLE = prompt tokens minus the longest common prefix with the previous call).
2. **Real latency** on the L40S: TTFT, end-to-end time per decision and per episode, prefix
   cache hit rate, peak KV memory. Measured by **replaying the recorded prompt sequences** of
   each closed-loop cell through vLLM with automatic prefix caching, bf16, output length
   forced to the recorded length **[call]**. Latency depends on prompt structure and length,
   not on the fp32 outputs; the write-up says replayed traces. Replay protocol **[call]**:
   - Warm-up: a kernel-only pass on unrelated synthetic prompts, then **reset the prefix
     cache**, so each condition pays its own cold prefills (STABLE: one long cold prefill
     per domain, reused afterwards).
   - **Primary: concurrency 1**, episodes of a domain in order (a single agent session; the
     STABLE prefix is shared across that domain's episodes). N\*_cost is defined here.
   - **Secondary: concurrency 8 and 32**, episodes interleaved, to expose cache pressure and
     eviction, which is where dynamic lists could win under real serving. Reported as a
     curve per concurrency; no decision rule.
3. Prompt length in tokens per N (rendered), so "tools" and "tokens" can both be axes.

Machine type, GPU, model, vLLM/torch versions and seed are written next to every result
file. Final latency numbers are taken on on-demand machines (sandbox rule).

**Uncertainty:** paired cluster bootstrap over episodes, 5,000 resamples, seed 20261101,
95% percentile intervals. Exact McNemar for paired success where useful. Empty cells are
"n/a (n=0)".

## 5. Hypotheses and decision rules

### Q1: the 2×2 at native N (per model)

Cells on the same 60 episodes: a = STEP, b = STEP+M, c = FULLINV, d = STABLE.
- Information effect I = ((c − a) + (d − b)) / 2
- Mask effect M = ((b − a) + (d − c)) / 2
- Interaction X = (d − c) − (b − a)

An effect is claimed only if its paired-bootstrap CI excludes 0. If neither I nor M
excludes 0, state that n = 60 cannot separate them. HINT is reported beside the 2×2 as
ACORN's own variant; it enters no rule.

### Q2: crossover (per model × arm)

Success comparator: STEP+M (same mask, list differs only by distractors and the
non-admissible real tools).
- **N\*_success-loss** = the smallest N with STABLE(N) − STEP+M paired CI entirely < 0.
- **N\*_success-tie** = the smallest N with that CI's lower bound ≤ 0 (STABLE no longer
  clearly better).
- **N\*_cost** = the smallest N where STABLE's mean replayed latency per decision (warm
  prefix cache) exceeds STEP+M's under the same vLLM replay.
- Report "> 200" (or "> 100" for 8B without the H100) when no crossover occurs. A
  non-monotone curve is reported as observed.

## 6. Gates (stop and report if any fails)

- **G1:** unit tests pass, written red first: distractor builder (schema, dedupe, no real
  name, nesting, deterministic placement); ACORN blocks an unregistered name with the
  unknown-tool message; HINT exposes what `control.py:513-516` says; `NameConstraint`
  never emits a distractor name; `enable_thinking=False` produces no thinking content.
- **G2:** with zero distractors, the injection path renders byte-identical prompts to KV2
  STABLE, and the copied Mac harness reproduces KV2 `phaseC_STABLE.jsonl` exactly (every
  decision text and outcome) on the first row of each domain.
- **G3 (GPU port):** the ported fp32 engine (CUDA, SDPA, TF32 disabled) replays KV2's 269
  Phase B FULL prompts. Every greedy output must equal the Mac text, except decisions where
  the Mac's top-2 logit margin at the first divergent token is < 0.01 **[call]**. Any other
  divergence fails the gate.
- **G4 (near arm):** the user has approved `configs/distractors_near.json` before any near
  cell runs.
- **G5 (8B):** an 8B smoke run of 5 episodes completes with no thinking content and no
  harness errors before the 8B cells start.
- **G6 (budget, set by the user 2026-11-01): KV4 must not exceed $100 of sandbox spend.**
  The student role cannot read Cost Explorer or Budgets (checked: AccessDenied), so spend is
  tracked by our own ledger (`results/aws_ledger.jsonl`): every launch/start/stop/terminate
  with timestamp and instance type, billed at the on-demand rate even for Spot
  (conservative), plus EBS at $0.08/GB-month. `scripts/aws_cost.py` prints the running total
  and checks it against `gpu ls`. Rules: (a) before every launch or start, project the run's
  cost; do not start if spent + projected > $100; (b) at $75 spent, stop and report to the
  user before any further run; (c) each GPU machine runs an on-box watchdog that stops it
  when the ledger-projected total reaches $100 or the job ends. The H100 row needs the sandbox administrator's
  approval **and** must fit inside the same $100.

Run order: G1 → G2 → Mac cells → distractor pools → G4 → AWS setup → G3 → 4B GPU cells →
G5 → 8B cells → vLLM latency replay → analysis.

## 7. Infrastructure

- Mac: copies of KV2's scripts and venv/SOP-Bench symlinks, as KV3 did; one model process at
  a time.
- AWS: `contragent-research-sandbox`, us-west-2, g6e.xlarge (1× L40S 48 GB). Setup on a
  t3.large first. Cost levers **[call]**: correctness runs (resumable, checkpointed) may use
  Spot; final latency replay uses on-demand only (sandbox rule). The GPU engine reuses the
  exact KV of the longest common token prefix with the previous call (prefix tokens' KV does
  not depend on later tokens) and recomputes only the suffix; G3 also checks this path
  against a full prefill. Weights go to `s3://contragent-kv-research-<aws-account>/models/` (check
  there first); results to `users/khris/kv4/`. Spot machines for development only; every
  runner resumable and checkpointing to S3. `gpu stop` whenever idle.
- SOP-Bench is CC BY-NC. The user decided (2026-11-01) that full result records containing
  SOP-Bench text (prompts, rows, tool outputs) may be stored under `users/khris/kv4/` in the
  group bucket (same research group, non-commercial). The SOP-Bench packs themselves stay
  on the machine's disk and are not copied to the bucket; nothing goes outside it.

## 8. Non-goals

KV reuse methods (PC/CB/EPIC) and periodic refresh are not run here; they come next only
if a crossover appears (then: refresh beyond N\*). No new contracts. No natural
large-inventory benchmark (BFCL-162, AppWorld) in KV4. No argument-level masking. Phase /
hint granularity only at native N.
