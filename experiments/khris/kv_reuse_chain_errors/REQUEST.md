# KV3: Why does history-KV reuse collapse in the closed loop?

Pre-registration. Written 2026-10-27, **before any KV3 inference**. The task brief came
from the user. Choices the brief left open are marked **[call]** (the assistant's).
Anything added after results are seen will be labelled *post-hoc*.

## 1. Question

KV2 (`../KV2_acorn_kv_reuse/README.md`) found that reusing the stale history KV after an
ACORN step-mask change looks nearly harmless in teacher-forced replay (Phase B: 85–90%
clean call match vs FULL). In the closed loop it collapses (Phase C: task success PC_H
33/60, CB15_H 39/60, reference 47/60). Phase B and Phase C differ in two ways at once:

1. **History source.** Teacher-forced (the reference trajectory) vs the model's own outputs
   plus the real ACORN feedback those outputs trigger.
2. **Stale-cache source.** An exact FULL cache of prompt t-1 (one step stale) vs the
   previous *composed* cache (chained: a reused token is never recomputed after its first
   step unless a repair selects it).

KV3 separates the two with a 2×2 design: **error propagation** (one-step staleness is
enough; its degenerate outputs snowball through ACORN feedback) vs **cache compounding**
(staleness accumulates along the chain).

## 2. Design

| Cell | History | Stale cache passed to `compose()` | Source |
|---|---|---|---|
| TF-EXACT | teacher-forced (Phase A reference) | exact FULL cache of prompt t-1 | KV2 `phaseB_decisions.jsonl` (read-only, not rerun) |
| TF-CHAIN | teacher-forced | composed cache of prompt t-1 along the reference trajectory | **new** (`scripts/tfchain.py`) |
| OWN-EXACT | own (closed loop) | exact FULL prefill of the model's *own* prompt t-1, recomputed every step | **new** (`scripts/closedloop.py --stale exact`) |
| OWN-CHAIN | own (closed loop) | previous composed cache (as KV2 Phase C) | KV2 `phaseC_PC_H.jsonl`, `phaseC_CB15_H.jsonl` (read-only); **EPIC128_H new** |

Methods (same definitions and code paths as KV2, `scope="H"`): `PC_H` (repair `none`),
`CB15_H` (`cb:0.15`), `EPIC128_H` (`epic:128`). FULL is the reference.
Reference for OWN cells: KV2 Phase A (`phaseA_episodes.jsonl`, 47/60).

New runs: TF-CHAIN × 3 methods, OWN-EXACT × 3 methods, OWN-CHAIN × EPIC128_H. Cells
are reused from KV2 only where the brief says so.

### Fixed setup (identical to KV2)

Qwen/Qwen3-4B-Instruct-2507 @ `cdbee75f17c01a7cc42f958dc650907174af0554`, float32, MPS,
eager attention, greedy, `max_new_tokens=256`. ACORN `416bf99`, condition `acorn`,
`mask_granularity=step`. ContrAgent `e517b35`. Both are fresh local clones of KV2's vendor
copies, unmodified. Episodes: the same 60 (aircraft_inspection, content_flagging,
customer_service, patient_intake, warehouse_package_inspection × first 12 labeled rows).
Runtime: KV2's venv and SOP-Bench packs, used read-only through symlinks. The HF cache is
an APFS clone, so nothing writes into KV2's runtime **[call]**. KV2's scripts are copied
into `scripts/`. The only changes are listed in §7.

### Cell details

- **TF-CHAIN.** For each Phase A episode, decision 0 is a FULL prefill. For decision
  i ≥ 1: build the layout of reference prompt i, align it with reference prompt i-1, and
  `compose()` from the *composed* cache of prompt i-1. For i = 1 that is decision 0's FULL
  cache. Greedy decode, then compare with FULL's output for decision i (KV2 Phase B
  `conds.FULL`, which equals Phase A on 269/269). `compose` reads stale K/V only from
  slots `[0, prev.n)`. Generated tokens sitting beyond `prev.n` are never reused (a unit
  test checks this). If alignment fails, the decision falls back to FULL, the chain
  restarts there, and the fallback is counted **[call]**.
- **OWN-EXACT.** KV2's closed loop, except that before each `compose()` the stale cache
  is replaced by `E.prefill_full(prev_layout.ids)`. The method's cost is its nominal
  `compose` cost (`token_layers / 36`, as in KV2). The extra harness prefill (`prev.n`
  token-equivalents per reuse call) is logged separately and never added to the method
  cost.
- **OWN-CHAIN EPIC128_H.** KV2 `closedloop.py` with `EPIC128_H = ("H", "epic:128")`
  added to `MODES`.

## 3. Metrics (all pre-registered)

Categories, as in KV2's `analysis.category`, relative to FULL: `match`,
`same_name_diff_args`, `diff_admissible_name` (benign), and **degenerate** = `no_call`,
`inadmissible_name`, `parse_error`. "Clean" decisions are those where FULL's own output
is a valid admissible call (186 of 269 in KV2).

**Per decision (TF cells: TF-EXACT from KV2, TF-CHAIN new), per method:**

1. Call match vs FULL, on all 269 decisions and on the clean subset.
2. **Degenerate share (primary):** (a) degenerate decisions / all decisions; (b) degenerate
   / mismatches; (c) the same two on the clean subset.
3. TF-CHAIN − TF-EXACT clean-match difference, paired by decision, with a cluster
   bootstrap by episode.
4. TF-CHAIN match (clean subset) by **staleness depth** and by step index i.
   - *Staleness depth* of decision i = the number of list changes j ∈ (c, i], where
     c = the step at which the oldest reused H token was last fully computed (all 36
     layers), and a list change at j means the admissible names differ between j-1 and j.
   - S tokens are excluded: their KV depends only on S and is exact.
   - Tokens recomputed by a repair count as computed at i (EPIC's first 128 H tokens;
     CacheBlend's selected rows). CacheBlend's layer-0-only pass over all of H does not
     count as a recompute **[call]**.
   - In TF-EXACT, depth is 0 or 1 by construction.
   - Bins: depth {0, 1, 2, 3, ≥4}; step {1, 2, 3, 4, ≥5} **[call]**.

**Per episode (OWN cells and reference):**

5. Task success (ACORN's grader) with a Wilson 95% CI. Paired against the reference on the
   same rows: A→C transition counts and the exact two-sided McNemar p.
6. Valid-call rate after the first call. Its complement is the **own degenerate rate**: no
   call, a parse error, or a call naming a tool outside the admissible list.
7. ACORN blocked proposals, model calls per episode, episodes that never submit vs submit a
   wrong answer, `proc_clean` audit count.
8. Cost per episode in token-equivalents (token × layers / 36). OWN-EXACT's harness prefill
   is reported separately.

**Uncertainty.** Cluster (paired) bootstrap over episodes, 5,000 resamples, seed
20261026, 95% percentile intervals. Wilson intervals for raw proportions. Empty cells are
reported as "n/a (n=0)", never as 0.

## 4. Hypotheses and decision rule

- **H-prop:** one-step staleness plus error propagation is enough to cause the collapse.
  Predicts OWN-EXACT ≈ OWN-CHAIN, both well below the reference.
- **H-comp:** compounding is the main cause. Predicts OWN-EXACT ≈ reference, and TF-CHAIN
  match well below TF-EXACT, falling with staleness depth.

Attribution per method m, on the same 60 rows (success rates):
Δ_prop(m) = ref − OWN-EXACT(m), Δ_comp(m) = OWN-EXACT(m) − OWN-CHAIN(m), with paired
bootstrap CIs.
- **Primary:** the pooled attribution, i.e. the mean of Δ over the three methods,
  bootstrapped by resampling episodes jointly across methods **[call]**.
- **Secondary:** per method.

Decision rule (applied to the pooled CIs, and reported per method):

| Outcome | Condition |
|---|---|
| H-prop supported | Δ_prop CI lower bound > 0 **and** Δ_comp CI contains 0 |
| H-comp supported | Δ_comp CI lower bound > 0 **and** Δ_prop CI contains 0 **and** the TF-CHAIN − TF-EXACT clean-match difference CI is entirely < 0 |
| Both contribute | both Δ CIs entirely > 0 |
| Cannot separate | neither Δ CI excludes 0. State plainly that n = 60 is too small |
| Anything else | e.g. a CI entirely < 0. Report as observed and claim neither hypothesis |

Supporting check for H-comp: "falls with depth" may be claimed only if the TF-CHAIN
clean-match rate at depth ≥ 2 minus the rate at depth ≤ 1 has a cluster-bootstrap CI
entirely < 0.

## 5. Gates (stop and report if any fails)

- **G1:** the copied `gates.py` reproduces KV2's G1–G3 (`../KV2_acorn_kv_reuse/results/gates.json`)
  with identical numbers (every value equal) and `pass = true`.
- **G2:** TF-CHAIN at i = 1 produces the same text as KV2 Phase B on every decision-1 row,
  for each of the three methods (the chain has length one there).
- **G3:** OWN-EXACT with repair `cb_all` (exact composition) reproduces the Phase A
  trajectories (every decision's text) and task outcomes on 10 episodes: the first 2 rows
  of each domain. Known risk: KV2's G3 composition matched FULL's text but not bit for bit
  (max |Δlogit| 7.9e-5), so a greedy near-tie could flip. Any flip fails the gate.
- **G4:** the copied closed-loop harness reproduces KV2 exactly. Rerun OWN-CHAIN PC_H on 5
  episodes (the first row of each domain): every decision text, `used` flag and task
  outcome must equal KV2 `phaseC_PC_H.jsonl`.

Run order: unit tests → G1 → G4 → G3 → G2 (TF-CHAIN `--max-i 1`) → main runs.

## 6. Run plan and budget

Sequential, one model process at a time (48 GB). Estimates from KV2: about 40 min per
closed-loop mode; TF-CHAIN about 3 generations × 269 decisions ≈ 1–1.5 h. Total ≈ 5 h.
Every runner is resumable (episodes or decisions already in the output are skipped).

## 7. Code changes vs KV2 (the copies only)

- `common.py`: `KV2_RESULTS` pointer and a `check_vendor()` import guard.
- `compose.py`: an optional `track` list argument that records which reused slots a repair
  recomputed (for staleness depth). Default `None` leaves behaviour unchanged.
- `closedloop.py`: `EPIC128_H` and `EXACT_H` (`cb_all`, gate G3 only) in `MODES`; a
  `--stale chain|exact` flag; a `--rows` per-domain limit (already present); harness-cost
  logging.
- New: `tfchain.py`, `gates_kv3.py` (G2–G4 checks), `analysis.py` (KV3 tables).
- `engine.py`, `collect.py`, `gates.py`: unchanged copies.

## 8. Non-goals / follow-ups (not run here)

Information vs cache effect of STABLE; ACORN `phase` / `hint` granularity; other models;
periodic-refresh policies (e.g. a full recompute every k steps or on degenerate output).
No latency claims: HF eager on MPS, fp32.
