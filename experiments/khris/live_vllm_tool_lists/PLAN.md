# RV3 plan

Spec: REQUEST.md. Executor: one Opus agent (brief from the planning session, 2026-12-08).

1. **Offline (Mac).** Recon of KV4's replay (`scripts/replay_vllm.py`, `PROGRESS.md`,
   `results/posthoc_latency.md`). Copy the three KV4 cells' logs into `data/` (sha256 checked).
   Write red tests, then `workload.py` (loader + data check), `client.py` (stdlib streaming client,
   closed loop), `fake_server.py` (test stand-in for `vllm serve`), `promparse.py`, `gates.py`,
   `run_cell.py` (one cell end to end), `analysis.py` (frozen), box scripts (`chain.sh`,
   `box_env.py`, `list_cells.py`, `check_g5.py`), AWS helpers copied from KV6 (`aws_cost.py` with a
   \$10 cap, `gpuw` with `rm` disabled, `watchdog.py`, `boxrun.sh`). Dry run every cell against the
   fake server and run the analysis on it.
2. **AWS.** `gpuw start <instance-id>` (KV4/KV6 L40S; holds `~/kvllm` with vLLM 0.31.0 and
   the 4B weights under `~/kv4/.runtime/hf`). Code + data to `s3://…/users/khris/rv3/code`, box pulls
   to `~/rv3`. Start `chain.sh` under nohup and the watchdog (job pid, cap remaining, sync command).
3. **Chain** (REQUEST §4): smoke → c1 (2 reps) → G5 → n200 (2 reps) → G5 → c8. S3 sync after each
   cell. Mac polls the chain log on S3 and pulls raw results.
4. **Stop.** The watchdog shuts the box down when the chain ends; then `gpuw stop` (idempotent),
   `aws_cost.py fix`, `gpu ls` to confirm "stopped".
5. **Write-up.** Frozen analysis → `results/tables.md`, `results/analysis/csv/*.csv`; README
   (results first), checksums.json, completion.json.
