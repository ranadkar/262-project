# Float32 validation gates

| Gate | Text matches | Near ties | Max first-step logit difference | Max K difference | Max V difference |
|---|---:|---:|---:|---:|---:|
| I1 | 10/10 | 0 | 0.000142097473 | n/a | n/a |
| I2 | 10/10 | 0 | 0.000188827515 | n/a | n/a |
| I3 | 10/10 | 0 | 0.000110149384 | 0.0016210079193115234 | 0.006854057312011719 |
| I4 | 10/10 | 0 | 0.00020980835 | 0.003310680389404297 | 0.007218837738037109 |

All required gates pass under revised REQUEST.md §7. I0 passes all 800 variants and 12,000 tool-token comparisons; I5 passes all 34 unit tests. Raw outputs and full first-step logits are in float32/, and every KV layer difference is recorded in I3.json / I4.json.

No near-tie exception was needed. Historical bf16 files retain their recorded hashes in bf16_evidence_manifest.json.
