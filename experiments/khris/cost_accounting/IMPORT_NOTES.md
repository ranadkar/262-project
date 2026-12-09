# Import notes: cost accounting from saved logs

Original folder: `Experiments/RV2_cost_accounting` in the capstone workspace. Copied on 2026-12-09.

## Omitted

- `scripts/__pycache__/` and `tests/__pycache__/` (13 files, 183,170 bytes): Python bytecode.
- `.runtime`: a symlink to a local environment folder (a Python 3.12 venv with numpy 2.5.4 and
  `transformers`, and `tokenizer_4b/`, a copy of the Qwen3-4B-Instruct-2507 tokenizer files at revision
  `cdbee75f17c01a7cc42f958dc650907174af0554`). Not followed.
- The source logs this study reads (below) belong to other studies and are not part of this folder.

## Compressed

None. No `.jsonl` file is larger than 1 MB.

## Redaction (rules, and number of files each rule changed)

- Absolute path of the capstone workspace replaced by `<capstone>`: 3 files (`results/gates.json`,
  `results/gates_A1.json`, `results/tests/red_2026-12-07.txt`). In the two gate files these are the
  96 keys of `input_sha256`; in the test record, paths in tracebacks.
- All other rules (runtime and home paths, AWS identifiers, host names, e-mail addresses, people's
  names, private document links, keys or tokens): nothing found.

## Checksums

`checksums.json` identifies the original bytes. These 4 files differ from it: `README.md` (reworded
for readers of this collection; the numbers are unchanged), `results/gates.json`,
`results/gates_A1.json` and `results/tests/red_2026-12-07.txt` (paths only).

## Offline rerun from this copy

- **Tests: run.** In a scratch copy, `python -B -m pytest -q -p no:cacheprovider tests` gave 41
  passed and 1 skipped (the skipped test needs the local tokenizer copy). The tests use
  `tests/fixtures/` only.
- **Gates and figures: not rerun; they need more than path constants.**
  - Inputs: the raw cell logs of four other studies, read from sibling folders under their original
    names (`SRC` in `scripts/common.py`): 26 `results/cells/*.jsonl` files of the tool-count
    scaling study (`KV4_distractor_scaling`, every cell except `g2_*` and `*.prompts.jsonl`), and
    the `results/cells/*.episodes.jsonl` plus `*.decisions.jsonl.gz` pairs of the native-catalog
    enforcement study (`KV6_native_catalog`, 15 cells), the procedure-contract study
    (`KV7_procedure_duties`, 8 cells) and the hint-plus-enforcement study
    (`KV8_hint_plus_enforcement`, 12 cells). 96 files in all; their original SHA-256 values are in
    `results/gates_A1.json` (`input_sha256`).
  - Gate G3 compares those inputs with the source studies' own `checksums.json`, and gate G1
    compares 284 numbers with the source studies' original READMEs and `summary.json` files. Where
    this collection holds those studies with reworded READMEs or redacted logs, G1 and G3 do not
    pass as written.
  - `run_all.py figures` refuses to run unless `results/gates_A1.json` passed on input files with
    the same SHA-256 values; any input copy whose bytes changed in the import fails that check.
  - Figure C needs the Qwen3-4B-Instruct-2507 tokenizer files at `cdbee75f` (loaded with
    `transformers`); no model weights.
- `docs/verify_findings_khris.py` recomputes the Figure A shares of the two 4B native cells from the
  copies in [`../live_vllm_tool_lists/data/`](../live_vllm_tool_lists/data/), and the other
  headline numbers from the source logs when they are present in this collection under
  `results/cells/`; otherwise it checks them against `results/fig_a_time.csv` and
  `results/fig_b_refusals.csv` and says so.
