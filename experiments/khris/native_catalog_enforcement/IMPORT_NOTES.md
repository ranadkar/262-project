# Import notes

Original folder: `Experiments/KV6_native_catalog` in the private capstone workspace. Copied on 2026-12-09 as a compact copy: documents, code, configuration, summary and analysis outputs, gate records and per-episode or per-request logs, with private identifiers removed. The README was edited for readers (see below); every other text file is a record and was changed only by the redaction rules.

## Included

| Folder | Files | Stored bytes |
|---|---|---|
| top level | 9 | 92,651 |
| `configs` | 6 | 86,001 |
| `results` | 197 | 6,247,949 |
| `scripts` | 46 | 187,800 |
| `tests` | 11 | 30,251 |
| **total** (this file excluded) | 269 | 6,644,652 |

Largest file: `results/box/gates/g2.json` (568,226 bytes).

`results/box/` (files pulled back from the GPU machine) and `results/interim_4b/` (the interim read of the five 4B native cells) partly duplicate `results/cells/`. Byte-identical duplicates were dropped; every file in those folders that differs from the kept copies is included.

## Left out

| What | Why | Size |
|---|---|---|
| `vendor/` | vendored framework copies: ContrAgent `e517b35963bb405923fc627a8c3e49a8084011af` (used) and ACORN `416bf9918025e98470d99da3180fe91b3cd37ee3` (not used at run time) | 4,301,698 bytes, 272 files |
| `.runtime` (symlink, not followed) | generated runtime: Hugging Face model caches, UCSB SOPBench checkout, link to a venv | about 26.8 GB |
| 48 files (listed below) | byte-identical duplicate of a kept file | 3,006,999 bytes |

Files in the multi-file rows above:

- byte-identical duplicate of a kept file:
  - `results/box/gates/g3.json` (96,741 bytes, same bytes as kept `results/gates/g3.json`)
  - `results/box/gates/g3.txt` (389 bytes, same bytes as kept `results/gates/g3.txt`)
  - `results/box/gates/g4.json` (1,423 bytes, same bytes as kept `results/gates/g4.json`)
  - `results/box/gates/g4.txt` (762 bytes, same bytes as kept `results/gates/g4.txt`)
  - `results/box/gates/g5.json` (362 bytes, same bytes as kept `results/gates/g5.json`)
  - `results/box/gates/g5.txt` (303 bytes, same bytes as kept `results/gates/g5.txt`)
  - `results/box/gates_g3_g4_stdout.txt` (1,151 bytes, same bytes as kept `results/gates/g3_g4_stdout.txt`)
  - `results/box/gates_g3_g4_stdout_stage2.txt` (1,151 bytes, same bytes as kept `results/gates/g3_g4_stdout.txt`)
  - `results/box/stage2/4b_APPEND_pooled_cuda.decisions.jsonl.gz` (237,499 bytes, same bytes as kept `results/cells/4b_APPEND_pooled_cuda.decisions.jsonl.gz`)
  - `results/box/stage2/4b_APPEND_pooled_cuda.episodes.jsonl` (100,807 bytes, same bytes as kept `results/cells/4b_APPEND_pooled_cuda.episodes.jsonl`)
  - `results/box/stage2/4b_APPEND_pooled_cuda.status.json` (463 bytes, same bytes as kept `results/cells/4b_APPEND_pooled_cuda.status.json`)
  - `results/box/stage2/4b_APPEND_pooled_cuda.stopcheck.json` (200 bytes, same bytes as kept `results/cells/4b_APPEND_pooled_cuda.stopcheck.json`)
  - `results/box/stage2/4b_BLOCK_pooled_cuda.decisions.jsonl.gz` (234,980 bytes, same bytes as kept `results/cells/4b_BLOCK_pooled_cuda.decisions.jsonl.gz`)
  - `results/box/stage2/4b_BLOCK_pooled_cuda.episodes.jsonl` (100,546 bytes, same bytes as kept `results/cells/4b_BLOCK_pooled_cuda.episodes.jsonl`)
  - `results/box/stage2/4b_BLOCK_pooled_cuda.status.json` (461 bytes, same bytes as kept `results/cells/4b_BLOCK_pooled_cuda.status.json`)
  - `results/box/stage2/4b_BLOCK_pooled_cuda.stopcheck.json` (199 bytes, same bytes as kept `results/cells/4b_BLOCK_pooled_cuda.stopcheck.json`)
  - `results/box/stage2/4b_NONE_pooled_cuda.decisions.jsonl.gz` (214,725 bytes, same bytes as kept `results/cells/4b_NONE_pooled_cuda.decisions.jsonl.gz`)
  - `results/box/stage2/4b_NONE_pooled_cuda.episodes.jsonl` (100,404 bytes, same bytes as kept `results/cells/4b_NONE_pooled_cuda.episodes.jsonl`)
  - `results/box/stage2/4b_NONE_pooled_cuda.status.json` (460 bytes, same bytes as kept `results/cells/4b_NONE_pooled_cuda.status.json`)
  - `results/box/stage2/4b_NONE_pooled_cuda.stopcheck.json` (198 bytes, same bytes as kept `results/cells/4b_NONE_pooled_cuda.stopcheck.json`)
  - `results/box/stage2/4b_STABLE_pooled_cuda.decisions.jsonl.gz` (239,415 bytes, same bytes as kept `results/cells/4b_STABLE_pooled_cuda.decisions.jsonl.gz`)
  - `results/box/stage2/4b_STABLE_pooled_cuda.episodes.jsonl` (100,782 bytes, same bytes as kept `results/cells/4b_STABLE_pooled_cuda.episodes.jsonl`)
  - `results/box/stage2/4b_STABLE_pooled_cuda.status.json` (462 bytes, same bytes as kept `results/cells/4b_STABLE_pooled_cuda.status.json`)
  - `results/box/stage2/4b_STABLE_pooled_cuda.stopcheck.json` (200 bytes, same bytes as kept `results/cells/4b_STABLE_pooled_cuda.stopcheck.json`)
  - `results/box/stage2/4b_STEP_pooled_cuda.decisions.jsonl.gz` (237,265 bytes, same bytes as kept `results/cells/4b_STEP_pooled_cuda.decisions.jsonl.gz`)
  - `results/box/stage2/4b_STEP_pooled_cuda.episodes.jsonl` (100,386 bytes, same bytes as kept `results/cells/4b_STEP_pooled_cuda.episodes.jsonl`)
  - `results/box/stage2/4b_STEP_pooled_cuda.status.json` (460 bytes, same bytes as kept `results/cells/4b_STEP_pooled_cuda.status.json`)
  - `results/box/stage2/4b_STEP_pooled_cuda.stopcheck.json` (198 bytes, same bytes as kept `results/cells/4b_STEP_pooled_cuda.stopcheck.json`)
  - `results/interim_4b/cells/4b_APPEND_native_cuda.decisions.jsonl.gz` (144,414 bytes, same bytes as kept `results/cells/4b_APPEND_native_cuda.decisions.jsonl.gz`)
  - `results/interim_4b/cells/4b_APPEND_native_cuda.episodes.jsonl` (100,776 bytes, same bytes as kept `results/cells/4b_APPEND_native_cuda.episodes.jsonl`)
  - `results/interim_4b/cells/4b_APPEND_native_cuda.status.json` (463 bytes, same bytes as kept `results/cells/4b_APPEND_native_cuda.status.json`)
  - `results/interim_4b/cells/4b_APPEND_native_cuda.stopcheck.json` (208 bytes, same bytes as kept `results/cells/4b_APPEND_native_cuda.stopcheck.json`)
  - `results/interim_4b/cells/4b_BLOCK_native_cuda.decisions.jsonl.gz` (150,622 bytes, same bytes as kept `results/cells/4b_BLOCK_native_cuda.decisions.jsonl.gz`)
  - `results/interim_4b/cells/4b_BLOCK_native_cuda.episodes.jsonl` (100,622 bytes, same bytes as kept `results/cells/4b_BLOCK_native_cuda.episodes.jsonl`)
  - `results/interim_4b/cells/4b_BLOCK_native_cuda.status.json` (462 bytes, same bytes as kept `results/cells/4b_BLOCK_native_cuda.status.json`)
  - `results/interim_4b/cells/4b_BLOCK_native_cuda.stopcheck.json` (199 bytes, same bytes as kept `results/cells/4b_BLOCK_native_cuda.stopcheck.json`)
  - `results/interim_4b/cells/4b_NONE_native_cuda.decisions.jsonl.gz` (130,209 bytes, same bytes as kept `results/cells/4b_NONE_native_cuda.decisions.jsonl.gz`)
  - `results/interim_4b/cells/4b_NONE_native_cuda.episodes.jsonl` (100,476 bytes, same bytes as kept `results/cells/4b_NONE_native_cuda.episodes.jsonl`)
  - `results/interim_4b/cells/4b_NONE_native_cuda.status.json` (460 bytes, same bytes as kept `results/cells/4b_NONE_native_cuda.status.json`)
  - `results/interim_4b/cells/4b_NONE_native_cuda.stopcheck.json` (198 bytes, same bytes as kept `results/cells/4b_NONE_native_cuda.stopcheck.json`)
  - `results/interim_4b/cells/4b_STABLE_native_cuda.decisions.jsonl.gz` (151,917 bytes, same bytes as kept `results/cells/4b_STABLE_native_cuda.decisions.jsonl.gz`)
  - `results/interim_4b/cells/4b_STABLE_native_cuda.episodes.jsonl` (100,812 bytes, same bytes as kept `results/cells/4b_STABLE_native_cuda.episodes.jsonl`)
  - `results/interim_4b/cells/4b_STABLE_native_cuda.status.json` (463 bytes, same bytes as kept `results/cells/4b_STABLE_native_cuda.status.json`)
  - `results/interim_4b/cells/4b_STABLE_native_cuda.stopcheck.json` (218 bytes, same bytes as kept `results/cells/4b_STABLE_native_cuda.stopcheck.json`)
  - `results/interim_4b/cells/4b_STEP_native_cuda.decisions.jsonl.gz` (150,949 bytes, same bytes as kept `results/cells/4b_STEP_native_cuda.decisions.jsonl.gz`)
  - `results/interim_4b/cells/4b_STEP_native_cuda.episodes.jsonl` (100,480 bytes, same bytes as kept `results/cells/4b_STEP_native_cuda.episodes.jsonl`)
  - `results/interim_4b/cells/4b_STEP_native_cuda.status.json` (461 bytes, same bytes as kept `results/cells/4b_STEP_native_cuda.status.json`)
  - `results/interim_4b/cells/4b_STEP_native_cuda.stopcheck.json` (198 bytes, same bytes as kept `results/cells/4b_STEP_native_cuda.stopcheck.json`)

## Stored in a different form

No file was compressed by this import.

All 32 `.gz` files were already gzipped in the original folder and are byte-identical copies of the originals.

## Redaction

Applied to every copied text file, including the contents of gzipped files. Rules, and how many files each changed:

| Rule | Files changed |
|---|---|
| absolute path of the private workspace folder → `<capstone>` | 4 |
| absolute path of the local runtime folder → `<runtime>` | 0 |
| any other home-directory path → `<home>` | 0 |
| remaining local user name → `<user>` | 0 |
| AWS account number, also inside the S3 bucket name → `<aws-account>` | 6 |
| EC2 instance IDs → `<instance-id>` | 8 |
| EBS volume IDs → `<volume-id>` | 0 |
| security-group IDs → `<sg-id>` | 0 |
| subnet and VPC IDs → `<network-id>` | 0 |
| EC2 host names that embed a private IP address → `<ec2-host>` | 42 |
| the workstation's host name (and a campus Wi-Fi host name that embeds an IP address) → `<workstation>` | 22 |
| AWS SSO start URL → `<sso-url>` | 0 |
| names of people other than the two students → a role ("the sandbox administrator", "the advisor", "a third student") | 0 |
| links to private Google documents → removed | 0 |

No e-mail address, access key or token was found.

`README.md` was also edited for readers of this repository: a short summary, a pointer to these notes, an attribution line, definitions of the labels it uses, descriptive names and links in place of workspace experiment IDs, and notes where a later study corrected a number. No number was changed. References to files of the private workspace were reworded.

`checksums.json` identifies the original bytes. Files that were redacted, reworded (`README.md`) or compressed here will not match it, and files listed under "Left out" are absent.

## What a rerun needs that is not here

- Framework: ContrAgent `e517b35963bb405923fc627a8c3e49a8084011af` (`LiveEnforcer` and its 355 SOPBench contracts); ACORN `416bf9918025e98470d99da3180fe91b3cd37ee3` vendored but not used at run time.
- Data: UCSB SOPBench, `https://github.com/Leezekun/SOPBench` @ `8790ed7406acbd22270f90bd1c4038de3fc5db8f` (code MIT, data CC BY 4.0); episode list `configs/episodes.json` (SHA-256 `7cd69717…0a27`).
- Models: Qwen/Qwen3-4B-Instruct-2507 @ `cdbee75f17c01a7cc42f958dc650907174af0554`; Qwen/Qwen3-8B @ `b968826d9c46dd6066d109eabc6255188de91218` (thinking off). Engine: the explicit-cache engine and name mask copied from the fast-forward ablation (provenance in `configs/provenance.json`), HF Transformers 5.20.2, float32, eager attention, TF32 off, greedy.
- Hardware: test cells on AWS g6e.xlarge (one NVIDIA L40S 46,068 MiB, driver 595.112.07, CUDA 13.0, torch 2.14.1+cu130, Python 3.12.3, on-demand); harness, gates and pilot on an Apple M5 Max (MPS, torch 2.14.1, Python 3.12.10). Seed 20261123.
- The generated environment: `requirements.lock` lists the packages; `reproduce.sh` expects the runtime folder and, where used, `vendor/` next to it.
