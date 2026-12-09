# Approved segmentation amendment

The user approved the following rule after the original boundary gate failed: each tool segment is its JSON line plus the following newline; the newline after `<tools>` belongs to S; `</tools>` starts Q. I0 additionally requires each tool's segment token IDs to match across the canonical order and B1, B2, B3.

REQUEST.md §6.1 and I0 were updated to record that instruction. All existing sampled items, tool padding, permutations, rendered strings, and full-prompt token IDs were preserved. Only segment ownership and its boundary logs changed. Original failed evidence is retained under `results/gates/initial_newline_boundaries/`; the original items file is in `.runtime/archives/`.

Re-run I0 passed on all 200 canonical prompts and 800 variants: zero straddles, exact full-token reconstruction, and 12,000 matching per-tool comparisons. The new per-tool hashes and item/spec hashes are in `results/gates/I0.json`.
