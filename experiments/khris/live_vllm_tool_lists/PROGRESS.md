# RV3 running log

Spec: REQUEST.md. Plan: PLAN.md. Times PST unless marked Z. Not a git repo: this file is the record.

## 2026-12-08

- 13:46 — Folder and runtime created (`~/ucb-capstone-runtime/RV3_live_vllm_tool_lists/.runtime`, venv
  with pytest 8.3.5 only; all RV3 code is stdlib). KV4 data copied into `data/`: sha256 of the six
  files equals KV4's `results/cells/` copies.
- Recon: KV4's replay used the offline `LLM` engine with prompt token ids, `min_tokens = max_tokens =
  n_out`, `ignore_eos`, prefix caching on, waves of c requests; TTFT null. Box layout from KV4/KV6:
  `~/kvllm` (vLLM 0.31.0, torch 2.13.0+cu130, ninja needed on PATH), weights in
  `~/kv4/.runtime/hf`. Commands reach the box only through the interactive SSM session (`boxrun.sh`).
- Tests red (7 collection errors), then green: 39 passed (fake-server client, run_cell end to end,
  gates, analysis, cost/watchdog). Ruling: two test expectations were wrong, not the code (a random
  "null" sample that was not zero-mean; a row count guessed as 4 + 4 for two DYNAMIC episodes, it is
  5 + 5) — fixed the tests — cost if wrong: none.
- Ruling: the client is stdlib (http.client + threads) so it runs in any venv on the box — cost if
  wrong: GIL jitter in the client at c = 8 (sub-millisecond parsing per chunk).
- Ruling: the request-logging flag is left at the version's default (not known offline whether 0.31.0
  logs requests by default); `vllm serve --help` is saved on the box for the record — cost if wrong: a
  constant small logging overhead in every cell.
- REQUEST.md written with predictions before any timed request; analysis.py frozen (sha in
  checksums.json at the end; `configs/frozen_sha256.json` written before the AWS stage).
- AWS login checked by the coordinator; `gpu ls`: g6e.xlarge <instance-id> stopped (use it),
  t3.large <instance-id> stopped (leave alone).
- 13:5x — Dry run of all 16 cells' shapes against the fake server (scratchpad, not kept): G1–G3 pass on
  every fake cell; analysis produced every table and contrast. Fake timings are meaningless.
- 13:59 (21:59:45Z) — Ledger: adopt <instance-id> (g6e.xlarge) and <instance-id> (t3.large,
  not started; adopt charges nothing), `gpuw start` g6e (check: projected $8.47 for 4.5 h ≤ $10). Code
  synced to s3://…/users/khris/rv3/code and pulled to ~/rv3 on the box.
- 14:01 (22:01:19Z) — `chain.sh` started under setsid/nohup (pid 1847, log ~/rv3_chain.log); watchdog
  pid 1860: `--pid 1847 --cap-remaining 9.9 --rate 1.86` (stops the box when the chain ends or at
  ≈ $8.9 of running time, after syncing results to S3).
- Box env (results/box_env.json): g6e.xlarge, instance-life-cycle on-demand, 1× NVIDIA L40S 46 GB,
  driver 595.112.07, vLLM 0.31.0, torch 2.13.0+cu130 (CUDA 13.0), Python 3.12.3, no GPU process
  before start. `vllm serve --help=all` lists `--enable-log-requests` (so request logging is off by
  default; the earlier ruling is moot), `--enable-prompt-tokens-details`, `--[no-]enable-prefix-caching`.
- Smoke SMOKE_DYNAMIC_on: G1–G3 pass, 16 requests; cached tokens are reported per request
  (`prompt_tokens_details.cached_tokens`); /metrics exposes `vllm:prefix_cache_queries_total`,
  `vllm:prefix_cache_hits_total`, `vllm:time_to_first_token_seconds`, `vllm:request_prefill_time_seconds`,
  `vllm:request_decode_time_seconds`, `vllm:request_queue_time_seconds`, `vllm:e2e_request_latency_seconds`
  and `vllm:request_num_preemptions` (a histogram; the frozen analysis looks for
  `vllm:num_preemptions_total`, so its preemption column will read "–"). First server start 228 s
  (60 s cold weight load from EBS).
- 15:07 (23:07:02Z) — Stage c1 done: 8 cells, G1–G3 pass in each; **G5 PASS** (relative difference
  of median total per decision between reps: DYNAMIC on 0.04%, off 0.2%, STABLE on 0.01%, off 0.4%).
  Cell walls: DYNAMIC on 382.7/382.7 s, off 401.3/401.7 s; STABLE on 388.5/388.4 s, off 420.7/421.2 s.
  Server start 42 s after the first (228 s cold). Spend ≈ $2.1. n200 started.
- 15:25 — **Amendment A1 (analysis bug fix, after seeing c1 results; no definition changed).** The
  pooled table's "s/episode" summed both repetitions of an episode (13.4 s instead of 6.7 s) because
  `summarize` keyed episodes by (domain, key) only. Fixed to key by (cell, domain, key), i.e. per
  repetition, as REQUEST §5 defines it. Test `test_pooled_episode_total_is_per_repetition_not_summed_over_reps`
  RED→GREEN. The per-cell table and every contrast were already right (contrasts average reps per
  episode in `episode_metric`). Side effect: the pooled "episodes" count now counts episode × rep.
  `configs/frozen_sha256.json` keeps the pre-run hash of analysis.py; the diff is this one line.
- STABLE200 on r1: 632.8 s (KV4 offline: ≈ 630 s). STABLE200 off runs ≈ 5 s prefill per 34k-token
  request (≈ 7k prompt tokens/s in the server log), so each off cell takes ≈ 30–35 min; projected
  chain end ≈ 00:55Z, total ≈ 2.9 h ≈ $5.5.
- 16:22 (00:22:04Z) — n200 done: STABLE200 on 632.8/632.6 s, off 1532.1/1533.9 s per cell; G5 PASS
  (0.01%, 0.47%). c8 started.
- 16:30 (00:30:10Z) — **CHAIN_DONE.** c8 walls: DYNAMIC on 63.5 s, STABLE on 63.9 s, DYNAMIC off 87.1 s,
  STABLE off 105.0 s. All 19 cells passed G1–G3; results pulled to results/ (19 cells, chain log).
- 00:30:22Z — `gpuw stop <instance-id>` (ledger stop logged); the watchdog was shutting it down
  at the same time. `gpu ls` at 00:40Z: g6e **stopped**, t3.large stopped (never started). Spend
  **$4.67** (2.51 h × $1.86), ledger matches AWS.
- Frozen analysis run (with A1) → results/tables.md, results/analysis/{summary.json,csv/}; G4 pass.
  Post-hoc export `scripts/export_requests.py` → csv/requests.csv (4,362 rows). Client TTFT exceeds
  the server's histogram mean by 2–4 ms (17 ms at 200 tools).
- Predictions: H1 sign and claim right, size below range (+7.4 ms vs +10–30); H2 DYNAMIC/STABLE savings
  smaller than predicted, STABLE200 in range; H3 per decision larger than predicted (+0.55 s), per
  episode not claimed as predicted; H4 all as predicted, with c = 8 cache-off total time +28% / +40%.
