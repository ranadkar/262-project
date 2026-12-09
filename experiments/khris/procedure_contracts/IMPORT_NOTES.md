# Import notes

Original folder: `Experiments/KV7_procedure_duties` in the private capstone workspace. Copied on 2026-12-09 as a compact copy: documents, code, configuration, summary and analysis outputs, gate records and per-episode or per-request logs, with private identifiers removed. The README was edited for readers (see below); every other text file is a record and was changed only by the redaction rules.

## Included

| Folder | Files | Stored bytes |
|---|---|---|
| top level | 9 | 57,444 |
| `configs` | 3 | 14,709 |
| `results` | 108 | 3,502,823 |
| `scripts` | 32 | 201,543 |
| `tests` | 5 | 24,942 |
| **total** (this file excluded) | 157 | 3,801,461 |

Largest file: `results/cells/4b_P_APPEND_native_mps.decisions.jsonl.gz` (272,941 bytes).

## Left out

| What | Why | Size |
|---|---|---|
| `vendor/` | vendored ContrAgent and ACORN copies (taken from the native-catalog enforcement study; per-file hashes in `configs/provenance.json`) | 5,065,158 bytes, 329 files |
| `.runtime` (symlink, not followed) | generated runtime: model cache clone, links to a venv and the UCSB SOPBench checkout | about 26.8 GB |
| `__pycache__/`, `.pytest_cache/` | Python and pytest caches | 144,944 bytes |

## Stored in a different form

No file was compressed by this import.

All 16 `.gz` files were already gzipped in the original folder and are byte-identical copies of the originals.

## Redaction

Applied to every copied text file, including the contents of gzipped files. Rules, and how many files each changed:

| Rule | Files changed |
|---|---|
| absolute path of the private workspace folder → `<capstone>` | 13 |
| absolute path of the local runtime folder → `<runtime>` | 6 |
| any other home-directory path → `<home>` | 0 |
| remaining local user name → `<user>` | 0 |
| AWS account number, also inside the S3 bucket name → `<aws-account>` | 0 |
| EC2 instance IDs → `<instance-id>` | 0 |
| EBS volume IDs → `<volume-id>` | 0 |
| security-group IDs → `<sg-id>` | 0 |
| subnet and VPC IDs → `<network-id>` | 0 |
| EC2 host names that embed a private IP address → `<ec2-host>` | 0 |
| the workstation's host name (and a campus Wi-Fi host name that embeds an IP address) → `<workstation>` | 33 |
| AWS SSO start URL → `<sso-url>` | 0 |
| names of people other than the two students → a role ("the sandbox administrator", "the advisor", "a third student") | 0 |
| links to private Google documents → removed | 0 |

No e-mail address, access key or token was found.

`README.md` was also edited for readers of this repository: a short summary, a pointer to these notes, an attribution line, definitions of the labels it uses, descriptive names and links in place of workspace experiment IDs, and notes where a later study corrected a number. No number was changed. References to files of the private workspace were reworded.

`checksums.json` identifies the original bytes. Files that were redacted, reworded (`README.md`) or compressed here will not match it, and files listed under "Left out" are absent.

## What a rerun needs that is not here

- Framework: ContrAgent `e517b35963bb405923fc627a8c3e49a8084011af` (`LiveEnforcer`), vendored copy with per-file hashes in `configs/provenance.json`; ACORN files are vendored alongside and not used.
- Data: UCSB SOPBench, `https://github.com/Leezekun/SOPBench` @ `8790ed7406acbd22270f90bd1c4038de3fc5db8f` (code MIT, data CC BY 4.0); episode list `configs/episodes.json` (SHA-256 `ca3e3d07…de40`).
- Model: Qwen/Qwen3-4B-Instruct-2507 @ `cdbee75f17c01a7cc42f958dc650907174af0554`, float32, eager attention, greedy. Engine: the native-catalog enforcement study's engine (copied with provenance), HF Transformers 5.20.2, torch 2.14.1, MPS.
- Hardware: Apple M5 Max, macOS 27.0.1, Python 3.12.10. Seed 20261124.
- The generated environment: `requirements.lock` lists the packages; `reproduce.sh` expects the runtime folder and, where used, `vendor/` next to it.
