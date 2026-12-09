# RV3 — live vLLM replay: stable vs dynamic tool lists, with and without the prefix cache

Pre-registered 2026-12-08 (PST), before the first timed request. Brief: the planning session's
message of 2026-12-08 (systems class poster, due 2026-12-09). Written by the executing agent.

## 1. Question

A contract layer can show the model only the admissible tools at each step (the list changes
every step: KV4's STEP+M) or one stable full list with a decode-time name mask (KV4's STABLE). A
changing list breaks the serving engine's prefix cache after the tool block. What does that cost
on a live serving engine, in time to first token (TTFT) and total time, and how much of it is the
prefix cache? KV4 only replayed through vLLM's offline engine (TTFT null, no hit rate, waves, no
cache-off control).

## 2. Design (settled by the brief)

- **Replay, not a closed loop.** KV4's logged prompts (token ids) and output lengths, same 60
  SOP-Bench episodes (5 domains × 12), 4B. Copied unchanged into `data/` (sha256 identical to KV4's
  `results/cells/` files):
  - DYNAMIC = KV4 `4b_STEP_M_native_na_cuda` (312 decisions; prompt 1,098–3,459 tokens).
  - STABLE = KV4 `4b_STABLE_native_far_cuda` (235 decisions; 2,254–4,753 tokens).
  - STABLE200 = KV4 `4b_STABLE_200_far_cuda` (270 decisions; 32,963–36,351 tokens).
  The two native policies are different trajectories of the same episodes (the logged runs), so
  episodes, not decisions, are paired.
- **Server:** live vLLM OpenAI-compatible server (`vllm serve`), vLLM 0.31.0 (KV4's version, the
  `~/kvllm` venv on KV4's L40S box), Qwen/Qwen3-4B-Instruct-2507 at revision
  `cdbee75f17c01a7cc42f958dc650907174af0554`, bf16, `--max-model-len 40960`,
  `--gpu-memory-utilization 0.9`, `--seed 20261208`, `--enable-prompt-tokens-details`, and
  `--enable-prefix-caching` or `--no-enable-prefix-caching`. Everything else at the version's
  defaults. Flags in `configs/server.json`; each cell records its exact command line.
- **Client:** same machine, localhost, stdlib Python (`scripts/client.py`). Each request is
  `POST /v1/completions` with `prompt` = the logged token ids, `temperature 0`, `stream true`,
  `stream_options.include_usage true`, `max_tokens = min_tokens = n_out` (the logged length) and
  `ignore_eos true` (KV4's forcing). No mask.
- **Factors:** policy (DYNAMIC, STABLE) × prefix caching (on, off) × concurrency (1, 8).
  Concurrency 1: one episode at a time, decisions in order. Concurrency 8: eight closed-loop
  client threads share the episode queue (file order); a thread sends one episode's decisions in
  order, each after the previous reply has fully streamed, then takes the next episode.
  Extra: STABLE200 × caching on/off at concurrency 1.
- **Repetitions:** two of every concurrency-1 cell (separate server starts), one of every
  concurrency-8 cell. 16 timed cells.
- **Every cell:** a fresh server (prefix cache empty), `/health`, one unrelated warm-up request
  (2,048 synthetic token ids 1000–3047, 16 output tokens), `/metrics` snapshot, timed replay,
  `/metrics` snapshot, server stopped (SIGINT), GPU checked free before the next start.

## 3. Measures

Per request (client, `time.perf_counter`): TTFT = first streamed chunk carrying a choice minus send
time; total = `[DONE]` minus send time; prompt tokens, completion tokens and cached prompt tokens
(`usage.prompt_tokens_details.cached_tokens`) from the final usage chunk.

Per cell (server `/metrics`, after minus before): prefix-cache queries and hits, TTFT histogram
sum/count, prefill, decode, queue and end-to-end time sums, preemptions, prompt and generation
tokens. Names are looked up by the list in `scripts/analysis.py` (METRICS); the report states which
names this version exposed.

## 4. Order of work and stopping

Smoke (3 DYNAMIC episodes cache on; same cache off; 1 STABLE200 episode cache on; not analysed)
→ concurrency-1 DYNAMIC/STABLE in the order rep 1: DYN-on, STA-on, DYN-off, STA-off; rep 2: same
→ G5 → STABLE200 on, off (rep 1), on, off (rep 2) → G5 for STABLE200 → concurrency 8: DYN-on,
STA-on, DYN-off, STA-off. Raw results to S3 (`users/khris/rv3/`) after every cell. The chain stops
at the first gate failure, server failure or request error.

AWS cap \$10 in total (own ledger `results/aws_ledger.jsonl`); on-box watchdog stops the machine
when the chain ends or the cap would be passed (margin \$1). Existing on-demand g6e.xlarge
`<instance-id>`; never removed.

## 5. Analysis (frozen in `scripts/analysis.py` before the first timed request)

Per cell: median and p95 of TTFT and total per decision, separately for each episode's first
decision (i = 0) and later decisions (i ≥ 1); cached-token share (sum cached ÷ sum prompt tokens);
mean total time per episode (sum of its decisions' total times). Note: with caching on, an
episode's first decision is cold only for the first episode of each domain; later episodes of the
domain share the system prompt and tool block with earlier ones.

Contrasts, unit = episode, paired by (domain, key). Per episode, the metric is the mean over the
episode's decisions in the stated subset, then the mean over the cell's repetitions. Reported:
mean paired difference A − B with a 95% percentile bootstrap interval over episodes (10,000
resamples, seed 20261208). **Claimed** = the interval excludes 0. Episodes without a decision in
the subset in both arms are dropped (reported n).

- **H1** (c = 1, caching on): DYNAMIC − STABLE, TTFT of later decisions.
- **H2** (c = 1): caching on − off within each policy (DYNAMIC, STABLE, STABLE200), on TTFT (all
  decisions) and on total time per decision (all decisions). Also reported, secondary: TTFT of
  later and of first decisions, total time per episode.
- **H3** (c = 1, caching on): STABLE − DYNAMIC, total time per decision and per episode.
- **H4** (c = 8, one repetition): H1, H2 (DYNAMIC, STABLE) and H3 repeated.

No multiplicity correction (as in earlier experiments); several contrasts are reported.

## 6. Gates (stop on failure)

- **G1 prompt fidelity:** for every request, server `prompt_tokens` = number of ids sent = KV4's
  logged `n_prompt`. (Offline pre-check: logged `n_prompt` = sidecar ids length for all 817
  decisions; passes.)
- **G2 output length:** every reply has `completion_tokens` = logged `n_out`, and no request errors.
- **G3 cache-off control:** in every cache-off cell, `cached_tokens` = 0 on every request and the
  `/metrics` prefix-cache hit counter does not move; if the server does not report cached tokens,
  the counter alone decides; if neither is available the gate fails.
- **G4 machine:** on-demand (instance metadata `instance-life-cycle`), g6e.xlarge, exactly one
  NVIDIA L40S, no GPU compute process before any server start; vLLM 0.31.0 (else stop and report).
  Recorded: instance type, GPU, driver, vLLM and torch versions, model revision, seed.
- **G5 repeatability:** for each concurrency-1 condition, the two repetitions' median total time
  per decision differ by at most **10%** of their mean.

## 7. Predictions (written before any timed request; predictions, not targets)

Basis: KV4's offline replay on the same box (4B, c = 1: 15.1 ms per output token + 0.095 ms per
uncached prompt token; uncached tokens per decision 471 DYNAMIC vs 238 STABLE; 126 vs 94 output
tokens per decision).

- **H1:** DYNAMIC later-decision TTFT is higher than STABLE's by about +10 to +30 ms (roughly
  40–70 ms vs 25–45 ms); claimed.
- **H2:** caching on lowers TTFT: STABLE by about 0.15–0.30 s per decision, DYNAMIC by about
  0.08–0.15 s; STABLE200 by about 2–3.5 s (later decisions). Total per decision falls by about the
  same absolute amounts (about 10–20% for STABLE, 5–12% for DYNAMIC, 40–60% for STABLE200). All
  claimed.
- **H3:** STABLE is slower per decision by about +0.3 to +0.45 s (longer turns), claimed; per
  episode the difference is within ±10% and not claimed (KV4: 6.4 vs 6.3 s).
- **H4 (c = 8):** H1 positive and larger than at c = 1, claimed; H2 savings larger in absolute
  terms than at c = 1, claimed; H3 per decision positive and claimed, per episode within ±15% and
  not claimed.
- **Gates:** G1–G4 pass; G5 passes (GPU timing on one idle machine repeats within a few percent).
