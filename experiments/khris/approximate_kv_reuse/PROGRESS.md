# KV2 progress (spec: REQUEST.md)

2026-10-26: Created the folder. Vendored ACORN `416bf99` and ContrAgent `e517b35`
(unmodified; ACORN gets a `benchmarks/amazon_sopbench/data` symlink to the packs). The
runtime is outside iCloud at `~/ucb-capstone-runtime/KV2_acorn_kv_reuse/.runtime`: the
venv, the HF cache (an APFS clone of KV1's Qwen3-4B cache, same revision) and the
SOP-Bench packs from HF. ACORN's suite on the HF packs: 124 pass, 9 fail, all in
email_intent, know_your_business, video_annotation and video_classification. Those
domains are excluded (REQUEST §2).

Engine smoke test: the custom forward matches HF logits (max abs 1.2e-4, fp32) and HF
greedy text. A bf16 debug pass over one customer_service episode exercised every
composition path without errors. That bf16 output is not evidence. Unit tests: 7 pass.

Phase A launched in the background (`scripts/collect.py --rows 12`, log
`results/phaseA.log`, output `results/phaseA_episodes.jsonl`, resumable by key).
Aircraft rows fail on task success (the model skips steps or invents a submit tool) but
produce valid decision points.

Next: wait for Phase A to finish, then run the gates (`scripts/gates.py`, fp32; stop if
any fails), Phase B (`scripts/evaluate.py`, resumable), Phase C (`scripts/closedloop.py`)
and analysis/report. Do not start a second model process while one is running: two fp32
copies plus KV exceed a comfortable share of 48 GB.

2026-10-26 (later): Phase A COMPLETE: 60 episodes, 0 errors, task success 47/60
(aircraft 1/12, content_flagging 12/12, customer_service 10/12, patient_intake 12/12,
warehouse 12/12), 329 model calls, 269 later decisions (199 after a list change).
Gates G1–G3 PASSED in fp32 (`results/gates.json`): engine vs HF ≤1e-4 logit diff with
identical text; RoPE re-rotation ≤3.5e-4; all 15 exact-composition checks reproduce FULL.
Added `no_grad` to `Engine.logits`/`compose` (no math change). Phase B launched in the
background: `scripts/evaluate.py`, log `results/phaseB.log`, resumable by
(domain, key, i).

2026-10-26 (evening): Phase B COMPLETE (12,862 s): 269/269 decisions aligned (G4: 0
exclusions), FULL replay equals Phase A on 269/269. Primary metric (call match vs FULL,
all decisions): STABLE 60.6%, SHUF 83.8% (n=68), PC_H 80.3%, EPIC16_H 84.8%, EPIC128_H
87.4%, CB15_H 83.3%, PC_TH 72.5%, EPIC16_TH 79.2%, CB15_TH 77.0%. FULL itself makes no
call on 56 and an inadmissible call on 14 decisions, so I added POST-HOC metrics to
`analysis.py` (valid-call rate; match on the 186 decisions where FULL is valid, split by
list change). On that subset every H-scope method is exact when the list did not change
(36/36) and all their errors follow a list change; STABLE has the highest valid-call rate
(95.5%) but matches FULL on 81%. Cost per decision (token-equivalents): FULL 1988, PREFIX
709, STABLE 149, PC_H 454, CB15_H 553, EPIC128_H 582, PC_TH 149. `results/summary.json`.

Phase C launched (background, sequential STABLE → PC_H → CB15_H, logs
`results/phaseC_<mode>.log`, ~48 s/episode, resumable by (domain, key)).

2026-10-27: Phase C COMPLETE (3 × 60 episodes, 0 errors). Task success: STABLE 60/60,
PC_H 33/60, CB15_H 39/60 (reference Phase A 47/60). Reuse fails in the closed loop because
staleness compounds through chained composed caches. One malformed or off-list call
leads to ACORN feedback loops (valid calls after the first: 49.5% / 56.6% vs reference
69.1%). STABLE's gain is an information effect (the full inventory is visible), not a
cache effect. ACORN blocked 76 of its proposals. README.md written (results first),
`analysis.py` extended with a Phase C section, checksums.json + completion.json written.
EXPERIMENT COMPLETE.
