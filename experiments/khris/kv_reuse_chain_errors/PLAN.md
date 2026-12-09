# KV3 plan

Spec: `REQUEST.md`. Each step lists what it produces and how it is checked.

1. **Setup (done, no inference).** Folder, runtime (APFS-cloned HF cache, KV2 venv +
   SOP-Bench via symlinks), fresh vendor clones at the pinned commits, KV2 script copies
   plus the §7 changes. Unit tests: 7 copied from KV2 + 10 new (tiny random Qwen3 on CPU:
   composition never reads stale slots ≥ `prev.n`, chained `cb_all` equals FULL, chained
   `none` does not, `track` contents and no-op, `list_changes`, `MODES`, vendor imports).
   A mutation check confirmed the poison test catches a read inside the prompt range.
2. **Gates, in order, stopping on the first failure** (`./reproduce.sh gates`):
   G1 copied `gates.py` vs KV2 `gates.json` → G4 OWN-CHAIN PC_H on 5 episodes vs KV2
   Phase C → G3 OWN-EXACT `cb_all` on 10 episodes vs Phase A → G2 TF-CHAIN `--max-i 1`
   vs KV2 Phase B. Output: `results/gates_kv3.json`.
3. **Main runs** (`./reproduce.sh main`, background, sequential, resumable):
   TF-CHAIN (3 methods, all 269 decisions) → OWN-EXACT PC_H, CB15_H, EPIC128_H →
   OWN-CHAIN EPIC128_H. The G2 rows are the i = 1 part of `tfchain.jsonl`, and the main
   run resumes from them.
4. **Analysis** (`scripts/analysis.py` → `results/summary.json`): every §3 metric, the
   attribution with paired bootstrap CIs, the decision rule applied mechanically, and
   "n/a (n=0)" for empty cells.
5. **Write-up:** README (results first, 2×2 per method, attribution, depth curve, Limits),
   PROGRESS, checksums, completion, and the project-root AGENTS.md row and focus.
