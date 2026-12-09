# Approximate KV reuse when contracts change the tool list

Names that remain in data files and records (experiment IDs, arm labels, file names) are explained in [`../README.md`](../README.md).

**In short.** This study tested whether training-free approximate KV reuse (Prompt Cache, EPIC, CacheBlend) can save prefill work when ACORN's contracts change the visible tool list at every step, first in a per-decision replay and then in the closed loop. It ran Qwen3-4B-Instruct-2507 in float32 with HF Transformers on an Apple M5 Max (MPS), on 60 Amazon SOP-Bench episodes. Replayed one step at a time, history reuse matched the full recompute on 85–90% of clean decisions, but carried through whole episodes it lowered task success from 47/60 to 33/60 (Prompt Cache) and 39/60 (CacheBlend); a stable full tool list with a decode-time name mask reached 60/60 at the lowest cost per decision.

This is a compact copy of the original experiment folder; [IMPORT_NOTES.md](IMPORT_NOTES.md) lists what was left out and how files were changed.

Attribution: the saved traces quote Amazon SOP-Bench material (Hugging Face dataset `amazon/sop-bench`); they retain the upstream attribution and CC BY-NC 4.0 terms.

Note added on import: a later fast-forward ablation (not in this repository) found that under ACORN's default `acorn` condition, used here, the final `submit_result` call is filled by a hand-written binder in the benchmark adapter rather than written by the model. "Task success" in this study therefore means reaching the report step with all contracts met.

## Terms used below

- **ACORN** is the contract controller used as the agent loop. Its contracts are checked by a lazy formula-progression monitor; with `mask_granularity=step` it shows the model only the tools admissible at the current step and verifies every call before it runs. "ACORN-step" is that setting.
- **Prompt layout.** Each prompt is split into the system prefix `S`, the tool block `T`, the history `H` and the new turns `D`. `D` is always recomputed.
- **Phase A** collects reference episodes with a full recompute at every call; **Phase B** replays each of their decisions with the earlier trajectory fixed to the reference; **Phase C** runs the closed loop with the reused cache carried from call to call.
- **FULL**: the admissible list, prefilled from scratch (the reference). **PREFIX**: an exact prefix cache, reused only up to the first changed token.
- **STABLE**: the full tool inventory in a prompt that never changes, with the tool *name* restricted at decode time to the admissible tools.
- **SHUF**: FULL with the tool list reordered; its disagreement with FULL is the noise band.
- **PC**: Prompt Cache style reuse (cached modules concatenated, no repair). **EPIC16 / EPIC128**: PC plus EPIC's repair, recomputing the first 16 or 128 tokens of each reused module. **CB15**: PC plus CacheBlend's repair, recomputing the 15% of tokens whose keys and values deviate most after layer 0.
- Suffix **_H**: only the history is reused (the tool block is recomputed). Suffix **_TH**: both the tool block (one module per tool) and the history are reused.

## Setup

Spec: `REQUEST.md` (pre-registered 2026-10-26). Running log: `PROGRESS.md`.
Model: Qwen3-4B-Instruct-2507 (pinned revision), fp32, Apple M5 Max (MPS), greedy.
Agent: ACORN `416bf99`, `mask_granularity=step`, on five Amazon SOP-Bench domains,
first 12 labeled rows each (60 episodes). ACORN and ContrAgent are unmodified.

## Results first

**1. Reusing stale history is nearly harmless for one step, but it falls apart over a
whole episode.** In the per-decision replay (Phase B, where the earlier trajectory is
fixed to the reference), Prompt Cache / EPIC / CacheBlend history reuse matches the
full recompute about as closely as simply reordering the tool list does. Once the cache
is carried forward through whole episodes (Phase C), task success falls from 47/60
(reference) to 33/60 (Prompt Cache) and 39/60 (CacheBlend-15%).

**2. Every error appears right after a contract-driven list change.** When ACORN keeps
the same tool list, every history-reuse method reproduces the full recompute exactly
(36/36 clean decisions). All of their mismatches come after a change. Typical case:
customer_service step 2, where history cached under the old list leads the model to call
`getAccountStatus` (not admissible) instead of `createSessionAndOpenTicket`.

**3. The industry default wins on both cost and outcome, with a caveat.** Showing the
full tool inventory with a stable prompt and restricting tool *names* at decode time
(STABLE) is the cheapest per decision. It never needs a repair, and in the closed loop
it reached **60/60** task success against ACORN-step's 47/60. The caveat: STABLE is not a
cache-only change. The model also *sees* the whole workflow, which changes its behavior
(81% call match vs FULL on clean decisions). The success gain comes from that extra
information, not from caching, and ACORN still verified every call (76 proposals
blocked).

**4. Repair methods help a little.** EPIC with a 128-token recompute is the best
history-reuse repair (90.3% clean match vs 85.0% unrepaired). CacheBlend-15% costs more
than unrepaired reuse and does not improve per-decision fidelity. In the closed loop it
recovered 6 more episodes than unrepaired Prompt Cache. Reusing the tool lines as
well (full Prompt Cache layout, as in the [per-tool cache composition pilot](../per_tool_cache_composition/README.md)) is clearly worse (73.7%).

### Phase B: per-decision replay (269 decisions, 60 episodes, all aligned)

The reference is FULL: the admissible list, recomputed from scratch. Cost is the prefill
compute per decision in token-equivalents (token×layers / 36). It counts everything
recomputed, including CacheBlend's layer-0 pass over all reused tokens.

| Condition | Call match, all 269 (pre-registered) | Call match, 186 where FULL is valid (post-hoc) [cluster 95% CI] | Same list / changed list (clean) | Own valid-call rate | Cost / decision |
|---|---|---|---|---|---|
| FULL (reference) | — | — | — | 69.1% | 1988 |
| PREFIX (exact prefix cache) | 100% by construction | 100% | — | 69.1% | 709 |
| **STABLE** (full list + name mask) | 60.6% | 81.2% [0.75, 0.86] | 30/36 · 121/150 | **95.5%** | **149** |
| SHUF (noise band, ≥2 tools, n=68) | 83.8% | 85.0% (n=60) | 6/8 · 45/52 | 91.2% | — |
| PC_H (history reused, no repair) | 80.3% | 85.0% [0.81, 0.88] | 36/36 · 122/150 | 68.8% | 454 |
| EPIC16_H | 84.8% | 86.0% [0.83, 0.89] | 36/36 · 124/150 | 64.7% | 470 |
| **EPIC128_H** | **87.4%** | **90.3%** [0.87, 0.94] | 36/36 · 132/150 | 69.5% | 582 |
| CB15_H (CacheBlend 15%) | 83.3% | 85.0% [0.82, 0.88] | 36/36 · 122/150 | 65.4% | 553 |
| PC_TH (tools + history reused) | 72.5% | 73.7% [0.68, 0.79] | 34/36 · 103/150 | 68.4% | 149 |
| EPIC16_TH | 79.2% | 78.0% [0.72, 0.84] | 36/36 · 109/150 | 64.3% | 187 |
| CB15_TH | 77.0% | 77.4% [0.72, 0.82] | 36/36 · 108/150 | 67.3% | 301 |

Why the post-hoc column exists: FULL itself writes no tool call on 56 decisions and an
inadmissible one on 14, mostly in aircraft_inspection. Matching those outputs is not
meaningful. The pre-registered column is still reported, unchanged.

Episode totals (59 episodes where every condition ran, first call included, in
token-equivalents): FULL 10,982 · PREFIX 5,150 · STABLE 3,635 · PC_H 3,990 · EPIC128_H 4,574 ·
CB15_H 4,440 · PC_TH 2,597. STABLE's first prompt is longer because it shows every tool
(mean 2,968 vs 1,916 tokens, 1.6×), yet it is still cheaper over the episode than any history-reuse method except
PC_TH. Mean segment sizes: S 966, tool block 306, history 568, new content 149 tokens.

### Phase C: closed loop (cache chained across every call, 60 episodes per mode)

| Mode | Task success | 95% Wilson | vs reference rows (A→C) | Model calls | Valid calls after the first | ACORN blocks | Cost / episode |
|---|---|---|---|---|---|---|---|
| Reference (Phase A, FULL) | 47/60 | [0.66, 0.87] | — | 329 | 186/269 = 69.1% | 1 | 10,829 (FULL) |
| **STABLE** | **60/60** | [0.94, 1.00] | 13 F→T, 47 T→T | 235 | 174/175 = 99.4% | 76 | **3,622** |
| PC_H | 33/60 | [0.42, 0.67] | 14 T→F, 33 T→T, 13 F→F | 381 | 159/321 = 49.5% | 19 | 4,338 |
| CB15_H | 39/60 | [0.52, 0.76] | 9 T→F, 38 T→T, 1 F→T, 12 F→F | 376 | 179/316 = 56.6% | 9 | 4,807 |

Success by domain (aircraft / content_flagging / customer_service / patient_intake /
warehouse): reference 1/12/10/12/12; STABLE 12/12/12/12/12; PC_H 0/6/4/11/12; CB15_H
1/10/6/10/12.

**How the reuse modes fail in the closed loop.** One malformed or off-list call (for
example `"arguments={"` in content_flagging) makes ACORN reply with feedback. The model
then loops on prose about the missing prerequisite. Each later prompt reuses a cache that
was itself composed, so the staleness compounds. Episodes get longer (6.3 vs 5.5 calls),
which erases most of the cost saving.

**Why STABLE succeeds on aircraft.** With only the step-admissible tool visible, the model
does not know what comes next. It writes summaries or invents
`SubmitAirworthinessVerificationReport`. Shown the whole inventory, it writes multi-call
turns that follow the SOP. ACORN still blocks the calls that are not admissible at that
step (76 blocked), and the run ends with a clean audit.

## What this means for the project

- For a contract-masked agent, the KV question changes from "how do we repair the cache
  after the list changes" to "keep the prompt stable and enforce at decode time". Every
  compositional method tested costs more than STABLE per decision and loses fidelity.
  Over an episode, only PC_TH (the worst on fidelity) is cheaper.
- Hiding tools is not free *behaviorally* for a 4B model. Hiding them from the prompt
  removed workflow information the model needed. This argues for ACORN's `phase` /
  `hint` granularity, or a decode-time mask, over prompt-level step masking with small
  models. That is a hypothesis for a later experiment, the [tool-count scaling study](../tool_count_scaling/README.md):
  STABLE here mixes the cache effect with the information effect.
- Teacher-forced per-decision replay (the usual CacheBlend/EPIC evaluation style) badly
  overstates how safe reuse is for agents. The closed loop is the test that matters.

## Limits (read before citing)

- One model (Qwen3-4B), fp32, greedy, 60 episodes. Wide CIs. This is not a claim about
  SOP-Bench accuracy.
- Costs are token-equivalents of prefill compute, not latency. The engine is an
  unoptimized HF-eager forward on MPS, so wall-clock is not meaningful. Phase C wall time
  was about 2,200–2,400 s per mode.
- Phase B staleness is one step from an exact cache (the best case for reuse). Phase C
  chains it.
- CacheBlend is the single-shot variant: selection after layer 0 by K+V deviation, at 15%.
  The paper's progressive per-layer selection was not implemented.
- `D_t` (new turns, including the previous assistant output) is always recomputed fresh.
- STABLE uses a tool-*name* mask only. Arguments are checked by ACORN, not masked.
- The post-hoc metrics (valid-call rate, clean subset, list-change split) were added
  after seeing Phase B. The pre-registered metric is reported unchanged.
- EPIC16_H was not run closed-loop (time). EPIC128_H was not in the Phase C plan.

## Gates (all passed, `results/gates.json`)

- **G1:** custom forward vs HF ≤1e-4 max abs logit difference, identical greedy text.
- **G2:** RoPE re-rotation ≤3.5e-4.
- **G3:** all 15 exact-composition checks reproduce FULL. Same-list PC/EPIC/CB, plus
  CB-100% and EPIC-k=|H| on a changed list.
- **G4:** 269/269 decisions aligned, 0 excluded.

Phase B FULL replay equals Phase A on 269/269 decisions.

## Files

```
REQUEST.md  PROGRESS.md  README.md  reproduce.sh  environment.json  requirements.lock
scripts/common.py      paths, model loading, rendering, segment/token bounds, parsing
scripts/engine.py      explicit-cache Qwen3 forward, RoPE re-rotation, CacheBlend selector, name mask
scripts/compose.py     S|T|H|D layout, alignment, per-tool modules, composition + repair
scripts/collect.py     Phase A: ACORN episodes with the Qwen adapter
scripts/gates.py       G1–G3
scripts/evaluate.py    Phase B replay
scripts/closedloop.py  Phase C
scripts/analysis.py    tables → results/summary.json
tests/test_kv2.py      7 tokenizer-level tests
results/               phaseA_episodes.jsonl, gates.json, phaseB_decisions.jsonl,
                       phaseC_{STABLE,PC_H,CB15_H}.jsonl, logs, summary.json
vendor/                ACORN 416bf99, ContrAgent e517b35 (git clones, unmodified; not in this copy)
.runtime               venv, HF cache, SOP-Bench packs (not in this copy)
```

Reproduce: `./reproduce.sh setup|test|phaseA|gates|phaseB|phaseC|analyze`. Phase B takes about
3.6 h and Phase C about 40 min per mode on the M5 Max.
