# Import notes

Original folder: `Experiments/KV2_acorn_kv_reuse` in the private capstone workspace. Copied on 2026-12-09 as a compact copy: documents, code, configuration, summary and analysis outputs, gate records and per-episode or per-request logs, with private identifiers removed. The README was edited for readers (see below); every other text file is a record and was changed only by the redaction rules.

## Included

| Folder | Files | Stored bytes |
|---|---|---|
| top level | 8 | 28,795 |
| `results` | 12 | 1,528,205 |
| `scripts` | 8 | 52,658 |
| `tests` | 1 | 3,449 |
| **total** (this file excluded) | 29 | 1,613,107 |

Largest file: `results/phaseC_PC_H.jsonl` (424,968 bytes).

## Left out

| What | Why | Size |
|---|---|---|
| `vendor/` | vendored framework clones: ACORN `416bf9918025e98470d99da3180fe91b3cd37ee3`, ContrAgent `e517b35963bb405923fc627a8c3e49a8084011af`, unmodified | 33,933,839 bytes, 588 files |
| `.runtime` (symlink, not followed) | generated runtime: venv, Hugging Face model cache, SOP-Bench packs | about 24.7 GB |
| `.omc/` | assistant session state | 13,548 bytes, 14 files |
| `__pycache__/` | Python caches | 8,319 bytes |
| `.DS_Store` | OS / VCS housekeeping file | 8,196 bytes |

## Stored in a different form

These files were plain text in the original folder and are stored here with `gzip -n -9` (`.gz` added to the name): every `.jsonl` over 1 MB and any other text file over 1 MB. Sizes and SHA-256 are of the uncompressed bytes as stored here, that is after redaction; where the redaction column is not empty, the original bytes differed.

| Stored as | Original path | Uncompressed bytes | SHA-256 (uncompressed, as stored) | Redacted |
|---|---|---|---|---|
| `results/phaseA_episodes.jsonl.gz` | `results/phaseA_episodes.jsonl` | 5,634,214 | `9652011b637677b81ab0053a8048082f4f9a601fc4a2407770d7d2e95c17450e` |  |
| `results/phaseB_decisions.jsonl.gz` | `results/phaseB_decisions.jsonl` | 1,971,345 | `8bc626851d2efd52bf7a2fa0be8f609d1f2bbe986aeba67b9765c24a957b53c5` |  |

## Redaction

Applied to every copied text file, including the contents of gzipped files. Rules, and how many files each changed:

| Rule | Files changed |
|---|---|
| absolute path of the private workspace folder → `<capstone>` | 0 |
| absolute path of the local runtime folder → `<runtime>` | 0 |
| any other home-directory path → `<home>` | 0 |
| remaining local user name → `<user>` | 0 |
| AWS account number, also inside the S3 bucket name → `<aws-account>` | 0 |
| EC2 instance IDs → `<instance-id>` | 0 |
| EBS volume IDs → `<volume-id>` | 0 |
| security-group IDs → `<sg-id>` | 0 |
| subnet and VPC IDs → `<network-id>` | 0 |
| EC2 host names that embed a private IP address → `<ec2-host>` | 0 |
| the workstation's host name (and a campus Wi-Fi host name that embeds an IP address) → `<workstation>` | 0 |
| AWS SSO start URL → `<sso-url>` | 0 |
| names of people other than the two students → a role ("the sandbox administrator", "the advisor", "a third student") | 0 |
| links to private Google documents → removed | 0 |

No e-mail address, access key or token was found.

`README.md` was also edited for readers of this repository: a short summary, a pointer to these notes, an attribution line, definitions of the labels it uses, descriptive names and links in place of workspace experiment IDs, and notes where a later study corrected a number. No number was changed. References to files of the private workspace were reworded.

`checksums.json` identifies the original bytes. Files that were redacted, reworded (`README.md`) or compressed here will not match it, and files listed under "Left out" are absent.

## What a rerun needs that is not here

- Frameworks: ACORN `416bf9918025e98470d99da3180fe91b3cd37ee3` (`mask_granularity=step`), ContrAgent `e517b35963bb405923fc627a8c3e49a8084011af`; both unmodified clones under `vendor/`.
- Data: Amazon SOP-Bench, Hugging Face dataset `amazon/sop-bench` (`data/<domain>/`; CC BY-NC 4.0; per-file SHA-256 in `environment.json`); five domains, first 12 labeled rows each.
- Model: Qwen/Qwen3-4B-Instruct-2507 @ `cdbee75f17c01a7cc42f958dc650907174af0554`, float32. Engine: the study's explicit-cache forward on HF Transformers 5.20.2, torch 2.14.1, MPS.
- Hardware: Apple M5 Max, 48 GB, macOS 27.0.1, Python 3.12.10. Seed 20261026.
- The generated environment: `requirements.lock` lists the packages; `reproduce.sh` expects the runtime folder and, where used, `vendor/` next to it.
