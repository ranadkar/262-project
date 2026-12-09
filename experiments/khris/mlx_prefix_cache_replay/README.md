# MLX prefix-cache replay: stable against changing tool definitions

Names that remain in data files and records (experiment IDs, arm labels, file names) are explained in [`../README.md`](../README.md).

**In short.** This replay measured how much native prefix-KV reuse an agent keeps when the tool definitions in its prompt stay the same from round to round (stable) or change with the allowed tools (dynamic). It ran 960 timed requests with Qwen3-4B-Instruct-2507 in bfloat16 on MLX-LM 0.32.0 (native `LRUPromptCache`), with an XGrammar output mask, on an Apple M5 Max; it is a controlled systems replay with a fixed tool call, not a task-success evaluation. With an 8k-token history the stable prompt reused almost the whole prefix and cut warm time to first token from about 1.9–2.9 s to 85–118 ms (22–25× at the median; 10× with a 2k-token history), while on a cold cache the longer stable prompt was slower to prefill.

This is a compact copy of the original experiment folder; [IMPORT_NOTES.md](IMPORT_NOTES.md) lists what was left out and how files were changed. In the tables below, **D** is the dynamic condition (the prompt lists only the tools allowed in the current round, so the schema block changes between rounds) and **S** the stable condition (the prompt always lists every tool, and the grammar restricts the call). The tool schemas are synthetic lookup tools written for this replay; no benchmark data is involved.

Completed four one-factor workloads × two conditions × (20 cold + 100 warm) = 960 measured requests. Native Qwen3-4B bfloat16 weights and unquantized KV caches execute on an Apple M5 Max. Both conditions compute the same legal canonical tool call with a replay sampler, and every token passes the current-state XGrammar mask.

## Cover

Actual MLX-LM LRUPromptCache/KVCache replay on Apple M5 Max 40 GPU cores, 48GB RAM, Qwen3-4B-Instruct-2507 official checkpoint cdbee75f17c01a7cc42f958dc650907174af0554. This is a controlled systems replay, not an LLM task success evaluation. Model source https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507. Cache source https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/models/cache.py. Installed MLX-LM version 0.32.0 is captured in requirements.lock.

## Protocol

Four workloads × two conditions × (20 cold + 100 warm) = 960 measured requests. History blocks are exactly 8192 or 2048 tokens, plus schema, chat template and request. Both conditions use identical two-round history and the same current user nonce. Teacher-forced replay selects a fixed canonical legal call after computing model logits and materializing the XGrammar mask on Metal at every position. This intentionally isolates system costs; it does not assess model choice quality. Fixed seed 20261005 randomizes paired condition order.

## Definitions

The previous round permits even-index tools and the current round permits odd-index tools; tool_000 remains available in both. Total inventory is 8, 32 or 128 tools. The dynamic schema therefore lists approximately half the inventory, while the stable prompt includes all. Both conditions apply the same current-state JSON output grammar, so grammar cost is controlled. This does not test a general temporal-policy compiler. Tool schemas are benchmark lookup tools with empty args and no side effects.

## Cache

Cached tokens are the actual per-layer KV offsets returned by native LRUPromptCache.fetch_nearest_cache; fresh suffix lengths and model-call inputs verify them independently. All 36 layers agree. Offset after execution equals prompt length plus all output tokens except the last. The stable previous-round snapshot is reused through the assistant generation header; the dynamic schema diverges at an early tool name. Raw offsets, model-call lengths and cache bytes appear in results/requests.jsonl.

## Warm

Warm requests start from an evaluated prior-round KV snapshot, inserted into a fresh native LRU. Snapshot construction and insertion are preparation, outside request timing. Fetch cloning and trimming are timed. Each replay is isolated and starts from the same previous-round state; this is not an accumulating 100-round conversation, a scheduler or cross-user cache. TTFT runs from fixture construction/tokenization through compile/lookup, cache fetch, synchronized prompt evaluation and the first token mask. End-to-end includes every replay output token and decode. Garbage collection and Metal allocator-cache clearing happen between measurements, outside request timing; the evaluated prior-round KV snapshots remain resident.

## Cold

Cold refers to fresh empty prompt LRU and new grammar compiler. Model weights are already loaded and Metal kernels are warm, so these are not application startup times. Cached input tokens and cache entries are zero on every cold request. Stable prompts have more input tokens and cannot benefit from reuse in this condition. Checkpoint loading and XGrammar tokenizer-info construction are excluded.

## Overheads

Cold compilation includes a new GrammarCompiler and compiling current-state JSON schema. Both conditions use the same output grammar; this experiment supports no grammar compilation savings from stable prompt definitions. Warm mask time totals bitmask fill, decoding signed bitset words, transfer/materialization on Metal, finite-token validation and matcher acceptance across the full output. The replay harness uses CPU bitset expansion, which may differ from optimized production integrations.

## Uncertainty

Resampling preserves dynamic/stable pairs with the same nonce, per workload. The interval describes local repeated-measurement timing variation, not generalization across tasks, machines or engines. Each workload uses one designed history template and a fixed tool schema. Groups run in workload order, cold phase then warm phase; condition order is shuffled within each trial.

## Verification

Six tests cover balanced availability, schema exclusion, token-prefix boundaries, signed bitset decoding, native LRU empty/clone/trim behavior and real-tokenizer acceptance of compact JSON. The audit regenerates all prompt hashes and pairs, validates counts, cold/warm state, 36-layer offsets, model-call lengths, grammar/output identity, finite timings and source immutability. Development smoke failures were fixed before full measurement and remain recorded separately. A separate base-workload numerical probe found exact stable cached/fresh logits. Dynamic suffix chunks shifted the absolute chunk boundaries, producing 2.08% relative RMS logit difference (same argmax); aligning boundaries removed the difference exactly. Reused prefix KV matched fresh KV in all 36 layers. This diagnostic did not change the timed protocol. Results: results/cache_logit_validation.json, with the initial failed tolerance probe retained separately. No production HTTP server, concurrent batching, cache eviction pressure or task-quality claim is made. The systems result depends on schemas appearing before shared history.

## Actual cache counts

| Workload | Prompt tokens D/S | Cached tokens D/S | Prefill tokens D/S |
|---|---|---|---|
| 32 tools · 8k history | 9227 / 10052 | 93 / 10002 | 9134 / 50 |
| 8 tools · 8k history | 8567 / 8732 | 93 / 8682 | 8474 / 50 |
| 128 tools · 8k history | 11867 / 15332 | 93 / 15282 | 11774 / 50 |
| 32 tools · 2k history | 3083 / 3908 | 93 / 3858 | 2990 / 50 |

## Warm latency medians

| Workload | Prefill ms D/S | TTFT ms D/S | E2E ms D/S |
|---|---|---|---|
| 32 tools · 8k history | 2023.9 / 70.7 | 2102.2 / 94.1 | 2331.8 / 327.0 |
| 8 tools · 8k history | 1841.2 / 62.2 | 1909.6 / 84.7 | 2137.4 / 313.4 |
| 128 tools · 8k history | 2778.8 / 90.8 | 2902.3 / 118.1 | 3151.9 / 366.3 |
| 32 tools · 2k history | 556.9 / 47.2 | 567.8 / 54.5 | 780.4 / 269.8 |

## Cold latency medians

| Workload | Prefill ms D/S | TTFT ms D/S | E2E ms D/S |
|---|---|---|---|
| 32 tools · 8k history | 2072.1 / 2301.4 | 2096.0 / 2325.8 | 2325.8 / 2557.8 |
| 8 tools · 8k history | 1852.4 / 1935.0 | 1875.0 / 1957.9 | 2103.3 / 2186.6 |
| 128 tools · 8k history | 2898.4 / 4107.1 | 2929.1 / 4139.2 | 3167.0 / 4388.5 |
| 32 tools · 2k history | 553.3 / 715.0 | 561.2 / 723.3 | 773.8 / 938.9 |

## Overhead medians

| Workload | Cold compile ms D/S | Warm mask ms D/S | Warm fetch ms D/S |
|---|---|---|---|
| 32 tools · 8k history | 1.33 / 1.33 | 7.3 / 7.3 | 56.55 / 1.05 |
| 8 tools · 8k history | 0.54 / 0.53 | 7.3 / 7.3 | 46.63 / 0.90 |
| 128 tools · 8k history | 5.13 / 5.22 | 7.5 / 7.3 | 99.00 / 1.54 |
| 32 tools · 2k history | 1.29 / 1.28 | 7.3 / 7.3 | 4.30 / 0.44 |

## Paired timing estimates

| Workload | Mean TTFT D−S ms | 95% interval ms | Median D/S speedup |
|---|---|---|---|
| 32 tools · 8k history | +2004.0 | [+2002.8, +2005.3] | 22.34× |
| 8 tools · 8k history | +1822.4 | [+1821.4, +1823.3] | 22.55× |
| 128 tools · 8k history | +2782.6 | [+2780.5, +2785.6] | 24.57× |
| 32 tools · 2k history | +513.4 | [+512.8, +513.9] | 10.41× |

## Reproduction and artifacts

Run sh reproduce.sh. The temporary official checkpoint used for this run is /tmp/ucb-qwen3-4b; the reproduction script downloads its pinned revision if needed. Raw events: results/requests.jsonl (stored gzipped in this copy). Audited aggregate: results/summary.json and results/audit.json. Actual prior-round prompts/tokens/offsets: configs/*_primer.json. Source and protocol: scripts/, tests/, PLAN.md, configs/protocol.json, environment.json, requirements.lock. Report: report/report.pdf and report/index.html, with the editable deck source in report/deck.source.tsx. The deck was exported with a shared exporter of the original workspace, which is not part of this repository. The original design is described in a project report that is not part of this repository.

This controlled replay demonstrates a prefix-cache benefit under the chosen prompt layout. It does not establish a deployment speedup for a different engine, layout, cache policy, hardware, batching regime or history distribution. It also does not measure semantic refusal/substitution quality; that evidence comes from an earlier banking-agent pilot that is not part of this repository.
