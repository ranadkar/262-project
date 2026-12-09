# Chained-reuse error study: why history reuse collapses in the closed loop

Names that remain in data files and records (experiment IDs, arm labels, file names) are explained in [`../README.md`](../README.md).

**In short.** This study asked why approximate reuse of the history's KV cache, which looked safe one decision at a time in the [approximate KV reuse study](../approximate_kv_reuse/README.md), lost many episodes in the closed loop: is it following one's own slightly different history, or compounding through a cache that is itself composed? It crossed reference against own history with an exact one-step-stale against a chained cache for three reuse methods, on the same 60 Amazon SOP-Bench episodes with Qwen3-4B-Instruct-2507 in float32 on an Apple M5 Max (MPS). With its own history and an exact one-step-stale cache the agent matched the reference (47, 47 and 51 of 60 against 47/60), while chaining the composed cache lost 7–14 episodes (pooled +0.16 [+0.08, +0.25]); the pre-registered rule still returned "other, claim neither" because teacher-forced replay barely showed the chain penalty.

This is a compact copy of the original experiment folder; [IMPORT_NOTES.md](IMPORT_NOTES.md) lists what was left out and how files were changed.

Attribution: the saved traces quote Amazon SOP-Bench material (Hugging Face dataset `amazon/sop-bench`); they retain the upstream attribution and CC BY-NC 4.0 terms.

Note added on import: a later fast-forward ablation (not in this repository) found that under ACORN's default `acorn` condition, used here, the final `submit_result` call is filled by a hand-written binder in the benchmark adapter rather than written by the model. "Task success" in this study therefore means reaching the report step with all contracts met.

## Terms used below

- **Methods** (from the [approximate KV reuse study](../approximate_kv_reuse/README.md); suffix `_H` means only the history's cache is reused): **PC_H**, Prompt Cache style reuse without repair; **CB15_H**, CacheBlend repair recomputing 15% of the reused tokens; **EPIC128_H**, EPIC repair recomputing the first 128 tokens of each reused module. **FULL** is a fresh prefill of the whole prompt.
- **Cells of the 2×2.** History: **TF** (teacher-forced: the earlier trajectory is fixed to the reference run, so only one decision is replayed) or **OWN** (the agent follows its own outputs in the closed loop). Cache: **EXACT** (the reused history cache is exact up to one step old) or **CHAIN** (the reused cache was itself composed at the previous step, so errors can carry forward).
- **Δ_prop** = reference − OWN-EXACT (cost of following one's own history); **Δ_comp** = OWN-EXACT − OWN-CHAIN (cost of compounding). Hypothesis **H-comp** says compounding, not propagation, explains the collapse.
- **Phase A / B / C** refer to the reference episodes, the per-decision replay and the closed-loop runs of the [approximate KV reuse study](../approximate_kv_reuse/README.md).
- **P1–P5** number the post-hoc analyses in `results/posthoc.md` (added after the pre-registered analysis).
- ACORN with `mask_granularity=step` is the agent loop: its contracts are checked by a lazy formula-progression monitor, and it shows only the tools admissible at each step and verifies every call.

Spec and pre-registration: `REQUEST.md` (written before any inference). Plan: `PLAN.md`.
Run log: `PROGRESS.md`. Numbers below come from `results/summary.json` / `results/tables.md`
(pre-registered analysis) and `results/posthoc.json` / `results/posthoc.md` (**post-hoc**,
labelled as such wherever used).

## Bottom line

- **The pre-registered decision rule returns "other: report as observed, claim neither"**
  for all three methods and for the pooled attribution. Δ_comp is positive with a CI above 0
  everywhere, and Δ_prop's CI contains 0 everywhere. However, the third H-comp condition
  (TF-CHAIN below TF-EXACT on clean replay, CI entirely < 0) fails: pooled −0.016
  [−0.040, +0.007].
- **What was measured:** with the model's *own* history and an exact one-step-stale cache
  (OWN-EXACT), task success equals or beats the reference: 47, 47, 51 of 60 vs 47/60.
  Letting the composed cache **chain** across steps (OWN-CHAIN) loses 7–14 episodes
  relative to OWN-EXACT. Pooled Δ_comp is +0.161 [+0.078, +0.250]. Pooled Δ_prop is
  −0.022 [−0.111, +0.056].
- So in the closed loop, the collapse seen in the approximate KV reuse study is **associated with compounding through the
  chained cache, not with following one's own (slightly different) history**. Replay
  barely registers the same compounding, so it should not be the only test.
- **n = 60 cannot rule out a propagation effect of up to about +6 to +10 points** (upper
  CI bounds). Δ_prop ≈ 0 is also a net of opposite domain effects (see Limits).

## 2×2 per method

Task success over 60 episodes, Wilson 95% CI. Clean call match is replay against FULL on
the 186 decisions where FULL made a valid call (cluster-bootstrap CI over episodes). Cost is
in token-equivalents (token × layers / 36). Reference (Phase A of the approximate KV reuse study, FULL prefill every
step): **47/60 = 0.783 [0.664, 0.869]**, 10,829 token-eq per episode.

| Method | Cell | Task success | Clean call match | Degenerate share (all decisions) | Cost |
|---|---|---|---|---|---|
| PC_H | TF-EXACT | — (replay) | 158/186 = 0.849 [0.814, 0.884] | 26/269 = 0.097 | 454 / decision |
| PC_H | TF-CHAIN | — (replay) | 153/186 = 0.823 [0.776, 0.866] | 34/269 = 0.126 | 454 / decision |
| PC_H | OWN-EXACT | 47/60 = 0.783 [0.664, 0.869] | — | own: 0.456 | 4,477 / episode (+11,347 harness) |
| PC_H | OWN-CHAIN | 33/60 = 0.550 [0.425, 0.669] | — | own: 0.505 | 4,338 / episode |
| CB15_H | TF-EXACT | — (replay) | 158/186 = 0.849 [0.816, 0.884] | 27/269 = 0.100 | 553 / decision |
| CB15_H | TF-CHAIN | — (replay) | 157/186 = 0.844 [0.794, 0.893] | 32/269 = 0.119 | 553 / decision |
| CB15_H | OWN-EXACT | 47/60 = 0.783 [0.664, 0.869] | — | own: 0.416 | 4,879 / episode (+10,650 harness) |
| CB15_H | OWN-CHAIN | 39/60 = 0.650 [0.524, 0.758] | — | own: 0.434 | 4,807 / episode |
| EPIC128_H | TF-EXACT | — (replay) | 168/186 = 0.903 [0.866, 0.937] | 15/269 = 0.056 | 582 / decision |
| EPIC128_H | TF-CHAIN | — (replay) | 165/186 = 0.887 [0.844, 0.927] | 20/269 = 0.074 | 582 / decision |
| EPIC128_H | OWN-EXACT | 51/60 = 0.850 [0.739, 0.919] | — | own: 0.332 | 4,707 / episode (+9,759 harness) |
| EPIC128_H | OWN-CHAIN | 44/60 = 0.733 [0.610, 0.829] | — | own: 0.351 | 4,572 / episode |

- **"Own" degenerate** is the share of decisions after the first with no valid admissible
  call. It includes legitimate final-answer turns, so it is not an error rate (reference:
  0.309).
- **Degenerate share of mismatches** (`tables.md`): almost all clean-subset mismatches are
  degenerate in every TF cell, e.g. PC_H TF-CHAIN 31/33.
- **McNemar vs reference (T→F / F→T):**
  - PC_H: OWN-EXACT p = 1.0 (5/5); OWN-CHAIN p = 0.0001 (14/0).
  - CB15_H: OWN-EXACT p = 1.0 (5/5); OWN-CHAIN p = 0.022 (9/1).
  - EPIC128_H: OWN-EXACT p = 0.22 (1/5); OWN-CHAIN p = 0.45 (5/2).
- OWN-CHAIN PC_H and CB15_H are Phase C of the approximate KV reuse study, reused read-only;
  G4 re-ran 5 episodes and matched exactly. OWN-CHAIN EPIC128_H is new. TF-EXACT is that
  study's Phase B.
- **OWN-EXACT is a diagnostic, not a deployable method.** Its nominal cost is the method's
  own; the exact refresh of the previous prompt (the "harness" column) is about as
  expensive as FULL. TF-CHAIN costs the same per decision as TF-EXACT.
- No TF-CHAIN alignment failures: 0 fallbacks in 807 rows. No OWN-cell fallbacks or errors.
  `proc_clean` is 60/60 in every cell (ACORN verified every executed call).

## Attribution (pre-registered; paired bootstrap over the 60 episodes)

| Method | Δ_prop = ref − OWN-EXACT | Δ_comp = OWN-EXACT − OWN-CHAIN | TF-CHAIN − TF-EXACT (clean) | Decision |
|---|---|---|---|---|
| PC_H | +0.000 [−0.100, +0.100] | +0.233 [+0.117, +0.350] | −0.027 [−0.058, +0.005] | other |
| CB15_H | +0.000 [−0.100, +0.100] | +0.133 [+0.033, +0.233] | −0.005 [−0.041, +0.029] | other |
| EPIC128_H | −0.067 [−0.150, +0.000] | +0.117 [+0.017, +0.217] | −0.016 [−0.040, +0.005] | other |
| **pooled** | −0.022 [−0.111, +0.056] | **+0.161 [+0.078, +0.250]** | −0.016 [−0.040, +0.007] | other |

Read literally: the closed-loop leg of H-comp holds (Δ_comp > 0, Δ_prop ∋ 0), and its replay
leg does not. Neither hypothesis is claimed.

**Failure modes (post-hoc P5, pooled over 3 methods, 180 episodes per cell):**

| Failure | OWN-EXACT | OWN-CHAIN |
|---|---|---|
| Never submit | 25 | 35 |
| Submit a wrong answer | 10 | 29 |

Compounding mainly adds *wrong submissions*: the agent finishes the procedure with wrong
content. It adds fewer *stuck* episodes. Blocked-call counts are about the same with and
without chaining (PC_H 19 vs 19, CB15_H 10 vs 9, EPIC128_H 3 vs 5).

## Staleness-depth curve (TF-CHAIN, clean call match)

Depth is the number of tool-list changes since the oldest reused history token was last
fully computed (REQUEST.md §3).

| Method | depth 1 | depth 2 | depth 3 | depth ≥4 | depth≥2 − depth≤1 (pre-reg) |
|---|---|---|---|---|---|
| PC_H | 54/59 = 0.915 | 35/46 = 0.761 | 26/32 = 0.812 | 38/49 = 0.776 | −0.136 [−0.221, −0.041] |
| CB15_H | 54/59 = 0.915 | 35/46 = 0.761 | 26/32 = 0.812 | 42/49 = 0.857 | −0.104 [−0.190, −0.011] |
| EPIC128_H | 54/59 = 0.915 | 37/46 = 0.804 | 29/32 = 0.906 | 45/49 = 0.918 | −0.041 [−0.130, +0.058] |

Depth 0 is n/a (n=0) for TF-CHAIN: every chained decision has at least one list change.

- **Pre-registered result:** the depth criterion is met for PC_H and CB15_H, but not for
  EPIC128_H.
- **Post-hoc caveat (P1):** depth ≥ 2 only occurs at i ≥ 2, where TF-EXACT is also lower
  (see the step table in `tables.md`). So the contrast mixes staleness with decision
  difficulty. Paired on the *same* decisions, TF-CHAIN − TF-EXACT is:
  - depth ≤ 1: exactly 0 for all methods.
  - depth ≥ 2: −0.039 [−0.086, +0.007] (PC_H), −0.008 [−0.060, +0.042] (CB15_H),
    −0.024 [−0.058, +0.008] (EPIC128_H).
- The **curve is not monotone**, and most of the pre-registered depth effect is decision
  difficulty, not staleness.

**Post-hoc P2:** the chain penalty is clearer on *all* decisions (pooled −0.030
[−0.055, −0.004]) than on clean ones. It is concentrated in the 83 non-clean decisions,
where FULL makes no valid call (mostly final-answer turns): EPIC128_H −0.096
[−0.161, −0.031]. Those turns are excluded from the pre-registered clean metric. This fits
the shift toward wrong submissions, but it is post-hoc and was not tested as a hypothesis.

## Limits

- **n = 60 episodes, 12 per domain.** The Δ CIs are ±0.08 to 0.12 wide. A propagation
  effect of a few points cannot be excluded.
- **Δ_prop ≈ 0 is a net of opposite domain effects (post-hoc P3):**
  - On aircraft_inspection (reference 1/12), OWN-EXACT reaches 5/12 under every method.
  - Elsewhere it loses a little, e.g. PC_H content_flagging 9/12 vs 12/12.
  - Without aircraft, pooled Δ_prop is +0.056 [−0.007, +0.118] and Δ_comp is +0.118
    [+0.035, +0.208].
  - The aircraft gain is unexplained; the reference often stops because the submit tool is
    not in the step-masked list.
- **Trajectories diverge early (post-hoc P4).** OWN-EXACT reproduces the reference token
  for token in only 11, 17 and 24 of 60 episodes (PC_H, CB15_H, EPIC128_H), so "own
  history" really differs. As a sanity check, OWN-CHAIN never diverges from OWN-EXACT
  before step 2, because both are identical at step 1 by construction.
- **Single model and benchmark** (Qwen3-4B fp32, 5 SOP-Bench domains, ACORN step masking);
  greedy decoding. One run per cell, with no seed variance beyond what greedy decoding
  removes.
- **Replay ≠ task evaluation.** The TF cells test call agreement with FULL under the
  reference history, not task success.
- **Cost is token-equivalents, not latency.** Wall-clock (`wall_s`, `t_prefill`) comes from
  an eager, layer-by-layer research engine on MPS.
- The **staleness-depth definition** ignores CacheBlend's layer-0-only recompute and
  excludes the system prompt S (REQUEST.md §3).

## Follow-ups (out of scope here)

- **Periodic refresh** (exact recompute every k steps or on depth ≥ d). OWN-EXACT suggests
  that bounding chain depth recovers success, but its cost was not measured.
- The **STABLE information-vs-cache effect** from the approximate KV reuse study (stable list +
  decode mask, 60/60); the [tool-count scaling study](../tool_count_scaling/README.md) took it up.
- **ACORN `mask_granularity` = phase / hint**; **other models**.
- The **aircraft_inspection** OWN-EXACT gain.

## Reproduce

```sh
./reproduce.sh test      # 18 unit tests (tiny random Qwen3 on CPU)
./reproduce.sh gates     # G1 → G4 → G3 → G2, stops on first failure
./reproduce.sh main      # TF-CHAIN, OWN-EXACT ×3, OWN-CHAIN EPIC128_H (≈3 h 45 min on M5 Max)
./reproduce.sh analyze   # summary.json, tables.md, then post-hoc posthoc.json/md
```

- **Gates:** all passed (`results/gates_kv3.json`), with identical numbers or texts.
  - G1: gates G1–G3 of the approximate KV reuse study.
  - G2: TF-CHAIN i = 1 vs Phase B, 59/59 per method.
  - G3: OWN-EXACT `cb_all` vs Phase A, 10 episodes.
  - G4: PC_H vs Phase C, 5 episodes.
- **Inputs:** results of the approximate KV reuse study (read-only).
- **Pins:**
  - Model Qwen/Qwen3-4B-Instruct-2507 @ cdbee75f.
  - ACORN 416bf99 and ContrAgent e517b35, cloned unmodified into `vendor/` (not in this copy).
- **Runtime:** reused from the approximate KV reuse study (see `environment.json`; not in this copy).
- **Data:** SOP-Bench (CC BY-NC) was symlinked; the benchmark files are not in this copy, only the traces that quote them.
