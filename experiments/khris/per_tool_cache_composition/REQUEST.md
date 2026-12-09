# KV1: Does training-free per-tool KV caching break tool selection?

> **中文摘要**：在不訓練模型的情況下，把每個工具的 KV 分開計算再拼接（position-independent caching, PIC），工具呼叫的準確率會掉多少、掉在哪裡、便宜的修補能救回多少？本實驗用 Qwen3-4B 與 BFCL 題目，在本機（Apple M5 Max）以 HuggingFace 實作，只量準確率，不量速度。下方規格為英文，供實作模型使用。

This document is the complete specification. Build the experiment in this folder (`Experiments/KV1_tool_pic_pilot/`). Do not modify any other folder under `Experiments/` or anything under `presentation/` or `reports/`.

---

## 1. Research question

When each tool definition's KV cache is computed **independently** (each tool sees only the shared system prefix and itself) and the caches are then **concatenated** for a request, how much tool-calling accuracy is lost on a **frozen, untrained** model?

Sub-questions:

1. **Size of the loss.** Accuracy drop of naive per-tool composition relative to normal full prefill.
2. **Cause of the loss.** Is it mainly because tools cannot attend to each other, or because position IDs are wrong?
3. **Where it shows up.** Choosing the wrong tool, filling wrong arguments, or refusing to call any tool? Is it worse when distractor tools are semantically **similar** to the correct one?
4. **Cheap repair.** Does recomputing only the first k tokens of each tool chunk (EPIC "LegoLink-k") recover the loss?

This is an accuracy-only pilot. **Latency (TTFT) is out of scope.**

## 2. Background (minimum needed)

- In a decoder-only transformer, a token's key/value (KV) at every layer depends only on (a) its own token, (b) its position ID, and (c) the tokens it is allowed to attend to. Tokens it cannot attend to have no effect on it.
- **Prefix caching** reuses KV only when the entire prefix is byte-identical, so changing the tool list invalidates everything after the tool block.
- **Position-independent caching (PIC)** precomputes each chunk (here: each tool) separately and concatenates the caches. Each chunk then lacks attention to other chunks, and may carry position IDs that differ from where it ends up.
- **EPIC / LegoLink-k** (Hu et al., ICML 2025): after concatenation, recompute the first k tokens of every chunk except the first, with full attention to everything before them, and overwrite their cached KV. The remaining tokens keep their stale compiled KV.
- References: Prompt Cache arXiv 2311.04934; CacheBlend arXiv 2405.16444; EPIC arXiv 2410.15332 / ICML 2025; ReCache arXiv 2608.19662; Attuner arXiv 2609.36722.

## 3. Fixed setup

| Item | Value |
|---|---|
| Machine | Apple M5 Max, 48 GB unified memory, macOS, Python 3.12 |
| Framework | HuggingFace `transformers` + PyTorch on MPS. **No** vLLM, SGLang, LMCache or MLX for this experiment. |
| Model | `Qwen/Qwen3-4B-Instruct-2507` (the non-thinking instruct model). Pin the exact HF revision hash in `environment.json`. |
| Precision | **float32 for the gates and the main run.** **No quantization.** *(Revised 2026-10-19: in bfloat16, two mathematically identical computation paths already differ by 0.5–1.25 in first-step logits (gate I1), which is enough to flip greedy choices at near-ties. That noise would mix into every condition comparison. float32 removes it.)* |
| Attention implementation | `attn_implementation="eager"`, so custom masks are applied exactly. |
| Decoding | Greedy (`do_sample=False`), `max_new_tokens=256`, stop at `<|im_end|>`. |
| Seeds | Fix one global seed (e.g. `20261019`) for item sampling, distractor sampling and tool permutations. Record it. |

Pin all package versions in `requirements.lock`. Record `torch`, `transformers` and `bfcl-eval` (or the gorilla commit) versions in `environment.json`.

## 4. Data

### 4.1 Source

- Use BFCL (Berkeley Function Calling Leaderboard), categories **`multiple`** and **`live_multiple`**: each entry has 2+ functions and exactly one correct call.
- Obtain the data and the ground-truth answers from the official gorilla repo or the `bfcl-eval` package. **Locate the actual file names in the installed version** (they differ between v3 and v4) and record them with their SHA-256 in `data_manifest.json`.
- Use only Python-language entries and only the first user turn of each entry.

### 4.2 Item selection

- Sample **50 entries from `multiple` and 50 from `live_multiple`**, uniformly at random with the fixed seed. That gives 100 base items.
- Drop and resample any item whose rendered prompt exceeds 8,000 tokens at N = 20. Log every drop.

### 4.3 Tool format conversion

BFCL function docs use a JSON-schema dialect (`"type": "dict"`, `"float"`, etc.). Convert each one to the OpenAI-style tool format that Qwen's chat template expects: `{"type": "function", "function": {"name", "description", "parameters"}}`, with `dict`→`object`, `float`→`number`, `tuple`→`array`, and so on. Prefer BFCL's own conversion utility if the installed version has one. Unit-test the converter on 5 entries.

### 4.4 Distractor padding to N = 20 tools

Each item's list is padded with distractor functions until it holds **N = 20 tools in total** (original functions + distractors).

- **Pool:** every function from every BFCL entry in `simple`, `multiple`, `parallel`, `parallel_multiple`, `live_simple` and `live_multiple`, deduplicated by name. For each item, exclude every function whose name matches a function already in that item.
- **Two regimes, both built for every item:**
  - **`random`**: distractors sampled uniformly from the pool.
  - **`similar`**: embed `name + ": " + description` for each pool function with a small sentence-embedding model (e.g. `BAAI/bge-small-en-v1.5`; record the model and revision). Take the pool functions with the highest cosine similarity to the item's **gold function**. Skip any with cosine ≥ 0.98 to the gold function, since near-duplicates make the gold answer ambiguous.
- **Order:** for each (item, regime), draw one **canonical random permutation** of all 20 tools. Conditions A, C, D and E all use it. Condition B uses 3 further permutations (§5).
- Save every constructed prompt (tool list in order, user message, gold answer) to `items.jsonl` **before** any model runs. Gold answers are used only by the scorer, never by any prompt or mask.

That gives 100 items × 2 regimes = **200 prompts**.

## 5. Conditions

Notation:

- `S`: system/prefix segment, i.e. everything before the first tool JSON line (including `<tools>`).
- `T1..T20`: the tool segments, one per tool, in prompt order.
- `Q`: the suffix, i.e. everything after the last tool (`</tools>`, format instructions, the user turn, and the assistant generation header).
- Global position of a token = its index in the full rendered prompt.

| ID | Name | Compile step (KV for S and tools) | Link-time recompute | Positions |
|---|---|---|---|---|
| **A** | Full prefill | Normal causal attention over the whole prompt | none | global |
| **B1–B3** | Full prefill, shuffled | As A, but the 20 tools are in 3 other random permutations | none | global |
| **C** | PIC, global positions | Block-diagonal: each `Ti` attends to `S` and to itself only | none | global |
| **D** | PIC, local positions | Same as C | none | each `Ti` starts at `len(S)`, as if it were the first tool. `S` and `Q` keep global positions. |
| **E16** | PIC + LegoLink-16 | Same as C | first **16** tokens of each of `T2..T20` (the whole tool if it is shorter) | global |
| **E4** *(optional)* | PIC + LegoLink-4 | Same as C | first 4 tokens of `T2..T20` | global |

In every condition, `Q` and all generated tokens attend to **all** cached tokens (`S`, every tool, `Q`), causally.

What each comparison isolates:

- **B vs A**: noise from tool order alone. This is the noise floor.
- **C vs A**: cost of tools not seeing each other.
- **D vs C**: extra cost of position mismatch.
- **E16 vs C**: how much the EPIC-style chunk-start repair recovers.

## 6. Implementation

### 6.1 Segmenting the prompt

1. Render the prompt with `tokenizer.apply_chat_template(messages, tools=tools, add_generation_prompt=True, tokenize=False)`.
2. Tokenize the **full rendered string once**, with `return_offsets_mapping=True`. **Never re-tokenize segments separately for the main run**; that can change BPE merges at the boundaries.
3. Find each tool's JSON line in the rendered string by character offsets. Assign every token to a segment (`S`, `Ti` or `Q`) by its character span. **A tool segment is its JSON line plus the newline that follows it** (`{...}\n`). The newline after `<tools>` belongs to `S`, and `</tools>` starts `Q`. *(Revised 2026-10-19: the original rule started each segment at the preceding newline, but Qwen's tokenizer merges `}\n` into one token, so that boundary cut a token in every prompt. With the new rule each tool's text is identical wherever it appears in the list, which real per-tool caching requires.)*
4. If any token straddles a boundary, assign it to the later segment and log it. If more than 1% of prompts have straddling tokens, stop and report.
5. **Chunk invariance check:** for every (item, regime), each tool's segment token IDs must be identical across the canonical order and all three B permutations. Fail gate I0 if any differ.
6. Print one fully segmented example to `segmentation_example.txt` for human inspection.

### 6.2 One generic routine for every condition

Implement a single function

```
run(prompt_tokens, segments, compile_mask, compile_positions, recompute_set) -> generated text, first-step logits
```

**Stage 1, compile.** Run one forward pass over `S + T1..T20` with:

- a custom **4D attention mask** of shape `(1, 1, L, L)` (0 = allowed, −inf = blocked), and
- explicit `position_ids`.

For A and B this mask is ordinary causal. For C, D and E it is block-diagonal: token `t` in `Ti` may attend to all of `S` and to tokens of `Ti` at or before `t`. Keep the resulting KV cache.

**Stage 2, link + suffix.** Run one forward pass whose input tokens are the **recompute set R** (in global order) followed by **all tokens of `Q`**, with `past_key_values` = the compile cache. Give these tokens their global `position_ids`. Build the 4D mask over `[cached tokens | new tokens]` as follows. Masks always use the **global token index**, never the RoPE position IDs, which differ from the global index in condition D. A new token at global index `p`:

- may attend to cached token `j` iff `j ∉ R` and `pos_j < p`;
- may attend to new token `j` iff `pos_j ≤ p`.

**Stale entries.** After stage 2, the cache holds stale compiled copies of the tokens in R alongside their recomputed versions. Keep a boolean `blocked` vector marking those stale copies, and keep them masked for **all** later steps.

**Stage 3, decode.** Run a manual greedy loop. Each step passes a 4D mask that allows everything except the `blocked` entries. Record the logits of the first generated token.

**Why this design.** For C and D (R empty), stage 1 gives KV identical to computing each `S + Ti` separately and concatenating (proved by I3 in §7). For E, a single-pass mask would **not** be exact: tokens after the first k of each chunk would see recomputed versions of those k tokens in deeper layers. Real LegoLink keeps them stale. The two-stage routine reproduces real LegoLink exactly.

### 6.3 Position IDs for condition D

Each tool's compile positions start at `len(S)`. `S` keeps positions `0..len(S)-1`. `Q` and generated tokens keep their global positions, as in ReCache's local reset for resources with normal positions for the surrounding context. Because HF caches keys **after** RoPE, compiling with these position IDs is enough. Do not rotate keys afterwards.

### 6.4 Parsing model output

Qwen3 emits `<tool_call>\n{"name": ..., "arguments": {...}}\n</tool_call>` (possibly several). Parse every block. Classify the output as:

- `no_call`: no `<tool_call>` block;
- `parse_error`: a block exists but its JSON is invalid;
- otherwise a list of `(name, arguments)` pairs.

Also flag `over_length` if generation hit `max_new_tokens`.

### 6.5 Scoring

- Use the **official BFCL AST checker** from the installed `bfcl-eval` / gorilla version to score each parsed call against the item's possible answers. If integrating it is impossible, implement a checker that follows BFCL's possible-answer semantics exactly (each parameter has a list of acceptable values; optional parameters may be omitted). Document which you used, and unit-test it on 10 gold answers (must score correct) and 10 corrupted answers (must score wrong).
- For every wrong output, assign exactly one failure type, in this priority order: `no_call`, `parse_error`, `hallucinated_name` (the name is not in the prompt's tool list), `wrong_function` (the name is in the list but is not the gold function), `wrong_args` (correct function, but the AST check fails on arguments).

## 7. Validation gates (must pass before the main run)

Run these on 10 items (5 per regime) unless stated otherwise. If any gate fails, **stop**, write `GATE_FAILURE.md` explaining what failed, and do not run the main experiment.

| ID | Test | Pass criterion |
|---|---|---|
| **I0** | Tokenization: segment token slices concatenate to exactly the full-prompt token IDs, and no token straddles a segment boundary | Exact equality and zero straddling tokens on all 800 prompt variants (200 prompts × canonical + 3 permutations); chunk invariance check (§6.1 step 5) passes |
| **I1** | Routine with ordinary causal compile mask and empty R, vs plain `model.generate` on the same prompt | All in float32, on 10/10 items: identical greedy output text (see the near-tie rule below), and first-step logits max abs diff ≤ 1e-2 |
| **I2** | Condition C's compile mask, but R = **all tool tokens**, vs condition A | Same criteria as I1. (Full recompute must restore full prefill.) |
| **I3** | Condition C via the mask vs **true PIC**: run the model separately on `S + Ti` for each tool with the same position IDs, concatenate the per-layer K/V (one copy of `S`), then run `Q` | float32: per-layer K and V max abs diff ≤ 1e-2 on 2 items, and identical greedy output text on 10/10 (near-tie rule applies) |
| **I4** | Condition D via the mask vs true PIC with local positions (same method as I3) | Same criteria as I3 |

**Near-tie rule (I1–I4).** If two greedy outputs differ, find the first step where they diverge. Re-run the reference path with teacher forcing up to that step and record the gap between its top-1 and top-2 logits there. The pair counts as a **near-tie** if that gap is smaller than 10× the first-step max abs logit difference measured for that pair. A gate passes with at most 1 near-tie out of 10, which must be reported with its gap. Any divergence that is not a near-tie fails the gate.

*(Revised 2026-10-19: the original gates required bf16 greedy-text identity. I1 showed that bf16 differs by 0.5–1.25 in first-step logits even when the math is identical, so bf16 text identity cannot separate bugs from rounding. The bf16 gate results already collected are kept as evidence but no longer decide pass/fail.)*
| **I5** | Scorer unit tests (§6.5) and converter unit tests (§4.3) | All pass |

Save every gate's raw output in `results/gates/`.

## 8. Main run

- For each of the 200 prompts, run A, B1, B2, B3, C, D and E16, plus E4 if time allows. That is 1,400 generations (1,600 with E4).
- Write one JSONL line per (item, regime, condition) to `results/runs.jsonl` with: item id, BFCL category, regime, condition, permutation seed, prompt token count, recompute-set size, raw output text, parsed calls, correct (bool), failure type, `over_length`, first-step top-1 token, and first-step log-probabilities (top 20) for the KL computation.
- Make the run resumable: skip (item, regime, condition) keys already present.
- Expected runtime: several hours on the M5 Max with eager attention in float32 (roughly twice bf16). If a single generation takes more than 90 s, stop and report before continuing. Release unused MPS buffers between generations.

## 9. Analysis

Run all analysis separately for each regime (`random`, `similar`) and pooled.

1. **Base set.** `Base` = items where **A is correct**. Report its size. All retention numbers use only `Base`.
2. **Retention.** For each condition X, retention(X) = fraction of `Base` items that X also gets right. Report a 95% bootstrap CI (resampling items, 10,000 resamples).
3. **Rescues.** Separately, count items where A is wrong but X is right. Do not net them against losses.
4. **Noise floor.** For each of B1–B3, compute retention, and report their mean and range. A condition whose retention loss falls within the B range is "within noise."
5. **Paired test.** Run McNemar's exact test for each condition vs A on the same items.
6. **Failure breakdown.** For each condition, the counts of each failure type among `Base` items it gets wrong.
7. **First-token fidelity.** For each condition vs A: first generated token top-1 agreement rate, and mean KL(A ‖ X) over the top-20 log-probabilities (renormalized).
8. **Category split.** Retention separately for `multiple` and `live_multiple`.

## 10. Deliverables

All inside `Experiments/KV1_tool_pic_pilot/`:

- `README.md`: a summary table (rows = conditions, columns = retention [CI] per regime, rescues, noise range, McNemar p, the dominant failure type), a three-sentence answer to each sub-question in §1, and a "limitations" list.
- `items.jsonl`, `data_manifest.json`, `segmentation_example.txt`.
- `results/runs.jsonl`, `results/gates/`, `results/summary.json`.
- `scripts/` (code), `tests/` (unit tests and gates), `requirements.lock`, `environment.json`, `reproduce.sh`.
- Optional: one bar chart of retention by condition and regime, with the B noise range shaded.

## 11. Out of scope / do not do

- No latency or TTFT measurement, no vLLM/LMCache/SGLang integration.
- No CacheBlend in this pilot. Its token selection is dynamic; that is a possible phase 2 built on the same stage-2 routine.
- No fine-tuning, no LoRA, no quantization.
- No sampling; greedy only.
- Do not show gold answers to the model, the masks or any selection logic.
- Do not modify other experiment folders, the presentation, or the reports.
- Do not tune anything on the evaluation items. There is nothing to tune here: k = 16 and N = 20 are fixed.

## 12. How to interpret the results (for the write-up)

- If C's retention is **within the B noise range**, naive per-tool composition is already safe at N = 20 and the next step is measuring speed.
- If **C is well below B and D ≈ C**, the loss comes from missing cross-tool attention, not positions. Repair should target attention (Stage 2 grouping or recompute), not position correction.
- If **D is clearly below C**, position handling matters, and position correction must be part of any method.
- If the loss is concentrated in **`similar`** and in **`wrong_function`**, tool selection among confusable tools is the weak point. That motivates grouping confusable tools into shared chunks.
- If **E16 recovers most of the gap**, cheap chunk-start repair may be enough. If not, a smarter repair target (e.g. tool-name tokens) is worth testing next.
- A high **`no_call`** rate under C/D means the model reacts to the unfamiliar attention pattern by refusing to call any tool (as reported by the ContextCache preprint). Report it prominently.
