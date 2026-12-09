# E5: actual MLX prompt-cache replay

Prerequisite: E3 and E4 report completion markers exist. Compare dynamic tool definitions against fixed definitions plus an external XGrammar mask on the same Qwen3-4B checkpoint. Use MLX-LM's actual LRUPromptCache and KVCache, batch=1, unquantized weights/KV.

Four one-factor workloads: 32 tools/8192 context tokens, 8/8192, 128/8192, 32/2048. Context tokens describe the common history block; actual total prompt tokens include tool schema/chat template. Schemas precede context so changing them can invalidate subsequent history caching.

Each condition/workload has 20 independent cold cache requests, freshly constructed LRU and grammar compiler, and 100 warm requests. Warm replay starts from an evaluated cache snapshot of the previous round. Fetch/clone/trim is measured; snapshot insertion is preparation. Each replay uses identical history and a unique current-round nonce. Alternating availability removes odd/even tool names except tool_000, which remains legal. Dynamic prompts list currently available tools; stable prompts list all tools. The current request and prior scripted return are identical across conditions.

Instrument actual fetch suffix length, per-layer offsets, model-call input sizes and cache bytes. These prove actual cache use rather than relying on textual prefix estimates. Cold emptiness and warm contents are asserted per measurement. Record synchronized model prefill, TTFT, token mask work, grammar compilation misses/hits, one-call decode and end-to-end time. Force the same legal canonical output token sequence using a replay sampler; all tokens must pass the grammar. Model logits are computed for each token. This isolates systems cost and does not estimate LLM task quality.

Cold model weights and Metal kernels remain resident; cold refers to KV/grammar cache. Warm snapshots are engine KV state, not a production request scheduler. Save raw events, fixture tokens, cache counters, environment, checks and report. Only claim MLX behavior on this machine, not vLLM/SGLang or concurrent serving performance. Randomize paired condition order with a fixed seed; failures are retained and fail completion gates.
