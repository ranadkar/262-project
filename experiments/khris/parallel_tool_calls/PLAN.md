# P1 plan

Spec: `REQUEST.md`. No GPU, no model. Each task ends with the tests green.

1. Folder, vendor copy from KV5, runtime links (`.runtime` → `~/ucb-capstone-runtime/P1_parallel_tool_calls/.runtime`;
   `venv` and `sopbench` → KV2's). `REQUEST.md` written before any replay.
2. Pure modules with unit tests: `depgraph.py` (name-based data flow), `batching.py` (batch
   classes on ACORN's `verify_batch`), `budget.py` (time model).
3. `harness.py`: one hooked ACORN episode (seam: `acorn.agent.iterate`), `ReplayModel`,
   `OracleModel`. Integration tests on real logged episodes.
4. `replay.py` over the 14 cells → `results/replay/`, gate G1 (`results/g1.json`). Stop if G1 fails.
5. `oracle.py` on the two reference cells → `results/oracle.jsonl`, gate G2 (`results/g2.json`).
6. `analysis.py` → `results/summary.json`, `results/tables.md`; predictions and the reading rule.
7. `README.md`, `completion.json`, `checksums.json`; `AGENTS.md` row.
