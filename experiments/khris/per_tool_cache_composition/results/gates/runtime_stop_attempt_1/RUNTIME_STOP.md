# KV1 validation runtime stop, attempt 1

I2 full recomputation of live_multiple_934-191-22 / similar exceeded the 30-second generation limit. The process was stopped (exit 143). All 10 bf16 I1 outputs matched; the first five bf16 I2 outputs matched. No main generations were run. Raw evidence is in results/gates/runtime_stop_attempt_1/.

Dense eager stage-2 attention for this prompt materializes [1,32,4178,8297] scores: 2.07 GiB bf16 plus a 4.13 GiB float32 softmax, with additional live tensors. The host showed heavy swap use. No autograd graph retention was found. A follow-up implementation will release unused MPS allocator buffers between calls without changing masks, positions, token IDs, model weights, precision, or the single-pass compile/link computation.
