# Live vLLM run: stable against changing tool lists, prefix cache on and off

Names that remain in data files and records are explained in [`../README.md`](../README.md).

Status: **done 2026-12-08** (run 2026-12-08 22:01Z – 12-09 00:30Z). AWS spend **\$4.67 of the \$10
cap**; one g6e.xlarge, stopped afterwards (not removed). All five gates pass.
Pre-registration, gates and predictions: `REQUEST.md`; running log and rulings: `PROGRESS.md`.

**Benchmark material.** The replayed prompts in `data/` (and the prompt text in its JSONL records)
come from Amazon SOP-Bench (Hugging Face dataset `amazon/sop-bench`), by way of the
[tool-count scaling study](../tool_count_scaling/). They retain the upstream attribution and are
under the CC BY-NC 4.0 terms of the
[official license](https://github.com/amazon-science/SOP-Bench/blob/f6d43858b94cf439854038101bce0eecd3e16eae/LICENSE);
see also the collection's
[dependency notes](../../../dependencies/revisions.md#official-benchmark-inputs).

## Results

One on-demand NVIDIA L40S, `vllm serve` 0.31.0, Qwen3-4B-Instruct-2507 bf16, client on localhost.
The 60 SOP-Bench episodes logged by the tool-count scaling study are replayed with their exact
prompt token ids and forced output lengths. Conditions:

- **DYNAMIC**: the list of allowed tools, rebuilt at every step as the contracts change it (the
  tool-count scaling study's arm STEP+M, which also masked the tool name at decode time).
- **STABLE**: the full native tool list at every step (that study's arm STABLE, which also masked
  the tool name).
- **STABLE200**: the full list padded to 200 tools with unrelated tools (from other SOP-Bench
  domains and BFCL; 34k-token prompts).

No mask is applied in this run. "First" = an episode's first decision, "later" = its other
decisions. TTFT = time to first token. c = number of concurrent clients.

**Per condition (concurrency 1 pooled over 2 repetitions; concurrency 8 one run). Times per decision.**

| condition | cache | TTFT median, later (ms) | TTFT p95, all (ms) | total median (ms) | total p95 (ms) | cached share of prompt tokens | s per episode |
|---|---|---|---|---|---|---|---|
| DYNAMIC, c = 1 | on | 36 | 57 | 922 | 3,293 | 0.760 | 6.38 |
| DYNAMIC, c = 1 | off | 92 | 129 | 980 | 3,383 | 0 | 6.69 |
| STABLE, c = 1 | on | 27 | 38 | 1,085 | 3,366 | 0.929 | 6.47 |
| STABLE, c = 1 | off | 177 | 223 | 1,248 | 3,509 | 0 | 7.01 |
| STABLE200, c = 1 | on | 78 | 116 | 1,566 | 5,018 | 0.977 | 10.53 |
| STABLE200, c = 1 | off | 3,453 | 3,719 | 5,026 | 8,439 | 0 | 25.54 |
| DYNAMIC, c = 8 | on | 65 | 174 | 1,200 | 4,071 | 0.761 | 8.03 |
| DYNAMIC, c = 8 | off | 124 | 291 | 1,653 | 5,490 | 0 | 11.12 |
| STABLE, c = 8 | on | 56 | 143 | 1,382 | 4,085 | 0.929 | 7.92 |
| STABLE, c = 8 | off | 231 | 480 | 2,740 | 6,587 | 0 | 13.31 |

First decisions, TTFT median (ms), caching on/off: DYNAMIC 25/89, STABLE 27/152, STABLE200 77/3,360
at c = 1 (with caching on, only the first episode of each domain starts cold; later episodes share
the system prompt and tool block). Per-cell numbers, p95s and first/later splits for every cell:
`results/tables.md`.

**Contrasts (paired by episode, mean of per-episode means, 95% bootstrap CI over 60 episodes).**
H1–H4 are the pre-registered hypotheses of `REQUEST.md` §7.

| | contrast | difference | 95% CI | claimed | prediction (REQUEST §7) |
|---|---|---|---|---|---|
| H1 | DYNAMIC − STABLE, TTFT of later decisions, c = 1, cache on | **+7.4 ms** (36.6 vs 29.2, +25%) | [+6.0, +8.8] | yes | +10 to +30 ms, claimed: sign and claim right, size below the range |
| H2 | cache on − off, TTFT, DYNAMIC | **−60 ms** (−63%) | [−64, −55] | yes | −80 to −150 ms: smaller than predicted |
| H2 | cache on − off, TTFT, STABLE | **−134 ms** (−81%) | [−141, −128] | yes | −150 to −300 ms: slightly smaller |
| H2 | cache on − off, TTFT, STABLE200 | **−3.33 s** (−96%); later decisions −3.41 s | [−3.39, −3.26] | yes | −2 to −3.5 s (later): in range |
| H2 | cache on − off, total per decision, DYNAMIC | **−60 ms** (−4.6%) | [−64, −55] | yes | −5 to −12%: slightly smaller |
| H2 | cache on − off, total per decision, STABLE | **−135 ms** (−7.0%) | [−141, −128] | yes | −10 to −20%: smaller |
| H2 | cache on − off, total per decision, STABLE200 | **−3.33 s** (−57%) | [−3.40, −3.26] | yes | −40 to −60%: in range |
| H3 | STABLE − DYNAMIC, total per decision, c = 1, cache on | **+548 ms** (+44%) | [+391, +705] | yes | +0.30 to +0.45 s, claimed: larger than predicted |
| H3 | STABLE − DYNAMIC, total per episode | +95 ms (+1.5%) | [−532, +676] | no | within ±10%, not claimed: held |
| H4 | H1 at c = 8 | **+9.7 ms** (73.0 vs 63.2) | [+7.2, +12.3] | yes | positive, larger than c = 1, claimed: held |
| H4 | H2 at c = 8, TTFT: DYNAMIC / STABLE | **−81 / −198 ms** | [−93, −70] / [−221, −178] | yes | larger savings than c = 1, claimed: held |
| H4 | H2 at c = 8, total per decision: DYNAMIC / STABLE | **−606 ms (−28%) / −1,438 ms (−40%)** | [−660, −553] / [−1,561, −1,318] | yes | (as above): held, and far larger than at c = 1 |
| H4 | H3 at c = 8, per decision / per episode | **+622 ms** (+40%) / −118 ms (−1.5%) | [+437, +808] / [−876, +577] | yes / no | positive claimed / within ±15% not claimed: held |

Reading, in short:

1. **The changing list does break the prefix cache, but on a short native catalog that costs
   milliseconds.** With caching on, 76% of DYNAMIC's prompt tokens hit the cache against 93% for
   STABLE (472 vs 238 uncached tokens per decision), and DYNAMIC's later-decision TTFT is 7 ms
   higher (37 vs 29 ms). Against 0.9–1.8 s per decision, that is under 1% of the time.
2. **STABLE is slower per decision (+0.55 s) but not per episode (+1.5%, not claimed)**, because
   its turns are longer (126 vs 94 output tokens) and it needs fewer decisions (235 vs 312). This
   repeats the tool-count scaling study's offline finding (6.4 vs 6.3 s per episode there; here
   6.47 vs 6.38 s).
3. **The prefix cache matters in proportion to prompt length and load.** At c = 1 it saves 4.6%
   (DYNAMIC) and 7.0% (STABLE) of the time per decision, and 57% at 200 tools, where prefilling a
   34k-token prompt takes 3.4 s (≈ 10k prompt tokens/s) against 78 ms with the cache. Under load
   (c = 8) the saving is much larger than the TTFT difference: 28% (DYNAMIC) and 40% (STABLE) of
   the time per decision, because uncached prefills of other requests slow everyone's decoding
   (post-hoc: wall time per output token 15.9 → 21.8 ms for DYNAMIC and 15.8 → 27.3 ms for STABLE
   without the cache; unchanged 12.7–13.0 ms at c = 1).
4. **Decode dominates.** Server-side mean prefill per request with the cache is 25–57 ms (121 ms at
   200 tools) against 1.2–2.2 s of decode (`/metrics`, `results/tables.md`).

Server-side `/metrics` agree with the client: prefix-cache hit rate (hits ÷ queries over the timed
part) 0.760 DYNAMIC, 0.929 STABLE, 0.977 STABLE200, 0 in every cache-off cell; mean server TTFT 2–4 ms below
the client mean (17 ms at 200 tools, where the 34k-id request body is serialised and parsed); no preemptions; queueing ≤ 16 ms even at c = 8 without the cache.

**CSVs for the poster** (`results/analysis/csv/`): `cells.csv` (per cell × first/later/all:
median and p95 TTFT and total, cached share, tokens, s per episode), `pooled.csv` (per condition),
`contrasts.csv` (every contrast with CI), `server_metrics.csv` (per cell), and post-hoc
`requests.csv` (one row per timed request, 4,362 rows: prompt, cached and uncached tokens, TTFT,
total, decode time, ms per output token).

## Gates

| gate | rule (pre-registered) | outcome |
|---|---|---|
| G1 prompt fidelity | server `prompt_tokens` = ids sent = the logged `n_prompt`, every request | pass, 4,362 of 4,362 timed requests (+ 35 smoke) |
| G2 output length | `completion_tokens` = logged `n_out`, no request errors | pass, every request |
| G3 cache-off control | cache-off cells: `cached_tokens` 0 on every request and the hit counter does not move | pass, 9 of 9 cache-off cells (8 timed + 1 smoke): 0 cached tokens on every request, hit counter Δ = 0 |
| G4 machine | on-demand g6e.xlarge, one L40S, no GPU process before any server start, vLLM 0.31.0 | pass (metadata `instance-life-cycle` on-demand; 1× L40S 46 GB, driver 595.112.07; torch 2.13.0+cu130; no GPU process before any of the 19 server starts) |
| G5 repeatability | two reps' median total per decision within 10% | pass: 0.0–0.5% for all six c = 1 conditions |

## Method

- **Replay** of the tool-count scaling study's logged 4B runs (same 60 SOP-Bench episodes; `data/`
  holds copies of that study's `results/cells/` files, byte-identical before the redaction
  described in `IMPORT_NOTES.md`): DYNAMIC = `4b_STEP_M_native_na_cuda` (312 decisions,
  1.1–3.5k-token prompts), STABLE = `4b_STABLE_native_far_cuda` (235, 2.3–4.8k), STABLE200 =
  `4b_STABLE_200_far_cuda` (270, 33–36k). The arms are different logged trajectories of the same
  episodes, so contrasts pair episodes, not decisions. Each request: `POST /v1/completions` with the
  logged token ids, `temperature 0`, streaming, `stream_options.include_usage`,
  `min_tokens = max_tokens = n_out`, `ignore_eos` (the original runs' forcing); no mask.
- **Server:** `vllm serve` with `--dtype bfloat16 --max-model-len 40960 --gpu-memory-utilization 0.9
  --seed 20261208 --enable-prompt-tokens-details` and `--enable-prefix-caching` or
  `--no-enable-prefix-caching`; other settings at the version's defaults (FlashAttention 2 backend,
  request logging off). Model `Qwen/Qwen3-4B-Instruct-2507` at `cdbee75f…`. A fresh server per cell
  (empty cache), `/health`, one unrelated warm-up request (2,048 synthetic ids, 16 output tokens),
  `/metrics` before and after the timed part, SIGINT, GPU checked free before the next start.
  Each cell's exact command: `results/raw/<cell>.meta.json`.
- **Client** (`scripts/client.py`, stdlib, same machine): TTFT = first streamed chunk with a token
  minus send time; total = `[DONE]` minus send time; tokens from the usage chunk. Concurrency 1: one
  episode at a time; concurrency 8: eight closed-loop threads sharing the episode queue, each
  sending one episode's decisions in order and waiting for each reply.
- **Order:** smoke (3 small cells) → c = 1 DYNAMIC/STABLE on/off, rep 1 then rep 2 → G5 → STABLE200
  on/off × 2 → G5 → c = 8 DYNAMIC/STABLE on/off. Raw results to the team's S3 bucket
  (`users/khris/rv3/results`) after every cell. An on-box watchdog (job pid + \$ cap) stopped the
  machine after the chain.
- **Analysis** (`scripts/analysis.py`, frozen before the first timed request, one bug fix A1):
  per cell medians and p95s (linear interpolation), cached share = Σ cached ÷ Σ prompt tokens;
  contrasts paired by episode, metric = mean over the episode's decisions in the subset, averaged
  over repetitions; 10,000 bootstrap resamples, seed 20261208; claimed if the 95% interval
  excludes 0. Metric names used from `/metrics`: `vllm:prefix_cache_queries_total`,
  `vllm:prefix_cache_hits_total`, `vllm:time_to_first_token_seconds`,
  `vllm:request_prefill_time_seconds`, `vllm:request_decode_time_seconds`,
  `vllm:request_queue_time_seconds`, `vllm:e2e_request_latency_seconds`, `vllm:num_preemptions_total`,
  `vllm:prompt_tokens_total`, `vllm:generation_tokens_total`.

## Deviations and rulings

- **A1 (analysis bug fix, after the c = 1 cells were seen):** the pooled table's s per episode
  summed both repetitions; fixed to per repetition (REQUEST's definition). No contrast or per-cell
  number changed. Details and test in `PROGRESS.md`.
- `requests.csv` and the uncached-token and ms-per-output-token figures in Reading 1 and 3 are
  **post-hoc** descriptive exports (`scripts/export_requests.py`); no new statistics.
- Two repetitions of the STABLE200 pair were run because the brief asks for two of every c = 1
  cell; with G5 differences of 0.0–0.5%, the second repetitions add little.
- Ledger: this run charges only its own instance hours; both existing instances were `adopt`ed
  (their disk stays on the tool-count scaling study's ledger). The t3.large was not started.

## Limits

- **Replay, not a closed loop:** the outputs are forced to the logged lengths, so this measures
  the serving cost of the recorded episodes, not what the model would write under vLLM. The arms
  differ in trajectory as well as in list policy (STABLE's turns are longer), which is why H3
  compares per episode as well as per decision.
- **No mask applied.** STABLE's original run used a decode-time name mask; its cost (a logits edit
  per token; see the [approximate KV reuse study](../approximate_kv_reuse/)) is not in these
  numbers. DYNAMIC is equally unmasked here (its original run also used a mask, STEP+M).
- **One machine, one model size (4B), one vLLM version, one run per c = 8 cell.** Repeatability
  at c = 1 is very high (≤ 0.5%); c = 8 has no repetition. Concurrency 8 only; 200 tools only at
  c = 1. The native catalogs are short (5 domains, 2–5k-token prompts), which is why the cache
  difference between the two policies is small in absolute terms.
- With caching on, "first decision" is cold only for each domain's first episode (5 of 60).
- Client-side times include localhost HTTP and SSE parsing in Python (same for every cell).

## Cost

\$4.67 of the \$10 cap (own ledger `results/aws_ledger.jsonl`, `scripts/aws_cost.py status`;
21:59:45Z start, 00:30:22Z stop, 2.51 h at \$1.86/h). On-demand g6e.xlarge only.

## Layout

`REQUEST.md` pre-registration · `PLAN.md` · `PROGRESS.md` log and rulings · `configs/` server flags,
cell order, frozen hashes · `data/` logged episodes of the tool-count scaling study · `scripts/`
client, fake_server (tests), run_cell, chain.sh (box), analysis (frozen), export_requests
(post-hoc), gates, AWS helpers (gpuw with `rm` disabled, aws_cost, watchdog, boxrun) · `tests/`
(pytest, `./reproduce.sh test`) · `results/raw/` per cell: rows, meta, gates, `/metrics`
before/after, server log · `results/tables.md` · `results/analysis/` summary.json and CSVs ·
`results/box_env.json`, `vllm_serve_help.txt`, `rv3_chain.log`, `aws_ledger.jsonl`.

The AWS helpers were written for one team's sandbox account; the account, instance and host
identifiers in them and in the records are replaced by placeholders (`IMPORT_NOTES.md`).
