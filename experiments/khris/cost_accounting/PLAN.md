# RV2 plan

1. REQUEST.md: definitions, gates and comparison rules fixed before any figure (done 2026-12-07).
2. Red tests on hand-made fixtures (`tests/fixtures/`): readers, bootstrap, Figure A sums,
   Figure B refusal and mask-rewrite classification, Figure C character/token labelling.
3. Code (`scripts/`): `common.py` paths and hashing; `readers.py` one normalised episode record per
   source; `stats.py` ratio-of-sums bootstrap (plain and paired); `fig_a.py`, `fig_b.py`,
   `fig_c.py`; `gates.py` G1–G3; `run_all.py` runs the gates, stops on failure, then the figures,
   and writes `results/` (CSV per figure, `tables.md`, `summary.json`, `gates.json`).
4. Green tests, then `sh reproduce.sh all`.
5. README.md (results first), checksums.json, completion.json.

Runtime: `.runtime` → `~/ucb-capstone-runtime/RV2_cost_accounting/.runtime` (venv symlinked to
KV2's; `tokenizer_4b/` = a copy of the six small files of the pinned Qwen3-4B-Instruct-2507
snapshot from KV4's runtime, no download). No model is loaded.
