# Khris's experiments

These studies measure what runtime contract checking costs a tool-using LLM agent: the check itself, the prompt work that a changing tool list causes, and where the time of one decision goes. The results are summarized in the [findings](../../findings.md#findings-from-khriss-saved-measurements). Run `python3 docs/verify_findings_khris.py` from the collection root to recompute the headline numbers from the saved records.

## Class studies

These three were run for CS 262A and are copied whole, apart from vendored framework code and generated environments.

| Study | What it measures | How it ran |
| --- | --- | --- |
| [Checker scaling sweep](checker_scaling/README.md) | Time of one contract check and of computing the allowed tool list, against number of contracts, trace length and tool count, for ACORN and ContrAgent | CPU only, no model, Apple M5 Max |
| [Cost accounting from saved logs](cost_accounting/README.md) | Split of wall time into decode, prefill and the rest; generation time spent on refused calls; output tokens a grammar could fix | Recomputed from the logs of the earlier studies below, no model |
| [Live vLLM run](live_vllm_tool_lists/README.md) | Time to first token and total time per decision for a changing against a stable tool list, prefix cache on and off, 1 and 8 concurrent agents, and at 200 tools | vLLM 0.31.0, Qwen3-4B, one L40S, replay of logged prompts |

## Earlier studies the class studies read from

These come from the capstone project and are compact copies: documents, code, summary tables and the per-episode records that the class studies read. Each folder's `IMPORT_NOTES.md` lists what was left out.

| Study | What it measures | How it ran |
| --- | --- | --- |
| [Per-tool cache composition pilot](per_tool_cache_composition/README.md) | Whether per-tool KV caches can be composed without recomputation | Qwen3-4B, BFCL, Apple M5 Max |
| [Approximate KV reuse](approximate_kv_reuse/README.md) | Prompt Cache, CacheBlend and EPIC on tool lists that change at every step, in replay and in the closed loop | Qwen3-4B, 60 SOP-Bench episodes, Apple M5 Max |
| [Chained-reuse errors](kv_reuse_chain_errors/README.md) | Why approximate reuse of the history fails in the closed loop: a stale cache against a chain of composed caches | Qwen3-4B, same 60 episodes |
| [Tool-count scaling](tool_count_scaling/README.md) | Task success and latency as unrelated tools are added, up to 200; stable list with a decode-time mask against a changing list | Qwen3-4B and 8B, Apple M5 Max and one L40S |
| [MLX prefix-cache replay](mlx_prefix_cache_replay/README.md) | Native prefix-cache reuse with stable and changing tool definitions | Qwen3-4B, MLX, 960 requests |
| [Parallel tool calls](parallel_tool_calls/README.md) | Contract-check and tool time per call against LLM time; what running calls in parallel could save | Replay of logged episodes, no model |
| [Grammar mask](grammar_mask_cost/README.md) | Whether a grammar enforces the allowed calls, and the cost of the mask per token | Qwen3-0.6B, XGrammar |
| [Native-catalog enforcement](native_catalog_enforcement/README.md) | Block, hide, mask and append on a larger native tool catalog; source of refused-call timings | Qwen3-4B and 8B, one L40S |
| [Procedure contracts](procedure_contracts/README.md) | Eight ways to deliver a per-tool procedure contract; source of refused-call timings | Qwen3-4B, Apple M5 Max |
| [Hint plus enforcement](hint_plus_enforcement/README.md) | A one-time hint combined with each enforcement method; source of refused-call timings | Qwen3-4B, Apple M5 Max |

## Names that remain in data files and records

Requests, plans, progress logs, scripts and data are kept as they were written. They use short labels from the original workspace.

| Label in records | Study in this collection |
| --- | --- |
| RV1 | [checker_scaling](checker_scaling/) |
| RV2 | [cost_accounting](cost_accounting/) |
| RV3 | [live_vllm_tool_lists](live_vllm_tool_lists/) |
| KV1 | [per_tool_cache_composition](per_tool_cache_composition/) |
| KV2 | [approximate_kv_reuse](approximate_kv_reuse/) |
| KV3 | [kv_reuse_chain_errors](kv_reuse_chain_errors/) |
| KV4 | [tool_count_scaling](tool_count_scaling/) |
| E5 | [mlx_prefix_cache_replay](mlx_prefix_cache_replay/) |
| P1 | [parallel_tool_calls](parallel_tool_calls/) |
| E2 | [grammar_mask_cost](grammar_mask_cost/) |
| KV6 | [native_catalog_enforcement](native_catalog_enforcement/) |
| KV7 | [procedure_contracts](procedure_contracts/) |
| KV8 | [hint_plus_enforcement](hint_plus_enforcement/) |
| KV5, E0, E1, E3, E4, "follow-up" | Capstone experiments on task success that are not part of this collection |

Labels for conditions:

| Label | Meaning |
| --- | --- |
| `AC` | ACORN's checker on its own contract form |
| `AC_LTL` | ACORN's engine on ContrAgent-style formulas |
| `CA_G` | ContrAgent's core incremental interface (`guard_before`) |
| `CA_L` | ContrAgent's `LiveEnforcer`, which re-evaluates the whole trace on every check |
| `STEP` | The tool list is rebuilt at every step and holds only the tools the contracts allow |
| `STEP+M`, `STEP_M`, `DYNAMIC` | `STEP` plus a decode-time mask on the tool name |
| `STABLE` | The full tool list at every step plus a decode-time mask on the tool name |
| `FULLINV` | The full tool list at every step, no mask |
| `FULL`, `PREFIX` | Full prefill of every prompt; exact prefix cache only |
| `PC`, `CB15`, `EPIC16`, `EPIC128` | Prompt Cache; CacheBlend, recomputing the 15% of tokens that deviate most; EPIC, recomputing the first 16 or 128 tokens of each reused part |
| suffix `_H`, `_TH` | The cached part is the conversation history; the tools and the history |
| `native`, `far`, `near` | The benchmark's own tool list; added tools from other domains; added tools that resemble the real ones |
| `NONE`, `BLOCK`, `APPEND` | No enforcement; check the finished call and refuse it; add a tool's schema at the end of the context when it becomes allowed |
| `P_BARE`, `P_GUIDE`, `P_HIDE`, `P_MASK`, `P_APPEND` | Procedure contract delivered as a bare refusal, a refusal that names the owed calls, a hidden tool, a masked tool name, an appended schema |
| `HINT`, prefix `H_` | The owed calls are stated once at the first step; the same delivery with that hint |
| `4b`, `8b` | Qwen3-4B, Qwen3-8B |
| `c1`, `c8`, `c32` | Number of concurrent request streams |

## Changes made for publication

Absolute paths of the original workstation, cloud account and instance identifiers, and names of people outside the team were replaced in every file, data included, by the placeholders `<capstone>` (the original project folder), `<runtime>` (the folder of generated environments), `<home>`, `<aws-account>`, `<instance-id>` and `<host>`. Saved `checksums.json` files identify the original bytes, so a file changed this way does not match its recorded hash; each `IMPORT_NOTES.md` lists them. Prompts and traces that quote Amazon SOP-Bench keep the upstream attribution and CC BY-NC 4.0 terms described in the [dependency notes](../../dependencies/revisions.md#official-benchmark-inputs).
