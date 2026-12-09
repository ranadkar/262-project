# Import notes

Original folder: `Experiments/E5_2026-10-05` in the private capstone workspace. Copied on 2026-12-09 as a compact copy: documents, code, configuration, summary and analysis outputs, gate records and per-episode or per-request logs, with private identifiers removed. The README was edited for readers (see below); every other text file is a record and was changed only by the redaction rules.

## Included

| Folder | Files | Stored bytes |
|---|---|---|
| top level | 7 | 18,559 |
| `configs` | 11 | 1,115,448 |
| `report` | 5 | 163,823 |
| `results` | 16 | 210,974 |
| `scripts` | 5 | 30,688 |
| `tests` | 1 | 2,230 |
| **total** (this file excluded) | 45 | 1,541,722 |

Largest file: `configs/128t_8k_stable_mask_primer.json` (224,510 bytes).

## Left out

| What | Why | Size |
|---|---|---|
| `vendor/` | copies of two installed MLX-LM source files (`models/cache.py`, `models/qwen3.py`) with a hash manifest | 66,665 bytes, 3 files |
| `__pycache__/`, `.pytest_cache/` | Python and pytest caches | 67,381 bytes |
| 9 files (listed below) | PNG renders of the report PDF pages (the PDF is kept) | 642,050 bytes |
| `report/.build/deck.mjs` | generated deck build output (the deck source is kept) | 18,659 bytes |
| `.gitignore` | OS / VCS housekeeping file | 35 bytes |

Files in the multi-file rows above:

- PNG renders of the report PDF pages (the PDF is kept):
  - `report/qa/page-1.png` (50,672 bytes)
  - `report/qa/page-2.png` (64,086 bytes)
  - `report/qa/page-3.png` (69,087 bytes)
  - `report/qa/page-4.png` (76,398 bytes)
  - `report/qa/page-5.png` (75,238 bytes)
  - `report/qa/page-6.png` (80,850 bytes)
  - `report/qa/page-7.png` (77,991 bytes)
  - `report/qa/page-8.png` (76,229 bytes)
  - `report/qa/page-9.png` (71,499 bytes)

## Stored in a different form

These files were plain text in the original folder and are stored here with `gzip -n -9` (`.gz` added to the name): every `.jsonl` over 1 MB and any other text file over 1 MB. Sizes and SHA-256 are of the uncompressed bytes as stored here, that is after redaction; where the redaction column is not empty, the original bytes differed.

| Stored as | Original path | Uncompressed bytes | SHA-256 (uncompressed, as stored) | Redacted |
|---|---|---|---|---|
| `results/requests.jsonl.gz` | `results/requests.jsonl` | 1,610,016 | `d36e04079a546a9ef99eeb23029f4a5a0d0b45cd3fc83b84ecc30ee2ed2e27db` |  |

## Redaction

Applied to every copied text file, including the contents of gzipped files. Rules, and how many files each changed:

| Rule | Files changed |
|---|---|
| absolute path of the private workspace folder → `<capstone>` | 4 |
| absolute path of the local runtime folder → `<runtime>` | 0 |
| any other home-directory path → `<home>` | 0 |
| remaining local user name → `<user>` | 0 |
| AWS account number, also inside the S3 bucket name → `<aws-account>` | 0 |
| EC2 instance IDs → `<instance-id>` | 0 |
| EBS volume IDs → `<volume-id>` | 0 |
| security-group IDs → `<sg-id>` | 0 |
| subnet and VPC IDs → `<network-id>` | 0 |
| EC2 host names that embed a private IP address → `<ec2-host>` | 0 |
| the workstation's host name (and a campus Wi-Fi host name that embeds an IP address) → `<workstation>` | 1 |
| AWS SSO start URL → `<sso-url>` | 0 |
| names of people other than the two students → a role ("the sandbox administrator", "the advisor", "a third student") | 0 |
| links to private Google documents → removed | 0 |

No e-mail address, access key or token was found.

`README.md` was also edited for readers of this repository: a short summary, a pointer to these notes, an attribution line, definitions of the labels it uses, descriptive names and links in place of workspace experiment IDs, and notes where a later study corrected a number. No number was changed. References to files of the private workspace were reworded.

`checksums.json` identifies the original bytes. Files that were redacted, reworded (`README.md`) or compressed here will not match it, and files listed under "Left out" are absent.

## What a rerun needs that is not here

- Model: Qwen/Qwen3-4B-Instruct-2507 @ `cdbee75f17c01a7cc42f958dc650907174af0554`, bfloat16 weights, unquantized KV cache.
- Engine: MLX 0.32.3, MLX-LM 0.32.0 (native `LRUPromptCache`), XGrammar 0.2.8; the timed code paths were pinned by copies of MLX-LM's `models/cache.py` (SHA-256 `c96cb169…45e6`) and `models/qwen3.py` (SHA-256 `7e29b705…a2d`), not included.
- Hardware: Apple M5 Max, 40 GPU cores, 48 GB, macOS 27.0.1, Python 3.12.10. Seed 20261005. No benchmark data (synthetic tools).
- The generated environment: `requirements.lock` lists the packages; `reproduce.sh` expects the runtime folder and, where used, `vendor/` next to it.
