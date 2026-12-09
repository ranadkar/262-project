# Tool-count scaling: when does the stable full tool list stop winning?

Names that remain in data files and records (experiment IDs, arm labels, file names) are explained in [`../README.md`](../README.md).

**In short.** This study added tools that no contract ever admits ("distractors", up to 200 tools in the prompt) to 60 Amazon SOP-Bench episodes and measured task success for a stable full tool list with a decode-time name mask against ACORN's changing step list, with Qwen3-4B-Instruct-2507 and Qwen3-8B (HF Transformers, fp32; Apple M5 Max and one on-demand AWS L40S), plus latency by replaying the recorded decisions through vLLM 0.31.0 on the L40S. The stable list helps only together with the mask (4B interaction +0.30), its 4B advantage is gone by 50 distractors but never turns into a significant loss up to 200, and 8B is at the ceiling; per decision the stable list is slower already at native size (longer turns), while per episode it costs about the same as the changing list up to about 50 distractors on one stream and 1.35–3.3× at 100–200 or under load.

This is a compact copy of the original experiment folder; [IMPORT_NOTES.md](IMPORT_NOTES.md) lists what was left out and how files were changed. Three of its cells (4B STEP+M native, 4B STABLE native, 4B STABLE at 200 far) are stored once, in [`../live_vllm_tool_lists/data/`](../live_vllm_tool_lists/data/), which replays them; the prompt token records of nine large cells are left out for size.

Attribution: the saved traces and prompt token records quote Amazon SOP-Bench material (Hugging Face dataset `amazon/sop-bench`) and, in the far distractor sets, BFCL function definitions (Apache 2.0); the SOP-Bench material retains the upstream attribution and CC BY-NC 4.0 terms.

Note added on import: a later fast-forward ablation (not in this repository) found that under ACORN's default `acorn` condition, used here, the final `submit_result` call is filled by a hand-written binder in the benchmark adapter rather than written by the model. "Task success" in this study therefore means reaching the report step with all contracts met; with fast-forward off, no arm difference was claimable.

## Terms used below

- **ACORN** is the contract controller that runs the agent loop. Its contracts are checked by a lazy formula-progression monitor; it verifies every call and blocks calls that are not admissible.
- **STEP**: ACORN's step list (`mask_granularity=step`): the prompt shows only the tools admissible at the current step, so the list changes from step to step. **STEP+M**: the step list plus a decode-time mask on the tool name. **FULLINV**: the full tool inventory in a prompt that never changes, no mask. **STABLE**: the full inventory plus the decode-time name mask, which lets the model write only admissible tool names. **HINT**: ACORN's `mask_granularity=hint` (reported, not part of the 2×2).
- **I, M, X**: the information main effect (full list against step list), the mask main effect and their interaction in the 2×2 (formulas under Q1).
- **N**: tools shown in the prompt. "Native" is the domain's own tool list; **far** distractors come from other SOP-Bench domains and BFCL, **near** distractors are sibling operations of the domain's own tools. **N\*_tie** is the smallest N at which STABLE is no longer claimably better than STEP+M, **N\*_loss** the smallest at which it is claimably worse, **N\*_cost** the smallest at which it is slower per decision.
- **c**: number of concurrent requests in the vLLM replay. **Token-eq**: prefill compute in token-equivalents (tokens × layers / 36).

Status: **done 2026-11-03** (accuracy on HF Transformers fp32; latency by vLLM replay on an
on-demand L40S). Post-hoc additions are labelled. Pre-registration:
`REQUEST.md` (written 2026-11-01, before any inference for this study). Plan: `PLAN.md`. All numbers
below come from `results/summary.json` / `results/tables.md` (`scripts/analysis.py`, paired
cluster bootstrap over the 60 episodes, B = 5000, seed 20261101). An effect is **claimed only
when its 95% CI excludes 0** (pre-registered).

## Results first

1. **STABLE needs both factors: neither the full list nor the mask helps alone.** The
   interaction is claimed (4B X +0.30, 8B +0.08), so the 2×2 reads through simple effects.
   For 4B: the full list without the mask does nothing (FULLINV − STEP −0.07 [−0.20, +0.07]),
   the mask on the step list does nothing (STEP+M − STEP −0.02 [−0.05, 0.00]), but the mask
   given the full list (+0.28 [+0.18, +0.40]) and the full list given the mask (+0.23
   [+0.13, +0.33]) both help. For 8B the full list without the mask *hurts* (FULLINV − STEP
   −0.08 [−0.17, −0.02], 5 episodes). Main effects: M claimed (4B +0.13, 8B +0.04), I not
   claimed for 4B and negative for 8B. This **qualifies the reading of the [approximate KV reuse study](../approximate_kv_reuse/README.md)** ("mostly an
   information effect"): the information helps only when the mask is there. That study's folder is
   unchanged; the correction is layered here.
2. **4B: STABLE is no longer clearly better than STEP+M from N = 50 distractors** (N\*_tie = 50 on
   both arms; the N = 50 difference is +0.10, CI includes 0) but it **never becomes a significant loss** up to N = 200 (N\*_loss > 200 far,
   > 50 near).
3. **8B is at the ceiling and unaffected by distractors.** STABLE and STEP+M are both 60/60
   at every N run (native, 25, 50, 100 far; 25, 50 near). The comparison has no room to
   show a win, so N\*_tie = native by definition, and no loss up to N = 100.
4. **Near ("sibling") distractors only get called without the mask.** With the mask, 0
   distractor calls in every STABLE cell (the mask cannot emit them). Without it
   (FULLINV@50), 4B called a near distractor 5 times vs 0 for far; 8B 3 vs 0. Counts are
   small, and every call was blocked by ACORN.
5. **Latency: STABLE is slower per decision already at native N** (pre-registered
   N\*_cost = native for 4B and 8B: warm mean 1.62 vs 1.20 s/decision for 4B, 2.41 vs 2.05 s
   for 8B, c = 1). Read with care: per-decision latency is ~95% decode, and at native N the gap
   comes from STABLE writing longer turns (126 vs 94 output tokens/decision for 4B), not from
   its prompt. *Post-hoc*, per finished **episode** at c = 1, 4B STABLE is about equal to
   STEP+M up to N = 50 (6.4 / 5.9 / 6.5 vs 6.3 s; one run, no CI) and is 1.35× at N = 100, 1.67× at N = 200; 8B is
   1.14× at native and 1.39× at N = 100. Under load (c = 32) the long stable prompt costs much
   more: 4B 1.25× at N = 50, 2.0× at 100, 3.3× at 200; 8B 1.6× at 50, 2.2× at 100.
6. **Prefix caching makes STABLE's prefill nearly free; long-context decode is the real
   cost.** STABLE leaves fewer uncached prompt tokens per decision than STEP+M up to N = 50
   (≈ 200–270 vs 471 for 4B, because STEP+M's changing list breaks the prefix, as in the approximate KV reuse study),
   but every output token attends over the whole prompt: 4B wall time per output token
   (total decision time ÷ output tokens) rises from 12.9 ms (STEP+M, ~2k context) to 14.6 (N = 50), 16.4 (100) and 20.2 ms (200).
   Token-eq accounting tells the same story: 4B token-eq/episode 3.6k (native), 10.7k (50),
   18.7k (100), 34.8k (200) vs 10.2k for STEP+M.

## Q1: STABLE decomposed (2×2 at native N)

a = STEP (step list, no mask), b = STEP+M (step list + name mask), c = FULLINV (full list,
no mask), d = STABLE (full list + mask). Main effects as pre-registered (REQUEST §5):
I = ((c − a) + (d − b)) / 2, M = ((b − a) + (d − c)) / 2, X = d − c − b + a.

| model | STEP | STEP+M | FULLINV | STABLE | I (information) | M (mask) | X (interaction) | claimed |
|---|---|---|---|---|---|---|---|---|
| 4B | 47/60 | 46/60 | 43/60 | 60/60 | +0.083 [−0.025, +0.192] | **+0.133 [+0.075, +0.192]** | **+0.300 [+0.183, +0.417]** | M, X |
| 8B | 60/60 | 60/60 | 55/60 | 60/60 | **−0.042 [−0.083, −0.008]** | **+0.042 [+0.008, +0.083]** | **+0.083 [+0.017, +0.167]** | I (negative), M, X |

Simple effects (same paired bootstrap; computed for this write-up):

| model | c − a (list, no mask) | b − a (mask, step list) | d − c (mask, full list) | d − b (list, with mask) |
|---|---|---|---|---|
| 4B | −0.067 [−0.200, +0.067] | −0.017 [−0.050, 0.000] | **+0.283 [+0.183, +0.400]** | **+0.233 [+0.133, +0.333]** |
| 8B | **−0.083 [−0.167, −0.017]** | 0.000 | **+0.083 [+0.017, +0.167]** | 0.000 |

Read: the full list helps only together with the mask (X), and without it the full list can
cost episodes (8B: 5 episodes, all "never submitted"). 8B effects are bounded by the ceiling
(STEP is already 60/60), so its magnitudes are not comparable to 4B's.

4B sources: STEP from `phaseA_episodes.jsonl` and STABLE native from `phaseC_STABLE.jsonl` of the
[approximate KV reuse study](../approximate_kv_reuse/README.md) (Mac, same engine); STEP+M, FULLINV and HINT run on the Mac in this study.
HINT (ACORN `mask_granularity=hint`, reported, not in the 2×2): 4B 56/60, 8B 60/60.

## Q2: STABLE(N) − STEP+M (same GPU engine, L40S)

| model | arm | native | N = 25 | N = 50 | N = 100 | N = 200 | N\*_tie | N\*_loss | N\*_cost |
|---|---|---|---|---|---|---|---|---|---|
| 4B | far | **+0.233** [+0.133, +0.333] | **+0.183** [+0.067, +0.317] | +0.100 [−0.050, +0.250] | +0.000 [−0.167, +0.167] | +0.067 [−0.083, +0.217] | 50 | > 200 | native |
| 4B | near | **+0.233** [+0.133, +0.333] | **+0.150** [+0.017, +0.283] | +0.117 [−0.033, +0.267] | not run | not run | 50 | > 50 | native |
| 8B | far | 0 | 0 | 0 | 0 | not run (H100) | native | > 100 | native |
| 8B | near | 0 | 0 | 0 | not run | not run | native | > 50 | native |

STABLE success by N (4B far): 60, 57, 52, 46, 50 of 60 (non-monotone at 100→200, within
noise; reported as observed). 4B near: 60, 55, 53. STEP+M is 46/60 (4B) and 60/60 (8B) at
every N, since step-list conditions are independent of N (ACORN never admits a distractor).

Full list without mask, for reference (4B, L40S): FULLINV 43 (50 far), 45 (50 near), 46
(200 far) of 60 (FULLINV native, 43/60, ran on the Mac, so it is not compared here). *Post-hoc*
same-engine paired differences STABLE − FULLINV: +0.150 [+0.017, +0.283] at N = 50 far and
+0.067 [−0.083, +0.217] at N = 200 far. So the mask's added value over the unmasked full list
is still clear at N = 50 but not at N = 200.

## Distractor behaviour

Unknown-tool calls split by whether the name was in that prompt's inventory (a distractor)
or not (a name the model invented); `results/inventory_{far,near}.json` hold the inventories.

| cell | distractor calls | invented names | blocked unknown / stage / contract |
|---|---|---|---|
| 4B FULLINV@50 far | 0 | 0 | 0 / 10 / 42 |
| 4B FULLINV@50 near | 5 | 1 | 6 / 7 / 98 |
| 4B FULLINV@200 far | 4 | 1 | 5 / 28 / 82 |
| 8B FULLINV@50 far | 0 | 0 | 0 / 13 / 73 |
| 8B FULLINV@50 near | 3 | 0 | 3 / 17 / 68 |
| 8B STEP (no distractors shown) | 0 | 5 | 5 / 0 / 2 |
| any STABLE cell | 0 | 0 | 0 / 0 / … |

Every unknown-tool call was blocked by ACORN (`loop.py:363`); none ran. STABLE cells record
74–251 mask overrides (4B: 180, 90, 74, 203, 251 for native → 200), not monotone in N. They
are counted per token, include formatting tokens, and the most frequent overridden tokens
belong to real tools that were not admissible at that step, so they say nothing specific
about distractors.

## GPU anchor (cross-engine check, reported, not gated)

4B STABLE@native: approximate KV reuse study on the Mac (MPS fp32) 60/60, L40S (CUDA fp32, TF32 off) 60/60. 4B STEP+M:
Mac 46/60, L40S 46/60, identical per-episode outcomes and token counts. The L40S curve is
therefore comparable to the Mac 2×2.

## Latency (vLLM replay)

`scripts/replay_vllm.py` replays every recorded decision of STEP+M and each STABLE cell
through vLLM 0.31.0 (torch 2.13.0+cu130, bf16, prefix caching on, greedy, output forced to the
recorded length with `min_tokens = max_tokens = n_out`) on one on-demand g6e.xlarge (NVIDIA
L40S, driver 595.112.07), at concurrency c = 1, 8, 32, prefix cache reset between cells.
Episodes replay in order, so a STABLE prefix is shared across a domain's episodes. Run
2026-11-03 23:23Z–11-04 02:31Z; metadata is the first line of each `results/latency_*.jsonl`.

**Pre-registered (per decision, warm mean, c = 1; `results/tables.md`):**

| model | STEP+M | STABLE native | 25 far | 50 far | 100 far | 200 far | 25 near | 50 near | N\*_cost |
|---|---|---|---|---|---|---|---|---|---|
| 4B | 1.20 s | 1.62 | 1.12 | 1.24 | 1.76 | 2.25 | 1.12 | 1.24 | native |
| 8B | 2.05 s | 2.41 | 2.29 | 2.33 | 2.72 | – | 2.26 | 2.44 | native |

The curve is non-monotone (native > 25) because per-decision latency is set mostly by output
length, and the native cell's turns are longer (4B 126 output tokens/decision vs 82–86 at
25–50 and 94 for STEP+M).
*Note added on import:* the "82–86 at 25–50" range covers the far and the near cells together, not the far cells alone; see [`../cost_accounting/README.md`](../cost_accounting/README.md). N\*_cost = native is the pre-registered answer; it does **not** mean
the native stable prompt is expensive to prefill.

**Post-hoc views** (`scripts/posthoc.py` → `results/posthoc_latency.{json,md}`, added after
seeing the replay). A least-squares fit at c = 1 explains most of the variance with two
terms: 4B 15.1 ms per output token + 0.095 ms per uncached prompt token (R² = 0.94); 8B 23.5
ms + 0.105 ms (R² = 0.99). Prefill after the prefix cache is 20–80 ms of a 1–3 s decision.

Wall time per finished episode (sum of its decisions; STABLE needs fewer decisions per
episode than STEP+M, e.g. 4B 235 vs 312 decisions in total over the 60 episodes at native):

| model | c | STEP+M | STABLE native | 25 far | 50 far | 100 far | 200 far | 25 near | 50 near |
|---|---|---|---|---|---|---|---|---|---|
| 4B | 1 | 6.3 s | 6.4 | 5.9 | 6.5 | 8.5 | 10.5 | 6.0 | 6.6 |
| 4B | 8 | 11.2 s | 12.1 | 12.8 | 14.2 | 19.2 | 28.4 | 10.8 | 14.9 |
| 4B | 32 | 19.7 s | 17.9 | 21.8 | 24.7 | 40.4 | 65.4 | 18.2 | 25.2 |
| 8B | 1 | 8.8 s | 10.0 | 10.1 | 10.5 | 12.2 | – | 9.9 | 10.6 |
| 8B | 8 | 14.6 s | 16.1 | 17.8 | 20.7 | 24.3 | – | 17.7 | 20.8 |
| 8B | 32 | 20.9 s | 23.0 | 28.2 | 33.3 | 45.6 | – | 26.0 | 31.0 |

Wall time per output token (4B, c = 1; total decision time ÷ output tokens, so it includes
the ≤ 0.1 s of prefill) grows with context: 12.9 ms (STEP+M, ~2k prompt
tokens), 13.0 (native, 3.4k), 13.7 (25, 6.4k), 14.6 (50, 10.3k), 16.4 (100, 18.3k), 20.2 ms
(200, 34.4k). A likely reason N = 200 costs 3.3× per episode at c = 32 but 1.7× alone is KV
memory: 32 requests with 34k-token prompts come close to the 225,872-token KV cache vLLM
allocated for 4B. That is a hypothesis; preemption and queueing were not logged.

Reading: with a prefix cache, the stable full list costs about the same as the step-masked
list per episode up to N ≈ 50 on one stream (one run per cell, no CI), and costs clearly more from N = 100 on, or from
N ≈ 25–50 under concurrent load. N ≈ 50 is also where the 4B success advantage disappears.

## Not run or not measured

- 8B STEP+M / STABLE@200 / FULLINV@200 far: the H100 row needs the sandbox administrator's approval (not asked
  yet); reported as "> 100".
- 4B and 8B near arm above N = 50: pre-registered scope (near arm only up to 50).
- Pre-registered latency metrics not produced: TTFT (the offline vLLM engine returns none;
  the field is `null`), peak KV memory, and the prefix-cache hit rate as such (only the
  post-hoc uncached-tokens column, which is its complement per decision). See `PROGRESS.md`.

## Limits

- **n = 60** episodes (5 domains × 12 rows), the same as the [approximate KV reuse](../approximate_kv_reuse/README.md)
  and [chained-reuse error](../kv_reuse_chain_errors/README.md) studies. CIs are wide: the 4B
  N = 50 effect (+0.10) is undetermined, not zero.
- **8B is a different model,** `Qwen/Qwen3-8B` with `enable_thinking=False` (no 8B
  Instruct-2507 exists), not "4B, bigger". It is at the ceiling on STEP, so it can show
  losses but not wins.
- **Distractors are synthetic:** far = other SOP-Bench domains + BFCL functions; near =
  sibling operations generated from a rubric and approved by the user
  (`configs/near_approved.json`). Real large tool catalogs may be harder or easier.
- **Latency is replayed in bf16 on vLLM,** while all success numbers are fp32 greedy on HF
  Transformers. Replay forces the recorded output lengths, so it measures the serving cost of
  the recorded episodes, not task success under vLLM. One machine, one run per cell; no
  repeat-run variance, and TTFT was not recorded (offline engine). Concurrency is simulated
  in waves of c requests, not as a live arrival process.
- **Contracts unchanged:** distractors live only in the rendered prompt; ACORN always blocks
  them. Results say nothing about catalogs where many tools are genuinely admissible.

## Cost

AWS spend **$60.39 of the $100 cap**, final (own ledger `results/aws_ledger.jsonl`,
`scripts/aws_cost.py status`; the sandbox role cannot read billing). All runs on-demand
g6e.xlarge (1× L40S, $1.86/h).

## Layout

`configs/` distractor sets and approvals · `scripts/` closedloop.py (adapter switches),
analysis.py, posthoc.py (post-hoc latency views), replay_vllm.py, chain_*.sh (box runners), gpuw / boxrun.sh / watchdog.py /
aws_cost.py (spend guard) · `tests/` (pytest, 112 passed) · `results/cells/` per-cell JSONL (stored gzipped; three cells are in
`../live_vllm_tool_lists/data/`) · `results/gates_kv4.json` G1–G5 · `PROGRESS.md` running log with every ruling.
The vendored ACORN and ContrAgent clones and the runtime are not in this copy.
