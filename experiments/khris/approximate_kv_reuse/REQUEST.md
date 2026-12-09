# KV2: Training-free KV reuse when ACORN contracts change the tool list

Spec written 2026-10-26, before any model inference. The user chose this direction
after KV1 (see `../../AGENTS.md` §2) and asked for the default design without further
questions. The design calls below were mine (the assistant's); each is marked **[call]**.

## 1. Question

ACORN masks the tool list at every step: the model sees only the tools the contract
monitor still admits. Qwen's chat template renders tools in the system message, ahead of
the conversation, so every change to the list invalidates the prefix cache for the whole
history behind it. Can the training-free compositional methods (**Prompt Cache**,
**EPIC**, **CacheBlend**) reuse the stale KV and keep the agent's next tool call unchanged?
What does each cost compared with (a) recomputing everything and (b) the industry default
of a stable full tool list plus a decode-time tool-name mask?

Sub-questions:

1. **History staleness.** If the tool block is recomputed exactly but the history KV comes
   from the previous step (computed under the old tool list, then re-rotated to its new
   positions), how often does the next call change?
2. **Tool modules.** Does also composing the tool block from per-tool cached modules
   (the full Prompt Cache layout, the KV1 setting) make it worse?
3. **Repair.** How much do EPIC (recompute the first k tokens of each reused chunk) and
   CacheBlend (recompute the r% of reused tokens whose layer-0 KV deviates most) recover,
   and at what recompute cost?
4. **Against the default.** Is the stable list plus mask both cheaper and closer to
   ACORN's own behavior?

## 2. Fixed setup

| Item | Value |
|---|---|
| Model | `Qwen/Qwen3-4B-Instruct-2507`, revision `cdbee75f17c01a7cc42f958dc650907174af0554` (same as E3/E5/KV1) |
| Precision | float32, no quantization (KV1 showed bf16 noise flips greedy near-ties) |
| Hardware | Apple M5 Max, 48 GB, MPS |
| Implementation | Own layer-by-layer forward over the HF Qwen3 weights, so that cache contents, positions and partial recomputation are explicit. Gate G1 checks it against HF. **[call]** |
| Decoding | Greedy, `max_new_tokens=256`, stop at `<|im_end|>` |
| Agent | ACORN `416bf99`, condition `acorn`, `mask_granularity=step`, SOP in the prompt; ContrAgent `e517b35`. Both unmodified. |
| Data | Amazon SOP-Bench packs from the Hugging Face release (`amazon/sop-bench`), labeled split (`test_set_with_outputs.csv`). Not redistributed; stored outside iCloud under `.runtime/sopbench`. |

**Domains [call].** Use the five ACORN domains that (i) pass ACORN's own test suite on the
HF pack release and (ii) average three or more model calls per task in ACORN's published
runs: `aircraft_inspection`, `content_flagging`, `customer_service`, `patient_intake`,
`warehouse_package_inspection`. Excluded: `dangerous_goods` (about 1 model call, so
nothing to reuse); `email_intent`, `know_your_business`, `video_annotation` and
`video_classification` (ACORN's tests fail on the HF pack release, which differs from
the release ACORN was built on).

## 3. Phase A: reference trajectories

Run ACORN with Qwen3-4B (FULL prefill, greedy) on the first **12 labeled rows** of each
domain **[call]**. Log every neural decision: system text, neutral message list, admissible
tool schemas (exactly what ACORN passed to the model), the full tool inventory, prompt
token IDs, generated text, and parsed calls. Also record task success (ACORN's grader)
and ACORN's audit. Phase A is the behavioral reference. It is not a result about
Qwen3-4B's SOP-Bench ability (n is too small for that).

## 4. Phase B: per-decision replay (teacher-forced history)

Evaluate every decision `t` that has a previous model call `t-1` in the same episode.
History up to `t` is the reference trajectory's. Prompt layout:

`S` (system prefix through `<tools>\n`) · `T_t` (one JSON line + `\n` per admissible tool)
· `H` (from `</tools>` to the end of prompt `t-1`) · `D_t` (the new turns + generation prompt)

The stale cache is the exact FULL cache of prompt `t-1`.

| ID | Condition | What is reused | Repair |
|---|---|---|---|
| FULL | Admissible list, full prefill | nothing | n/a (reference) |
| PREFIX | Admissible list, exact prefix cache | longest common token prefix with prompt `t-1` | none needed; output = FULL by construction (cost only) |
| STABLE | Full inventory in the prompt, tool-name decode mask to the admissible set | exact prefix cache | none (cost from the common prefix with the previous stable prompt) |
| SHUF | FULL with the admissible tools in a different order | nothing | noise band (only when there are ≥2 admissible tools) |
| PC_H | `S` exact, `T_t` recomputed, `H` stale and re-rotated | `H` | none (Prompt Cache style) |
| EPIC16_H / EPIC128_H | as PC_H | `H` | recompute the first 16 / 128 tokens of `H` |
| CB15_H | as PC_H | `H` | CacheBlend: layer 0 recomputed for all of `H`; top 15% by layer-0 K+V deviation recomputed at layers 1–35 |
| PC_TH | `S` exact, each tool line from a per-tool module (computed after `S` alone), `H` stale | `T_t` + `H` | none (full Prompt Cache layout) |
| EPIC16_TH | as PC_TH | `T_t` + `H` | first 16 tokens of every reused chunk |
| CB15_TH | as PC_TH | `T_t` + `H` | CacheBlend over all reused tokens |

All reused keys are re-rotated (RoPE) to their actual position, so composition differs
from FULL only in missing or stale attention, not in position IDs **[call]**. `D_t` is
always recomputed fresh, including the previous assistant turn. That is slightly
conservative on cost and slightly favorable on fidelity. Staleness is one step only: the
stale cache is an exact FULL cache, not a cache that was itself composed. That is the
best case for reuse.

## 5. Metrics

- **Fidelity (primary):** the parsed next call (name + canonical args) equals FULL's.
  Failure categories: `same_name_diff_args`, `diff_admissible_name`, `inadmissible_name`,
  `no_call`, `parse_error`. Also exact text equality and first-divergence token index.
- **Cost (primary):** prefill compute in token-layer units divided by the 36 layers
  (= "token-equivalents"), counting everything that is recomputed, including CacheBlend's
  layer-0 pass over all reused tokens. Also tokens reused and prompt length. Wall-clock
  time for this unoptimized implementation is logged but is secondary.
- **Uncertainty:** cluster bootstrap over episodes (5,000 resamples, seed 20261026) for
  fidelity rates; exact McNemar against FULL is not meaningful (FULL is the reference),
  so report Wilson intervals as well.

## 6. Gates (stop and report if any fails)

- **G1 engine:** on 3 real Phase A prompts, last-position logits from the custom forward
  match HF `model(...)` within 1e-2 max abs (fp32), and greedy text matches HF `generate`.
- **G2 rotation:** keys computed at positions `p` and re-rotated by `d` match keys computed
  directly at `p+d` within 1e-3.
- **G3 exact composition:** when the stale cache comes from the same tool list (no
  change), PC_H, EPIC and CB reproduce FULL's greedy text on 3 prompts. CB with r=100% and
  EPIC with k=|H| reproduce FULL with a changed list.
- **G4 alignment:** for every evaluated decision, `S` and `H` token IDs in prompt `t` equal
  those in prompt `t-1` and every segment boundary is a token boundary. Failing decisions
  are excluded and counted, not silently repaired.

## 7. Phase C (if time permits): closed loop

Run whole ACORN episodes where every model call after the first uses the best
compositional method, with the cache carried forward, and compare task success and
fidelity of the trajectory against Phase A. Report as exploratory.

## 8. Non-goals

No serving-engine latency claims (HF eager on MPS, fp32). No claims about Qwen3-4B's
SOP-Bench accuracy. No training or adapters. No changes to ACORN or ContrAgent.
