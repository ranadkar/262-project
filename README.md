# CS 262A · Runtime verification for tool-using LLM agents

This collection records Raj’s and Khris’s experiments on how runtime verification, tool exposure, and KV-cache reuse affect the latency and correctness of tool-using LLM agents. Start with the [findings](findings.md) for results tied to saved measurements.

| Study | Where to start |
| --- | --- |
| Refund controller comparison | [Baseline, ContrAgent, and full ACORN](experiments/raj/refund_benchmark/README.md) |
| Refund KV reuse and mask-only control | [Experiment 2](experiments/raj/refund_benchmark/experiment2/README.md) |
| Refund schema exposure and prompt placement | [Eight-tool primary study](experiments/raj/cache_friendly_exposure/README.md) and [24-tool exploratory extension](experiments/raj/cache_friendly_exposure/report.md#exploratory-24-tool-extension) |
| SOP-Bench Customer Service | [Cache-preserving tool exposure and cache-disabled control](experiments/raj/sopbench_cache_exposure/README.md) |
| SOP-Bench Know Your Business | [Adaptive tool exposure](experiments/raj/adaptive_tool_exposure/README.md) and [later turn-schedule ablation](experiments/raj/adaptive_ablation/README.md) |
| Capstone extension | [Contract-guided speculative tool execution](related/raj/contract_guided_speculation/README.md) |
| Cost of the contract check | [Checker scaling sweep](experiments/khris/checker_scaling/README.md): one check against contracts, trace length and tool count, ACORN and ContrAgent |
| Where the time of a decision goes | [Cost accounting from saved logs](experiments/khris/cost_accounting/README.md) |
| Changing and stable tool lists on vLLM | [Live vLLM run](experiments/khris/live_vllm_tool_lists/README.md) with the prefix cache on and off, and the earlier [tool-count scaling study](experiments/khris/tool_count_scaling/README.md) |
| Approximate KV reuse | [Prompt Cache, CacheBlend and EPIC on changing tool lists](experiments/khris/approximate_kv_reuse/README.md), [chained-reuse errors](experiments/khris/kv_reuse_chain_errors/README.md), and the [per-tool composition pilot](experiments/khris/per_tool_cache_composition/README.md) |
| Other studies by Khris | [Index](experiments/khris/README.md) |

The original refund write-up is available as [Typst source](docs/refund_benchmark/main.typ) and [compiled PDF](docs/refund_benchmark/main.pdf). See the [framework and dataset revisions](dependencies/revisions.md) for pinned sources and runtime setup, and the [artifact notes](docs/artifacts.md) for trace archives, offline analysis, and omissions.

## Check the saved results

From the collection root, run `python3 docs/verify_findings.py` for Raj’s studies and `python3 docs/verify_findings_khris.py` for Khris’s. The scripts recompute headline aggregates from the saved records and check them against the archived tables. No model or third-party Python packages are required.

## Add a contribution

Add your work under `experiments/<their-name>/<study>/`. Give each distinct study a directory or clearly named phase and link it here. Record how it ran, including revisions, configuration, task selection, seeds and repetition counts. Preserve compact per-episode and per-request evidence, analysis code, useful plots, and separate pilot and control outputs. Link supported results to their evidence in [findings.md](findings.md). Keep private inputs, credentials, models, and generated environments local.
