# Import notes: live vLLM run

Original folder: `Experiments/RV3_live_vllm_tool_lists` in the capstone workspace. Copied on
2026-12-09.

## Omitted

- `.runtime`: a symlink to a local environment folder (a Python 3.11.8 venv for the client, analysis
  and tests). Not followed. The GPU machine's vLLM environment and the model weights were never in
  the folder; `results/box_env.json` and `environment.json` record their versions.
- No `__pycache__`, `.pytest_cache`, `.DS_Store` or model files existed in the original.

## Compressed

None by the import. No `.jsonl` file is larger than 1 MB. Three files were already gzip files in
the original and are copied byte for byte:

| File | Uncompressed size (bytes) | SHA-256 of the uncompressed bytes |
|---|---|---|
| `data/4b_STABLE_200_far_cuda.prompts.jsonl.gz` | 51,639,686 | `703a02f603ee040648ff698c2a1c45bfad34c9fc8b9c6695382c0b22ccd6f683` |
| `data/4b_STABLE_native_far_cuda.prompts.jsonl.gz` | 4,404,882 | `0f632b7ccb74345dbada4fb65574511ba6a64e1779c712f50ff7f34a4ebe4ef8` |
| `data/4b_STEP_M_native_na_cuda.prompts.jsonl.gz` | 3,408,025 | `587edd421fc5c899d85db5a99939bd7a389b9759460573b541d31c67f5073f1d` |

These hold the replayed prompt token ids, derived from Amazon SOP-Bench (CC BY-NC 4.0; see the
README).

## Redaction (rules, and number of files each rule changed)

- EC2 instance IDs replaced by `<instance-id>`: 8 files (`PLAN.md`, `PROGRESS.md`, `README.md`,
  `REQUEST.md`, `completion.json`, `environment.json`, `results/aws_ledger.jsonl`,
  `tests/test_cost.py`).
- EC2 private host names (`ip-…`, which encode the private IP address) replaced by `<host>`: 24
  files (the three `data/*.jsonl` episode logs, `results/box_env.json`, the 19
  `results/raw/*.meta.json` files and `results/rv3_chain.log`).
- AWS account number (also part of the S3 bucket name) replaced by `<aws-account>`: 3 files
  (`scripts/chain.sh`, `scripts/pull_results.sh`, `scripts/sync_code.sh`).
- Not changed: `127.0.0.1` (the local vLLM server) and `169.254.169.254` (the standard EC2 instance
  metadata address, used by `scripts/box_env.py`); neither identifies a machine. The AWS region, instance type, the SSO profile name used by the helper scripts and the
  bucket prefix `users/khris/` are kept.
- Workspace paths, e-mail addresses, people's names, private document links, volume, security-group
  or network IDs, keys or tokens: none found.

## Checksums

`checksums.json` identifies the original bytes. These 35 files differ from it: `README.md`
(reworded for readers of this collection; added the SOP-Bench attribution and license notice; the
numbers are unchanged) and the other 34 files listed under the three redaction rules above. Also:
`configs/frozen_sha256.json` (hashes frozen before the run) lists `REQUEST.md`, which now differs
from its frozen hash; the `data/*.jsonl` files are no longer byte-identical to the tool-count
scaling study's original `results/cells/` files (only the host name changed). No timing, token
count or cache count changed.

## Offline rerun from this copy

All run with the study's local Python 3.11.8 venv (standard library plus pytest 8.3.5 for the tests) in a scratch copy, with
no edits to any script:

- `python -I -B scripts/analysis.py results` rewrote `results/tables.md` and `results/analysis/`
  (summary.json, cells, pooled, contrasts and server-metrics CSVs) byte-identical to the saved ones.
- `python -I -B scripts/export_requests.py` rewrote `results/analysis/csv/requests.csv`
  byte-identical (4,362 requests).
- `python -I -B scripts/workload.py` (the data check) returned `{"ok": true, "decisions": 817,
  "bad": []}`, equal to `results/data_check.json`.
- `python -m pytest -q -p no:cacheprovider tests`: 40 passed (fake server, no GPU).

`reproduce.sh` calls `.runtime/venv/bin/python`, so create that environment or call the scripts
directly. The timed run itself (`reproduce.sh box`, `scripts/chain.sh`) needs an NVIDIA L40S, vLLM
0.31.0, the Qwen3-4B-Instruct-2507 weights at `cdbee75f`, and an AWS account and S3 bucket in place
of the placeholders.
