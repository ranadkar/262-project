# Import notes: checker scaling sweep

Original folder: `Experiments/RV1_checker_scaling` in the capstone workspace. Copied on 2026-12-09.

## Omitted

- `vendor/` (272 files, 4,301,698 bytes): unmodified copies of ACORN at
  `416bf9918025e98470d99da3180fe91b3cd37ee3` (101 files, 779,356 bytes) and ContrAgent at
  `e517b35963bb405923fc627a8c3e49a8084011af` (171 files, 3,522,342 bytes).
  `results/gates/vendor.json` records that both were byte-identical to those commits. The `acorn/`
  package in [`dependencies/sources/ACORN`](../../../dependencies/sources/ACORN/) is byte-identical
  to the omitted copy; its Amazon SOP-Bench adapters for the five domains used in Part A are not
  all there. ContrAgent `e517b35` is not in this collection (the collection's ContrAgent export is a
  different commit, `f4f17309`); it is identified here by commit only.
- `.runtime`: a symlink to a local environment folder (a Python 3.12.10 venv with numpy 2.5.4 and
  editable installs of the vendored packages, and Amazon SOP-Bench packs). Not followed.
- No `__pycache__`, `.pytest_cache`, `.DS_Store` or model files existed in the original.

## Compressed

None. No `.jsonl` file is larger than 1 MB (the largest is `results/sweep/CA_G.jsonl`, 911,897
bytes before redaction).

## Redaction (rules, and number of files each rule changed)

- Absolute path of the capstone workspace replaced by `<capstone>`: 1 file (`results/run_full.log`).
- Absolute path of the local runtime folder replaced by `<runtime>`: 33 files (the `machine.executable`
  field of every timing JSONL under `results/sweep/`, `results/pilot/` and `results/gates/g3_*/`).
- Other home-directory paths, AWS identifiers, host names, e-mail addresses, people's names, private
  document links, keys or tokens: none found.

## Checksums

`checksums.json` identifies the original bytes. These 35 files differ from it:

- `README.md` (reworded for readers of this collection; the measured numbers are unchanged).
- `results/run_full.log`.
- `results/sweep/{AC,AC_C,AC_LTL,CA_G,CA_L}.jsonl`.
- `results/pilot/{AC,AC_LTL,CA_G,CA_L}.jsonl`.
- `results/gates/g3_{run1,run2,start_run1,start_run2,end_run1,end_run2}/{AC,AC_LTL,CA_G,CA_L}.jsonl`
  (24 files).

Only the redacted path strings changed in the data files; no timing value or verdict changed.

## Offline rerun from this copy

- **Analysis: reruns unchanged.** In a scratch copy, `python -I -B scripts/analysis.py --sweep
  results/sweep --part-a results/part_a --out results/analysis` (Python 3.12 with numpy 2.5.4, about
  80 s) rewrote `results/analysis/` byte-identical to the saved one (`tables.md`, `slopes.json`,
  `predictions.md`, `kxt_crossings.json`, all CSVs), with no edits to any script. `reproduce.sh`
  itself calls `.runtime/venv/bin/python`, so create that environment or call the script directly.
- **Not rerun: tests, gates, timing, Part A.** `tests/`, `scripts/gate_g1*.py`, `scripts/sweep.py`
  and `run_full.sh` import the checkers from `vendor/` (ACORN `416bf99` and ContrAgent `e517b35`)
  and check that the imports resolve there (`scripts/common.py`). Part A
  (`part_a_contragent.py`, `part_a_acorn.py`) also imports code, episode lists and gate files from
  the native-catalog enforcement and parallel tool call studies under their original folder names
  (`../KV6_native_catalog`, `../P1_parallel_tool_calls`), their vendored ACORN SOP-Bench adapters,
  the UCSB SOPBench release, and the Amazon SOP-Bench packs. A rerun needs those, not just path
  changes. Timing numbers also depend on the machine (Apple M5 Max).
