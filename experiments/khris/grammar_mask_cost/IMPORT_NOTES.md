# Import notes

Original folder: `Experiments/E2_2026-10-04` in the private capstone workspace. Copied on 2026-12-09 as a compact copy: documents, code, configuration, summary and analysis outputs, gate records and per-episode or per-request logs, with private identifiers removed. The README was edited for readers (see below); every other text file is a record and was changed only by the redaction rules.

## Included

| Folder | Files | Stored bytes |
|---|---|---|
| top level | 4 | 8,445 |
| `configs` | 1 | 18,699 |
| `results` | 11 | 170,146 |
| `scripts` | 5 | 40,639 |
| `tests` | 1 | 2,236 |
| **total** (this file excluded) | 22 | 240,165 |

Largest file: `results/e2_model_samples.jsonl` (43,846 bytes).

## Left out

| What | Why | Size |
|---|---|---|
| `.runtime/` | generated runtime: venv and the ContrAgent `e517b35963bb405923fc627a8c3e49a8084011af` checkout | about 84.8 MB |
| `__pycache__/`, `.pytest_cache/` | Python and pytest caches | 62,981 bytes |
| `.gitignore` | OS / VCS housekeeping file | 44 bytes |

## Stored in a different form

These files were plain text in the original folder and are stored here with `gzip -n -9` (`.gz` added to the name): every `.jsonl` over 1 MB and any other text file over 1 MB. Sizes and SHA-256 are of the uncompressed bytes as stored here, that is after redaction; where the redaction column is not empty, the original bytes differed.

| Stored as | Original path | Uncompressed bytes | SHA-256 (uncompressed, as stored) | Redacted |
|---|---|---|---|---|
| `results/e2_checks.jsonl.gz` | `results/e2_checks.jsonl` | 2,952,747 | `c742cf80fe3e1218773b87a3c19fdb822d9f9202e4fcd03f01d5389294cec44e` |  |
| `results/e2_run.log.gz` | `results/e2_run.log` | 2,012,984 | `8cd6d165d047afd626547fe8b05b7c1ec4c90632a50dbda3178f4301fb23f0bc` |  |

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
| the workstation's host name (and a campus Wi-Fi host name that embeds an IP address) → `<workstation>` | 1 |
| AWS SSO start URL → `<sso-url>` | 0 |
| names of people other than the two students → a role ("the sandbox administrator", "the advisor", "a third student") | 0 |
| links to private Google documents → removed | 0 |

No e-mail address, access key or token was found.

`README.md` was also edited for readers of this repository: a short summary, a pointer to these notes, an attribution line, definitions of the labels it uses, descriptive names and links in place of workspace experiment IDs, and notes where a later study corrected a number. No number was changed. References to files of the private workspace were reworded.

This experiment has no `checksums.json`; the SHA-256 values above and in its own manifests identify the bytes where recorded.

## What a rerun needs that is not here

- Framework: ContrAgent `e517b35963bb405923fc627a8c3e49a8084011af`, unmodified (installed from the earlier semantics audit's tarball).
- Engine: XGrammar 0.2.8, torch 2.14.1, transformers 5.18.0, tokenizers 0.23.2, jsonschema 4.26.0, z3-solver 5.1.0.0.
- Model (Part D): Qwen/Qwen3-0.6B @ `c1899de289a04d12100db370d81485cdf75e47ca`, float16, MPS.
- Hardware: Apple M4, 16 GB, macOS 26.6.2, Python 3.12.14. No benchmark data (synthetic domain).
- The generated environment: `requirements.lock` lists the packages; `reproduce.sh` expects the runtime folder and, where used, `vendor/` next to it.
