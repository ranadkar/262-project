# KV1 stopped at I2: full recomputation does not preserve bf16 greedy output

I0 passes under the user-approved segmentation rule, including zero straddles across all 800 variants and 12,000 exact per-tool comparisons across canonical/B1/B2/B3 orderings. I5 unit tests pass. The model validation process stopped at the first failing I2 comparison, as required by REQUEST.md §7; no main-run generations were started.

| Gate | Observed status |
|---|---|
| I0 | Passed: full token reconstruction, zero straddles, per-tool order invariance |
| I1 | bf16 text identity 10/10; float32 logit check not run, so the complete gate is not yet passed |
| I2 | bf16 text identity 5/6 completed comparisons; sixth differs; four remaining comparisons and float32 checks not run |
| I3 / I4 | Not run after I2 failure |
| I5 | Passed; current unit suite: 31 tests |
| Main run | 0 / 1,400 generations |

Failing prompt: `live_multiple_934-191-22`, `similar` regime, 4,216 tokens. The two methods selected the same function, but diverged at generated token index 15 (zero-based): A generated `province`, whereas full recomputation generated `avg` as its first argument name. Later argument sets also differ.

Condition A:

```json
{"name":"get_service_providers","arguments":{"province_id":1,"district_name":"Chatuchak","start_available_date":"2024-03-22 00:00:00","avg_rating":4.5,"is_excellent":true}}
```

C compile mask plus recomputation of all tool tokens:

```json
{"name":"get_service_providers","arguments":{"avg_rating":4.5,"province_id":1,"district_name":"Chatuchak","start_available_date":"2024-03-22 00:00:00","end_available_date":null}}
```

Both outputs fail the official BFCL argument checker for this item, but gate I2 requires identical greedy text independently of scoring. Their first generated token is identical (`<tool_call>`); the maximum absolute first-step logit difference is 0.8125 in bf16. I1's reported maximum bf16 first-step difference across its ten comparisons is 1.25; no threshold was specified for bf16 logits. No float32 comparison was run after this failure, so the cause has not been established: these results cannot distinguish numerical sensitivity from a model/cache implementation problem.

Raw outputs, token IDs, and first-step logit tensors:

- `results/gates/bf16/I2/05_live_multiple_934-191-22_similar_A.json` and `.pt`
- `results/gates/bf16/I2/05_live_multiple_934-191-22_similar_full_recompute.json` and `.pt`
- `results/gates/I2.json`, `I2_raw.jsonl`, and `suite.json`

An earlier execution hit the 30-second limit on this same full-recompute validation call under memory pressure. That process was stopped and its evidence archived in `results/gates/runtime_stop_attempt_1/`. Releasing unused MPS buffers between calls allowed the retry to finish under the watchdog, exposing the output mismatch above. Masks, positions, token IDs, precision, weights, and sampling were not changed to obtain a passing result. The strict output-identity criterion has not been relaxed.
