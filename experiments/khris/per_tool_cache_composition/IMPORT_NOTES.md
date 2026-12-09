# Import notes

Original folder: `Experiments/KV1_tool_pic_pilot` in the private capstone workspace. Copied on 2026-12-09 as a compact copy: documents, code, configuration, summary and analysis outputs, gate records and per-episode or per-request logs, with private identifiers removed. The README was edited for readers (see below); every other text file is a record and was changed only by the redaction rules.

## Included

| Folder | Files | Stored bytes |
|---|---|---|
| top level | 11 | 65,768 |
| `results` | 214 | 2,075,868 |
| `scripts` | 12 | 57,922 |
| `tests` | 9 | 11,000 |
| **total** (this file excluded) | 246 | 2,210,558 |

Largest file: `results/runs.jsonl.gz` (670,022 bytes).

The gate folders keep their failed attempts (`results/gates/initial_newline_boundaries/`, `runtime_stop_attempt_1/`, `bf16_final_evidence/`, `bf16/`) under their original names, separate from the passing float32 gates.

## Left out

| What | Why | Size |
|---|---|---|
| `.runtime` (symlink, not followed) | generated runtime: virtual environment, Hugging Face model cache, BFCL package, embedding cache | about 25.2 GB |
| `.runtime 2/` | empty leftover folder | 0 bytes |
| `.omc/` | assistant session state | 884 bytes, 4 files |
| `__pycache__/`, `.pytest_cache/` | Python and pytest caches | 171,522 bytes |
| `items.jsonl` | BFCL item dump (official benchmark data; rebuilt by scripts/data.py from the bfcl-eval package) | 40,402,399 bytes |
| 143 files (listed below) | tensor dumps (`.pt` logits and KV caches from the model gates) | 87,187,450 bytes |

Files in the multi-file rows above:

- tensor dumps (`.pt` logits and KV caches from the model gates):
  - `results/gates/bf16/I1/`: 20 files
  - `results/gates/bf16/I2/`: 12 files
  - `results/gates/float32/I1/`: 20 files
  - `results/gates/float32/I2/`: 20 files
  - `results/gates/float32/I3/`: 20 files
  - `results/gates/float32/I4/`: 20 files
  - `results/gates/runtime_stop_attempt_1/bf16/I1/`: 20 files
  - `results/gates/runtime_stop_attempt_1/bf16/I2/`: 11 files

## Stored in a different form

These files were plain text in the original folder and are stored here with `gzip -n -9` (`.gz` added to the name): every `.jsonl` over 1 MB and any other text file over 1 MB. Sizes and SHA-256 are of the uncompressed bytes as stored here, that is after redaction; where the redaction column is not empty, the original bytes differed.

| Stored as | Original path | Uncompressed bytes | SHA-256 (uncompressed, as stored) | Redacted |
|---|---|---|---|---|
| `results/gates/I0.json.gz` | `results/gates/I0.json` | 1,940,117 | `c2793761f6ec785c6ffa967ee1bfe8796594ad7267d307f31ea0397a56d2cdb9` |  |
| `results/gates/bf16_final_evidence/I0.json.gz` | `results/gates/bf16_final_evidence/I0.json` | 1,940,117 | `9d410fc67aee5ac89d804ef3ac587664e4ab101486f46cb7ebc7814d863194e1` |  |
| `results/gates/initial_newline_boundaries/I0.json.gz` | `results/gates/initial_newline_boundaries/I0.json` | 3,402,626 | `ae7ab1b8838a89d81633d495e46609460641a51c844d932d251a853415bfd0e1` |  |
| `results/gates/runtime_stop_attempt_1/I0.json.gz` | `results/gates/runtime_stop_attempt_1/I0.json` | 1,940,217 | `2666285541bcd327b09f84cee867f7f5908eea8b2d34a617a42e85399f3dea5d` |  |
| `results/runs.jsonl.gz` | `results/runs.jsonl` | 4,315,504 | `b17f4d4f23195b5f3316a44a2741d0a034abcc0827eb1824ad09734ebd2bd7eb` |  |

## Redaction

Applied to every copied text file, including the contents of gzipped files. Rules, and how many files each changed:

| Rule | Files changed |
|---|---|
| absolute path of the private workspace folder → `<capstone>` | 10 |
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

No e-mail address, access key or token was found, apart from e-mail-shaped example strings that come from benchmark data, which were kept.

`README.md` was also edited for readers of this repository: a short summary, a pointer to these notes, an attribution line, definitions of the labels it uses, descriptive names and links in place of workspace experiment IDs, and notes where a later study corrected a number. No number was changed. References to files of the private workspace were reworded.

This experiment has no `checksums.json`; the SHA-256 values above and in its own manifests identify the bytes where recorded.

## What a rerun needs that is not here

- Models: Qwen/Qwen3-4B-Instruct-2507 @ `cdbee75f17c01a7cc42f958dc650907174af0554`; `BAAI/bge-small-en-v1.5` @ `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` (distractor similarity).
- Data: BFCL items from the `bfcl-eval` 2026.3.23 package (Apache 2.0); `scripts/data.py` rebuilds `items.jsonl` from it (source file hashes in `data_manifest.json`).
- Engine: HF Transformers 5.20.2, torch 2.14.1, MPS, float32, eager attention; scorer is the installed BFCL AST checker (hash in `environment.json`).
- Hardware: Apple M5 Max, 48 GB, macOS 27.0.1, Python 3.12.10. No agent framework.
- The generated environment: `requirements.lock` lists the packages; `reproduce.sh` expects the runtime folder and, where used, `vendor/` next to it.
