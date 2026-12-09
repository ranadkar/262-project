# KV1 implementation and execution plan

Spec: [REQUEST.md](REQUEST.md), supplied by the user as the complete experiment design.

Goal: Execute the specified frozen Qwen3 tool PIC accuracy pilot, subject to all validation and runtime stop rules.

Architecture: Deterministic BFCL preparation produces immutable prompts before model inference. One eager-attention compile/link/decode engine serves every condition; independent PIC and ordinary HF generation provide validation references. Official BFCL scoring feeds paired item-level analysis.

Global constraints: All writes stay here. Python 3.12, PyTorch/MPS, unquantized Qwen/Qwen3-4B-Instruct-2507, float32 gates and main, eager attention, seed 20261019, N=20, greedy 256-token limit. No main inference before I0–I5 pass; stop and report any generation exceeding 90 seconds.

- [x] 1. Freeze dependencies, model/embedding revisions and official data; test recursive converter and official scoring (five conversion entries, ten gold and ten corrupt calls).
- [x] 2. Build 100 base items × two padding regimes, canonical and three shuffled permutations; segment full-string tokenization, audit I0 and straddles, save all inputs before inference.
- [x] 3. Test and implement compile masks, local positions, exact link masks, permanent stale-entry blocking, greedy decoding, independent PIC, and identity gates.
- [x] 4. Execute I0–I5 and persist raw results. Stop with GATE_FAILURE.md if any gate fails; report runtime stop separately if triggered.
- [ ] 5. Only with passing gates, run/resume all 1,400 generations with validated provenance; score every result and preserve raw outputs and first-token distributions.
- [ ] 6. Compute retention/10,000-bootstrap CIs, rescues, B noise, exact McNemar, failures, token fidelity, category splits and regime/pooled tables. Write the specified research answers and limitations only when supported by completed data.

Review focus: token boundary ownership; distinguishing global cache indices from local RoPE positions; stale recompute copies at every decode step; official optional/possible-answer semantics; preventing stale or incomplete gate evidence from authorizing main inference.

Execution: inline in the user-authorized folder. No git repository exists, so git-specific worktree and commit steps do not apply. REQUEST.md already fixes the design and requests execution; further design approvals would repeat authorization. Track evidence in PROGRESS.md.
