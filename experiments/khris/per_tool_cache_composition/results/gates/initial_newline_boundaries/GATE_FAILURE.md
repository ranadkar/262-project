# KV1 stopped: segmentation boundary gate

The experiment stopped before any Qwen inference or main generation, as required by REQUEST.md §§6.1 and 7. The immutable inputs were prepared and I0's token-slice identity passed, but the boundary-straddling threshold failed.

| Check | Observed | Required |
|---|---:|---:|
| Base items | 100 (50 per category) | 100 |
| Canonical prompts | 200 (100 per regime) | 200 |
| Canonical prompt straddling rate | 200/200 = 100% | ≤1% |
| All variants including B1–B3 | 800/800 straddle | audited additionally |
| Token slices concatenate to full IDs | exact on all 800 variants | exact on all 200 canonical prompts |
| Converter/scorer/mask unit tests | see `results/gates/unit_tests.txt` | all pass |
| Model identity gates I1–I4 | not run | main run requires all to pass |
| Main generations | 0 | prohibited after a failed gate |

The pinned Qwen tokenizer combines the character before a newline with that newline. The required boundary immediately before a tool's preceding newline bisects `>\n` at the first tool and `}\n` at later tools. The last tool/suffix boundary likewise bisects a `}\n` token. Each canonical prompt has 21 straddling tokens; all are assigned to the later segment as specified. This is the requested full-string tokenization, not separate tokenization of tool chunks.

Example: `multiple_30`, random regime, first tool boundary at character 177. Token 37 spans characters [176,178) and decodes to `>\n`, so it crosses the boundary. Token 328 spans [1275,1277), decodes to `}\n`, and crosses the next boundary at 1276.

Raw evidence: `results/gates/I0.json`; full inputs and per-variant straddle logs: `items.jsonl`; rendered segmentation: `segmentation_example.txt`. No accuracy, retention, repair, or position-effect conclusions can be drawn.

A proposed amendment is to start a tool segment at its JSON line and include its following newline. This leaves rendered prompts and token IDs unchanged but changes the segment definition, so it requires a decision to amend REQUEST.md §6.1 before proceeding. Its read-only audit is saved in `results/gates/boundary_diagnostic.json`. The diagnostic found **0/800 variants** with straddles under the proposed boundaries, with identical full-prompt token IDs. The proposal has not been applied.
