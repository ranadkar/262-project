# RV2 progress log

## 2026-12-07
- Folder and runtime created (`.runtime` → `~/ucb-capstone-runtime/RV2_cost_accounting/.runtime`;
  venv → KV2's venv; `tokenizer_4b/` copied from KV4's HF cache snapshot cdbee75f, tokenizer.json
  sha256 aeb13307…2dae4). Nothing written to any source folder or source runtime (checked:
  no file in KV4's runtime HF cache newer than 2026-12-07).
- Read the loop code of KV4 (closedloop.py, collect.py, engine.py, vendored ACORN loop.py), KV6
  (loop.py, run_cell.py, decoding.py, arms.py), KV7 (kv7loop.py, run_cell7.py), KV8 (kv8loop.py,
  run_cell8.py). engine.py is byte-identical in KV4, KV6, KV7, KV8; loop.py identical in KV6–KV8.
- Pre-check for Figure C (before REQUEST): 8B tokenizer not local. The 4B tokenizer decodes and
  re-encodes all 498 logged 8B prompts of the two 8B native CUDA cells to identical ids.
- REQUEST.md written (definitions, gates, comparison rules) before any figure was computed.
- Red tests written first (`results/tests/red_2026-12-07.txt`: 5 collection errors, no code yet);
  code written; green 41 passed (`results/tests/green_2026-12-07.txt`).
- Gates run (`results/gates.{json,md}`): **G1 FAIL 280 of 284**, G2 PASS 126 of 126, G3 PASS (0
  mismatches; KV7 README.md has no checksum entry). Stopped before any figure (REQUEST §5).
  Diagnosis in `results/gates_diagnosis.md`: all four failures are in the stated references (KV7
  NONE and KV8 H_GUIDE computed tokens double-rounded in the READMEs; KV6 README's "5.5k–5.6k"
  holds for 4B only; KV4's "82–86" includes the near cells, REQUEST read it as far only). The
  readers equal the sources' own summary.json / summary.md / replay n_out to full precision.
- Open decisions for the planner: (1) amend G1 or not; (2) the 8B tokenizer for Figure C
  (REQUEST §5.4). No figure has been computed.
- Planner's decisions received (2026-12-07): amend G1 (option a) and use the 4B tokenizer for the
  8B Figure C rows (option b, no download). Amendment A1 written in REQUEST.md before any figure.
  `scripts/tok8b_roundtrip.py` → `results/tok8b_roundtrip.json`: 498 of 498 prompts identical,
  1,290,567 tokens. Tests 42 passed.
- Gates under A1 → `results/gates_A1.{json,md}`: G1 284/284, G2 126/126, G3 pass (0 mismatches;
  KV7 README.md has no checksum entry). Original `results/gates.{json,md}` kept unchanged
  (sha256 6b9eee2c… / ce4ef3e1…).
- Figures run once (`TOK8B=4b sh reproduce.sh figures`, stdout in `results/figures_stdout.txt`).
- Figures done (one run, rc 0, G4 pass). README.md written (results first, quoted numbers marked,
  four source-README discrepancies listed under Limits). Tests 42 passed after A1
  (`results/tests/green_A1_2026-12-07.txt`). completion.json and checksums.json written. Root
  AGENTS.md not edited (the planner updates it).
