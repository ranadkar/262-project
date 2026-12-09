# Approved float32 revision

The user revised REQUEST.md to use float32 for the gates and main experiment, a 90-second per-generation stop limit, 1e-2 logit/KV tolerance, and the documented teacher-forced near-tie exception. The same sampled items, distractors, permutations, tokenizer/model revisions, seed, eager attention, masks, and recompute policy are retained.

I1/I2 compare all ten pairs' first-step logits and greedy text. I3/I4 compare float32 greedy text on ten pairs and every layer's K/V on two items (one per regime). For a text mismatch, the reference path is replayed with the common output prefix teacher-forced; the top-1 minus top-2 logit gap must be strictly smaller than ten times that pair's first-step maximum absolute logit difference. At most one such exception is permitted per gate. References are native HF generation for I1, routine A for I2, and independently compiled PIC for I3/I4. The teacher-forced prefix comes from the reference output, never from BFCL answers.

The earlier bf16 outputs, token IDs, tensors, and raw JSONL files are unchanged; their hashes are recorded in results/gates/bf16_evidence_manifest.json. Copies of the previous reports and environment are in results/gates/bf16_final_evidence/. They no longer decide current gate outcomes.
