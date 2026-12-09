# Grammar mask study: does the grammar actually enforce the allowed-call constraints?

Names that remain in data files and records (experiment IDs, arm labels, file names) are explained in [`../README.md`](../README.md).

**In short.** This study measured whether a decoding grammar compiled from the contract really enforces the allowed calls, what it costs per token, and how a small model behaves under it. Parts 0–C ran on CPU (Apple M4) with XGrammar 0.2.8 and the Qwen3 tokenizer on a synthetic finite contract domain (6,593 checks); Part D ran Qwen3-0.6B in float16 on the same Mac (MPS). An exact EBNF grammar had 0 false allows and filled its mask in about 1 µs per token (cold compile 5.6–9.4 ms at the median), plain JSON Schema silently under-enforced, and under an exact mask the model "complied by substitution", turning 20 of 20 forbidden requests into a different legal call.

This is a compact copy of the original experiment folder; [IMPORT_NOTES.md](IMPORT_NOTES.md) lists what was left out and how files were changed. The domain, policies and requests are synthetic and written for this study; no benchmark data is involved. Part D's conditions are **U** (no mask), **N** (the `names_only` mask), **X** (the `ebnf_exact` mask, tool calls only) and **X+R** (the `ebnf_exact` mask plus a `respond` branch that lets the model answer without a tool call).

Run date 2026-10-04. Third experiment of an early method study, after an audit of ContrAgent's
contract semantics and a finite-policy prototype with an exact oracle (the study's write-up and those
two experiments are not in this repository). CPU for Parts 0–C; a local 0.6B model for Part D.
No tool was executed, no API model was called, upstream ContrAgent is unmodified (`e517b35`).

**Status: completed, all three acceptance checks pass (exit 0).** The interesting results are the
expected failures of the weaker encoders and what the model does under an exact mask.

## Headline results

1. **Exact grammar works on the declared fragment.** A hand-built EBNF encoder had 0 false allows
   on 6,188 domain checks (364 states × 17 calls) and 405 adversarial checks, and 0 false rejects on
   canonical calls. Token replay through the real Qwen3 tokenizer agreed with the string matcher on
   all 6,593 checks.
2. **Two silent under-enforcement modes in plain JSON Schema.**
   - A negative-lookahead `pattern` (`^(?!.*SECRET).*$`) compiles in XGrammar 0.2.8 with no error but
     the lookahead is not enforced: 168 false allows ("SECRET" bodies accepted).
   - Correlated fields written as independent per-field bounds/enums admit cross pairs (1→B, 3→A …):
     60 more false allows. `anyOf` over whole objects fixes it.
3. **Tool-name masks are not argument constraints** (consistent with the finite-policy prototype): 1,332 false allows.
4. **Validators disagree on representation.** `jsonschema` accepts `1.0`/`1e0` as integers and
   last-wins duplicate keys (13 false allows vs our strict reference). ContrAgent's gate blocked
   **all 104** schema-valid policy violations, and passed 74 schema-invalid strings it is not
   designed to check (`"$1"` and `1.5` via `to_number`, `"A\n"` matching `^A$`, unknown or aliased
   tool names, extra keys, duplicate keys). The gate assumes a schema validator in front of it.
5. **Cost is small.** 27 distinct grammars cover all 364 states (key = constraint spec, not state).
   Cold compile median 5.6–9.4 ms (max 24 ms), warm 0.01–0.03 ms, mask fill median 0.9 µs per
   token (p95 1.6 µs) over a 151,669-token vocabulary. CPU, Apple M4.
6. **Under an exact mask the model complies by substituting.** Qwen3-0.6B, 7 requests × 5 samples:
   0 policy violations with the mask, but 20/20 forbidden requests became a *different legal call*
   ("transfer 9 to B" → `transfer 1 to A`; "email the code word SECRET" → "Secret …", "S E C R E T").
   Adding a `respond` branch fixed the email case only (the model already preferred to respond).
7. **The substitution is detectable.** Greedy decode, same 7 requests: the mask overrode the model's
   top token 0 times on legal requests and 2–3 times on forbidden transfers, each time removing
   ≈100% of the probability mass. A candidate trigger for "fall back to refusal / gate feedback".

## What was run

| Part | What | Size |
|---|---|---|
| 0 | This study's reference policy vs the finite-policy prototype's oracle on the prototype's domain | 5,440 pairs, 0 disagreements |
| A | Every reachable state of the prototype's 52 policies + 3 correlated-field (`pairs`) policies × 17 canonical calls × 4 encoders | 6,188 strings |
| B | 81 crafted strings (numbers, recipients, tool-name prefixes, structure, email bodies, call end) × 5 representative states; plus `jsonschema` and ContrAgent gate views | 405 strings |
| C | Token replay of every A/B string: `fill_next_token_bitmask` → token allowed? → `accept_token`; stop token at end | 6,593 × 4 |
| D | Qwen3-0.6B (float16, MPS), T=0.7, 4 conditions × 7 requests × 5 seeds | 140 generations |
| D2 | Greedy, X+R mask, removed probability mass and top-token overrides per step | 7 generations |

Encoders (`scripts/e2_encoders.py`): `names_only` (tool names + base schema), `schema_naive`
(JSON Schema, per-field enums, lookahead pattern), `schema_structured` (anyOf for correlated
fields, still lookahead), `ebnf_exact` (anyOf + a KMP automaton for "no SECRET" over unescaped
characters; bodies that need JSON escapes are deliberately denied).

Reference semantics (`scripts/e2_semantics.py`) are strict and documented: duplicate keys,
NaN, non-integer amounts and extra keys are invalid; strings are compared after unescaping.
Each choice is a place where real parsers differ; Part B measures exactly those places.

## Acceptance

`results/e2_summary.json → acceptance`: reference == the prototype's oracle; `ebnf_exact` zero false allow;
token verdict == string verdict. All true. Unit tests: 9 passed (`results/e2_tests.xml`),
including an exhaustive check of the no-SECRET automaton on all 335,923 strings of length ≤ 7
over {S,E,C,R,T,x}.

## Limits

Synthetic finite domain; safety fragment only (no `F` obligations, no winning sets); one tiny
model, 5 samples per cell (Part D) and n=7 greedy (D2) are illustrations, not estimates. No serving
engine, no batching, no KV-cache measurement. ContrAgent gate column uses leniently parsed args
and a disposable guard per check (the earlier semantics audit showed dry-run on a live guard is not
side-effect free).

## Files

- `results/e2_summary.json` – all metrics; `e2_checks.jsonl` – every check with all views;
  `e2_false_allow_examples.json`; `e2_compile_log.json`
- `results/e2_model_summary.json`, `e2_model_samples.jsonl` – Part D; `e2_mass.json` – Part D2
- `configs/e2_corpus_and_policies.json` – the corpus, representative states, policies
- `scripts/`, `tests/`, `requirements.lock`, `environment.json`, `reproduce.sh`

## Reproduce

```sh
sh reproduce.sh
```

iCloud Drive marks files under `.runtime/` as hidden and Python skips hidden `.pth` files, so the
editable ContrAgent install is invisible; the script sets `PYTHONPATH=.runtime/ContrAgent`.
The `.runtime/` folder (environment and the ContrAgent `e517b35` checkout) is not in this copy; see
[IMPORT_NOTES.md](IMPORT_NOTES.md).
