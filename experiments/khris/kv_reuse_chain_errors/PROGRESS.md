# KV3 progress (spec: REQUEST.md, plan: PLAN.md)

2026-10-27: Folder created. REQUEST.md (pre-registration) written before any inference.
Runtime: `.runtime` -> `~/ucb-capstone-runtime/KV3_staleness_vs_propagation/.runtime`
(`hf` = APFS clone of KV2's HF cache; `venv` and `sopbench` = symlinks into KV2's runtime,
used read-only). The KV2 venv has editable installs that point at KV2's vendor/.
`common.check_vendor()` (called by `closedloop.py`, and a unit test) guarantees that
acorn, benchmarks and contragent import from KV3's own vendor clones (ACORN 416bf99,
ContrAgent e517b35, unmodified). Unit tests: 17 pass. A mutation check confirms the
stale-slot poison test is sensitive.

Pipeline launched in the background: `./reproduce.sh gates && ./reproduce.sh main`,
logged to `results/pipeline.log` (`scripts/run_pipeline.sh`). Gates stop the chain on the first failure (G1 → G4 → G3
→ G2). Per-step logs: `results/g{1,2,3,4}.log`, `results/tfchain.log`,
`results/ownexact_<m>.log`, `results/ownchain_EPIC128_H.log`. Every runner resumes
(skips finished episodes/decisions). To resume after an interruption, rerun the same
command. Do not start a second model process while one is running.

2026-10-27 (afternoon): ALL GATES PASSED (`results/gates_kv3.json`).
- G1: the copied `gates.py` output is identical to KV2's `gates.json`.
- G4: OWN-CHAIN PC_H reproduces KV2 Phase C exactly on 5 episodes (text, `used`, outcome).
- G3: OWN-EXACT `cb_all` reproduces the Phase A trajectories and outcomes on 10 episodes
  (2 per domain, 2–8 calls each). No near-tie flips.
- G2: TF-CHAIN i = 1 equals KV2 Phase B text on 59/59 decision-1 rows for every method.

Main runs started automatically after the gates (same pipeline, `results/pipeline.log`).
TF-CHAIN first (pid shown by `pgrep -fl tfchain.py`), then OWN-EXACT ×3, then OWN-CHAIN
EPIC128_H. Resume with `./reproduce.sh main` if interrupted.

2026-10-27 17:10: MAIN DONE (`results/pipeline.log`, main runs ≈ 3 h 45 min).
`tfchain.jsonl` has 807 rows (269 × 3, no duplicates, 0 fallbacks). `ownexact_{PC_H,CB15_H,EPIC128_H}.jsonl`
and `ownchain_EPIC128_H.jsonl` have 60 episodes each, with no errors.
Ran `scripts/analysis.py` → `summary.json`, `tables.md`. Pre-registered decision:
"other: report as observed, claim neither" for every method and pooled. Δ_comp > 0
(pooled +0.161 [+0.078, +0.250]), Δ_prop ∋ 0 (pooled −0.022 [−0.111, +0.056]); but the
TF-CHAIN − TF-EXACT clean CI contains 0. Then wrote **post-hoc** `scripts/posthoc.py`
→ `posthoc.json`, `posthoc.md` (paired depth check, non-clean decisions, by domain,
trajectory identity, failure modes). Wrote README, checksums.json, completion.json.
18 unit tests pass. EXPERIMENT COMPLETE.
