# Dependency revisions

The following revisions come from saved run manifests. The inspected local ACORN and ContrAgent checkouts had the same SHAs, clean staged and unstaged diffs, and no relevant untracked source or commits ahead of their locally recorded remote refs. Ignored files were generated build and Python cache files.

| Dependency | Recorded revision | Availability |
| --- | --- | --- |
| [ACORN](https://github.com/yfxiao16/ACORN) | `416bf9918025e98470d99da3180fe91b3cd37ee3` | The configured remote returned “Repository not found” during import. The [recorded package and required adapters](sources/ACORN/) are included from that commit. |
| [ContrAgent](https://github.com/yfxiao16/ContrAgent) | `f4f17309a0d378591c33c5c0eec490090eca1d86` | The pinned commit was reachable via GitHub at import. Remote main had advanced to `88370a6aad25bdb0daedc652faa73af6bd120a95`. The [recorded package](sources/ContrAgent/) is included. |
| [Amazon SOP-Bench](https://github.com/amazon-science/SOP-Bench) | `f6d43858b94cf439854038101bce0eecd3e16eae` | Used by the Customer Service and Know Your Business studies. Obtain the official code and data as described below. |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | `19ff817fb25e9a1b838b1d7f9f4325f7bf9779c4` | The revision and server flags are recorded in the refund setup and experiment manifests. |

The [refund](../experiments/raj/refund_benchmark/results/environment.json), [KV control](../experiments/raj/refund_benchmark/experiment2/results/environment.json), [refund exposure](../experiments/raj/cache_friendly_exposure/results/environment.json), [Customer Service](../experiments/raj/sopbench_cache_exposure/results/environment.json), [Know Your Business](../experiments/raj/adaptive_tool_exposure/results/environment.json), [schedule ablation](../experiments/raj/adaptive_ablation/results/environment.json), and [speculation](../related/raj/contract_guided_speculation/results/environment.json) manifests record the run-level provenance. The imported per-run framework snapshots were compared with the recorded Git objects. Their runtime source matched. Each snapshot retains its license and omits generated build copies.

The original refund study, KV control, and both Know Your Business studies use local `uv` sources under `dependencies/sources/`. The refund exposure, Customer Service, and speculation studies use their original `snapshots/` sources. The KYB runner uses the exported ACORN adapter and the schedule ablation imports the KYB runner. The framework exports are ordinary licensed files. A full upstream checkout can be obtained with access to its remote and checked out at the table’s SHA. The source exports support the collected runs.

Experiment-local diffs remain with their evidence. The refund [mask-only loop diff](../experiments/raj/refund_benchmark/experiment2/loop_diff.patch), [exposure loop diff](../experiments/raj/cache_friendly_exposure/results/loop_diff.patch), and Customer Service [adapter diff](../experiments/raj/sopbench_cache_exposure/results/exposure_adapter_diff.patch) and [instrumentation diff](../experiments/raj/sopbench_cache_exposure/results/instrumentation_diff.patch) describe the study wrappers. The measured runs required no framework patch.

## Official benchmark inputs

From the collection root, obtain the pinned official package for each SOP-Bench entry point you intend to use:

```bash
for study in adaptive_tool_exposure sopbench_cache_exposure; do
  vendor="experiments/raj/$study/vendor/SOP-Bench"
  mkdir -p "${vendor%/*}"
  git clone https://github.com/amazon-science/SOP-Bench.git "$vendor"
  git -C "$vendor" checkout --detach f6d43858b94cf439854038101bce0eecd3e16eae
done
```

The schedule ablation uses the adaptive study’s checkout. Task selections, task IDs, and recorded dataset hashes are in each study’s results. Examples and traces containing official benchmark material retain the upstream attribution and CC BY-NC 4.0 terms. [Official license](https://github.com/amazon-science/SOP-Bench/blob/f6d43858b94cf439854038101bce0eecd3e16eae/LICENSE)

## Historical inference setup

The experiments use the local GGUF and CUDA server from the refund study. The [refund README](../experiments/raj/refund_benchmark/README.md) and [setup script](../experiments/raj/refund_benchmark/setup.sh) describe the original server build and model setup. The [model manifest](../experiments/raj/refund_benchmark/results/model_manifest.json) records the model repository, pinned revision, filename and SHA-256. The shell launchers resolve the model and executable in `experiments/raj/refund_benchmark/`. The speculation launcher reaches that same directory from `related/raj/`. For reanalysis of existing data, use the [offline commands](../docs/artifacts.md#offline-analysis).

## Khris’s studies

These revisions come from each study’s saved `environment.json` and README. The studies ran in a separate workspace with their own vendored framework copies, which are not included here.

| Dependency | Recorded revision | Availability |
| --- | --- | --- |
| [ACORN](https://github.com/yfxiao16/ACORN) | `416bf9918025e98470d99da3180fe91b3cd37ee3` | Same commit as the [export above](sources/ACORN/). The `acorn/` package there is byte-identical to the copy the studies used. The Amazon SOP-Bench adapters for the five domains used in the checker scaling sweep’s real-contract runs are not part of that export. |
| [ContrAgent](https://github.com/yfxiao16/ContrAgent) | `e517b35963bb405923fc627a8c3e49a8084011af` | A different commit from the export above (`f4f17309`). It was reachable on GitHub on 2026-12-09 (the repository now redirects to `SponsioLabs/ContrAgent`). |
| Amazon SOP-Bench | Hugging Face dataset `amazon/sop-bench`; the dataset revision was not recorded | Used by the approximate KV reuse, chained-reuse, tool-count scaling, parallel tool call and live vLLM studies. CC BY-NC 4.0, as above. |
| [UCSB SOPBench](https://github.com/Leezekun/SOPBench) | `8790ed74` | Used by the native-catalog, procedure-contract and hint-plus-enforcement studies. Code MIT, data CC BY 4.0. |
| BFCL | `bfcl-eval` 2026.3.23 | Used by the per-tool cache composition pilot. Apache 2.0 according to the package metadata. |
| Qwen3-4B-Instruct-2507 | `cdbee75f17c01a7cc42f958dc650907174af0554` | Hugging Face |
| Qwen3-8B | `b968826d9c46dd6066d109eabc6255188de91218` | Hugging Face |

| Study | Model and engine | Hardware |
| --- | --- | --- |
| [Checker scaling sweep](../experiments/khris/checker_scaling/environment.json) | No model; ACORN and ContrAgent in Python | Apple M5 Max, CPU |
| [Cost accounting](../experiments/khris/cost_accounting/environment.json) | No model; the Qwen3-4B tokenizer for the token classes | Apple M5 Max |
| [Live vLLM run](../experiments/khris/live_vllm_tool_lists/environment.json) | Qwen3-4B, bf16, vLLM 0.31.0 | One on-demand g6e.xlarge, L40S 48 GB |
| [Tool-count scaling](../experiments/khris/tool_count_scaling/environment.json) | Qwen3-4B and 8B, fp32, Hugging Face Transformers; latency replay on vLLM 0.31.0, bf16 | Apple M5 Max and one g6e.xlarge, L40S |
| [Approximate KV reuse](../experiments/khris/approximate_kv_reuse/environment.json), [chained-reuse errors](../experiments/khris/kv_reuse_chain_errors/environment.json) | Qwen3-4B, fp32, Transformers 5.20.2 | Apple M5 Max |
| [Per-tool cache composition pilot](../experiments/khris/per_tool_cache_composition/environment.json) | Qwen3-4B, fp32, eager attention, Transformers 5.20.2, torch 2.14.1 | Apple M5 Max |
| [MLX prefix-cache replay](../experiments/khris/mlx_prefix_cache_replay/environment.json) | Qwen3-4B, bf16, MLX-LM 0.32.0, XGrammar 0.2.8 | Apple M5 Max |
| [Parallel tool calls](../experiments/khris/parallel_tool_calls/environment.json) | No inference | Apple M5 Max |
| [Grammar mask](../experiments/khris/grammar_mask_cost/environment.json) | Qwen3-0.6B, fp16, XGrammar 0.2.8 | Apple M4, 16 GB |
| [Native-catalog enforcement](../experiments/khris/native_catalog_enforcement/environment.json) | Qwen3-4B and 8B, fp32, Transformers 5.20.2 | One g6e.xlarge, L40S |
| [Procedure contracts](../experiments/khris/procedure_contracts/environment.json), [hint plus enforcement](../experiments/khris/hint_plus_enforcement/environment.json) | Qwen3-4B, fp32, Transformers 5.20.2 | Apple M5 Max |
