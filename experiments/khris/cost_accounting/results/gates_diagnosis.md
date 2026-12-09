# G1 failure diagnosis (2026-12-07)

`scripts/run_all.py gates` → G1 280 of 284, G2 126 of 126, G3 pass (0 mismatches; KV7 `README.md`
has no checksum entry). Run stopped before any figure, as REQUEST §5 requires. The four failing
checks, and what the source's own machine-written output says:

| check | mine | stated (where) | source's own computed value | reading |
|---|---|---|---|---|
| KV7 NONE computed prompt tokens / episode | 5605.451 | 5,606 (README cost table) | 5605.450980… (`results/analysis/summary.json`), printed 5605.5 in `summary.md` | README rounded the already-rounded 5605.5 up; reader agrees with the analysis to full precision |
| KV8 H_GUIDE computed prompt tokens / episode | 5852.458 | 5,853 (README cost table) | 5852.458333… (`results/analysis/summary.json`) | same double rounding |
| KV6 native computed max over NONE/BLOCK/STABLE/APPEND | 5846.5 (8b_STABLE) | "5.5k–5.6k" (README, Cost) | 8B cells 5695 / 5836 / 5847 / 5738 in KV6's own `results/final/summary.md`, which the reader matches cell by cell (60 of 60 per-cell checks pass) | the README range holds for 4B only (5526–5598); for 8B it is 5.7k–5.8k |
| KV4 4B STABLE 25/50 output tokens / decision, max | 85.31 (50 far) | "82–86 at 25–50" (README latency section) | far 25 82.44, far 50 85.31, near 25 82.52, near 50 86.18; identical to the `n_out` means in KV4's `results/latency_4b_c1.jsonl` | the README range covers the near cells too; REQUEST §5 read it as far only |

In each case the reader reproduces the source's machine-written output exactly; the failures are in
the hand-written reference (three) or in REQUEST's reading of it (one). No reader was changed.
Proceeding needs a decision (amend G1 or not); see the report.
