# Import notes

Original folder: `Experiments/KV4_distractor_scaling` in the private capstone workspace. Copied on 2026-12-09 as a compact copy: documents, code, configuration, summary and analysis outputs, gate records and per-episode or per-request logs, with private identifiers removed. The README was edited for readers (see below); every other text file is a record and was changed only by the redaction rules.

## Included

| Folder | Files | Stored bytes |
|---|---|---|
| top level | 9 | 107,179 |
| `configs` | 7 | 232,505 |
| `results` | 63 | 12,979,734 |
| `scripts` | 23 | 111,598 |
| `tests` | 12 | 46,584 |
| **total** (this file excluded) | 114 | 13,477,600 |

Largest file: `results/cells/4b_STABLE_50_near_cuda.prompts.jsonl.gz` (2,373,516 bytes).

Three cells are stored once, in the live vLLM run's folder, because that study replays them: `results/cells/4b_STEP_M_native_na_cuda`, `4b_STABLE_native_far_cuda` and `4b_STABLE_200_far_cuda` (`.jsonl` and `.prompts.jsonl.gz`) were byte-identical in the original workspace to the copies now in `../live_vllm_tool_lists/data/` (those copies went through that study's own import and redaction). Prompt token records (`*.prompts.jsonl.gz`) were kept for the smallest cells until the folder reached about 15 MB; the nine largest are left out (listed below).

## Left out

| What | Why | Size |
|---|---|---|
| `vendor/` | vendored framework clones: ACORN `416bf9918025e98470d99da3180fe91b3cd37ee3`, ContrAgent `e517b35963bb405923fc627a8c3e49a8084011af`, unmodified | 33,188,152 bytes, 529 files |
| `.runtime` (symlink, not followed) | generated runtime: venv, Hugging Face model caches (4B and 8B), SOP-Bench packs | about 24.7 GB |
| `.omc/` | assistant session state | 17,538 bytes, 15 files |
| `__pycache__/`, `.pytest_cache/` | Python and pytest caches | 425,391 bytes |
| 6 files (listed below) | byte-identical source copy is in ../live_vllm_tool_lists/data/ (not duplicated) | 10,447,478 bytes |
| 9 files (listed below) | priority-4 per-request record left out to fit the size budget (largest first) | 39,260,663 bytes |

Files in the multi-file rows above:

- byte-identical source copy is in ../live_vllm_tool_lists/data/ (not duplicated):
  - `results/cells/4b_STABLE_200_far_cuda.jsonl` (424,795 bytes)
  - `results/cells/4b_STABLE_200_far_cuda.prompts.jsonl.gz` (8,680,374 bytes)
  - `results/cells/4b_STABLE_native_far_cuda.jsonl` (405,783 bytes)
  - `results/cells/4b_STABLE_native_far_cuda.prompts.jsonl.gz` (274,711 bytes)
  - `results/cells/4b_STEP_M_native_na_cuda.jsonl` (408,879 bytes)
  - `results/cells/4b_STEP_M_native_na_cuda.prompts.jsonl.gz` (252,936 bytes)
- priority-4 per-request record left out to fit the size budget (largest first):
  - `results/cells/4b_FULLINV_200_far_cuda.prompts.jsonl.gz` (11,010,814 bytes)
  - `results/cells/4b_FULLINV_50_far_cuda.prompts.jsonl.gz` (3,716,542 bytes)
  - `results/cells/4b_FULLINV_50_near_cuda.prompts.jsonl.gz` (2,889,822 bytes)
  - `results/cells/4b_STABLE_100_far_cuda.prompts.jsonl.gz` (4,991,565 bytes)
  - `results/cells/4b_STABLE_50_far_cuda.prompts.jsonl.gz` (3,164,209 bytes)
  - `results/cells/8b_FULLINV_50_far_cuda.prompts.jsonl.gz` (3,598,620 bytes)
  - `results/cells/8b_FULLINV_50_near_cuda.prompts.jsonl.gz` (2,595,880 bytes)
  - `results/cells/8b_STABLE_100_far_cuda.prompts.jsonl.gz` (4,597,289 bytes)
  - `results/cells/8b_STABLE_50_far_cuda.prompts.jsonl.gz` (2,695,922 bytes)

## Stored in a different form

These files were plain text in the original folder and are stored here with `gzip -n -9` (`.gz` added to the name): every `.jsonl` over 100 KB (lowered from the default 1 MB so that the per-episode logs fit the size budget) and any other text file over 1 MB. Sizes and SHA-256 are of the uncompressed bytes as stored here, that is after redaction; where the redaction column is not empty, the original bytes differed.

| Stored as | Original path | Uncompressed bytes | SHA-256 (uncompressed, as stored) | Redacted |
|---|---|---|---|---|
| `results/cells/4b_FULLINV_200_far_cuda.jsonl.gz` | `results/cells/4b_FULLINV_200_far_cuda.jsonl` | 525,551 | `5a37d4ff451fafc715ed9dcc032be3c4a3a34cf9e9d9328f659ae43f016f9e78` | ec2 host name (60) |
| `results/cells/4b_FULLINV_50_far_cuda.jsonl.gz` | `results/cells/4b_FULLINV_50_far_cuda.jsonl` | 486,338 | `a7ec8dd7e9f0fbc954d694a0093431b728caecee8cc381dfa378a92dd59789c8` | ec2 host name (60) |
| `results/cells/4b_FULLINV_50_near_cuda.jsonl.gz` | `results/cells/4b_FULLINV_50_near_cuda.jsonl` | 532,490 | `5f994a94261ddd9cf54d42dcc4f4366d15ce02231f7e603d0a44f0b17b2606f2` | ec2 host name (60) |
| `results/cells/4b_FULLINV_native_far_mps.jsonl.gz` | `results/cells/4b_FULLINV_native_far_mps.jsonl` | 501,534 | `cb8f254199e0d507f650a23cd9ab685581afb78910fa45afb2a71b3c7bda810e` | workstation host name (60) |
| `results/cells/4b_HINT_native_na_mps.jsonl.gz` | `results/cells/4b_HINT_native_na_mps.jsonl` | 445,636 | `e37a816de9dc8f4d790a7a22560e82b586dc74b57c81de6625e99002814cdb6d` | workstation host name (60) |
| `results/cells/4b_STABLE_100_far_cuda.jsonl.gz` | `results/cells/4b_STABLE_100_far_cuda.jsonl` | 420,695 | `56233732d76e5485171cb599bd9aa43b77693af91dd2835056a6180a822e3319` | ec2 host name (60) |
| `results/cells/4b_STABLE_25_far_cuda.jsonl.gz` | `results/cells/4b_STABLE_25_far_cuda.jsonl` | 401,640 | `2ae8b4e988682b2374c5b375904398e76d1a06aeb99af7bf10a7e3c0cbd85181` | ec2 host name (60) |
| `results/cells/4b_STABLE_25_near_cuda.jsonl.gz` | `results/cells/4b_STABLE_25_near_cuda.jsonl` | 407,131 | `86ad8c6215671e73c3cea1ca48d82c77376829a7c1277852fbe713e0525d1e84` | ec2 host name (60) |
| `results/cells/4b_STABLE_50_far_cuda.jsonl.gz` | `results/cells/4b_STABLE_50_far_cuda.jsonl` | 406,107 | `84d711b1c33e95cccc9fc0379ad2c1b0e24ec9dd3fc96852728426eb59bcc598` | ec2 host name (60) |
| `results/cells/4b_STABLE_50_near_cuda.jsonl.gz` | `results/cells/4b_STABLE_50_near_cuda.jsonl` | 412,009 | `8bf37cdc7bdeaa525ca05bd6aacf394843cc09ebf3645d2d893b8ae866b7eaad` | ec2 host name (60) |
| `results/cells/4b_STEP_M_native_na_mps.jsonl.gz` | `results/cells/4b_STEP_M_native_na_mps.jsonl` | 406,247 | `842b3028c6d61c81f0df1a412433307a38c7dc3dacca7be6dd93b83a76dc2876` | workstation host name (60) |
| `results/cells/8b_FULLINV_50_far_cuda.jsonl.gz` | `results/cells/8b_FULLINV_50_far_cuda.jsonl` | 510,911 | `c457ff1b3c5fa92dcce3423bd878f8d326138072c965e38aa2948d05d9c7ac81` | ec2 host name (60) |
| `results/cells/8b_FULLINV_50_near_cuda.jsonl.gz` | `results/cells/8b_FULLINV_50_near_cuda.jsonl` | 484,828 | `0f00994b7c4437c3f202b7bf61c7718374222a8b07d51cb30034d2db9362709d` | ec2 host name (60) |
| `results/cells/8b_FULLINV_native_far_cuda.jsonl.gz` | `results/cells/8b_FULLINV_native_far_cuda.jsonl` | 461,228 | `b1ab98e898cefdf34b130c174110d22ce009d5ad03ecfd10e5abf3a6765bc9c0` | ec2 host name (60) |
| `results/cells/8b_HINT_native_na_cuda.jsonl.gz` | `results/cells/8b_HINT_native_na_cuda.jsonl` | 397,244 | `51592d15e1494f6a3bbf24647049ccca23b95f87ca1de2098b31a5f493673da6` | ec2 host name (60) |
| `results/cells/8b_STABLE_100_far_cuda.jsonl.gz` | `results/cells/8b_STABLE_100_far_cuda.jsonl` | 400,214 | `2d9fd90643672a223f4dc88f5b9423eb56ad2935e6f5dcac843e710a7a0d0f7a` | ec2 host name (60) |
| `results/cells/8b_STABLE_25_far_cuda.jsonl.gz` | `results/cells/8b_STABLE_25_far_cuda.jsonl` | 384,458 | `375b32d45504c86fe9e2ab1b97290639865dc68801174865ac19530660ceb364` | ec2 host name (60) |
| `results/cells/8b_STABLE_25_near_cuda.jsonl.gz` | `results/cells/8b_STABLE_25_near_cuda.jsonl` | 379,504 | `635626a024d0d9316ca250d0b44b198f39be815aba2448e28354140141da723a` | ec2 host name (60) |
| `results/cells/8b_STABLE_50_far_cuda.jsonl.gz` | `results/cells/8b_STABLE_50_far_cuda.jsonl` | 388,072 | `c01aeac21aec534a42451337a736c586feb8de8a34a29abb7e226f0e03e3615f` | ec2 host name (60) |
| `results/cells/8b_STABLE_50_near_cuda.jsonl.gz` | `results/cells/8b_STABLE_50_near_cuda.jsonl` | 387,171 | `59ccefb0168bd3035c6cb2f2d01dccd6d25d296578d040ff39350628cf5d2a78` | ec2 host name (60) |
| `results/cells/8b_STABLE_native_far_cuda.jsonl.gz` | `results/cells/8b_STABLE_native_far_cuda.jsonl` | 381,504 | `b613a3c65f3ce1245aebd3565d896489128a68232ee5a93f8c098099facd3703` | ec2 host name (60) |
| `results/cells/8b_STEP_M_native_na_cuda.jsonl.gz` | `results/cells/8b_STEP_M_native_na_cuda.jsonl` | 358,133 | `850852cb10c76a5ef2fb808cceef6b02e94ac3b681b7b299c7b111614b700fba` | ec2 host name (60) |
| `results/cells/8b_STEP_native_na_cuda.jsonl.gz` | `results/cells/8b_STEP_native_na_cuda.jsonl` | 365,940 | `c39c344db6bccbcdc92f04b63cbfb8faa11dd639fd7d2fb9fea137ff75439ad6` | ec2 host name (60) |
| `results/g3_cuda.jsonl.gz` | `results/g3_cuda.jsonl` | 217,928 | `d49b70a4f5eff31b4904eadf075f3d8a5cf200dd287f2c7162f11eac413b2bb8` |  |
| `results/latency_4b_c1.jsonl.gz` | `results/latency_4b_c1.jsonl` | 507,604 | `db29e9d9854867fb85c4aad3e2d40df12d1f89915f753615bc5c3dca8e48e83c` | ec2 host name (1) |
| `results/latency_4b_c32.jsonl.gz` | `results/latency_4b_c32.jsonl` | 508,414 | `0b71fa8dcd32001b0dd81a7d4d6bdfa2ec9030b2ae6b3ff361c28066bb5d01a0` | ec2 host name (1) |
| `results/latency_4b_c8.jsonl.gz` | `results/latency_4b_c8.jsonl` | 506,938 | `ad8602e0aa315e04845437030b803016566bf14262a40fa789a905501109d77d` | ec2 host name (1) |
| `results/latency_8b_c1.jsonl.gz` | `results/latency_8b_c1.jsonl` | 388,572 | `552ee4b334d243e42c850e8002c5e4032a716eac5a6bbee4040d394ce0c05c81` | ec2 host name (1) |
| `results/latency_8b_c32.jsonl.gz` | `results/latency_8b_c32.jsonl` | 389,648 | `900e42e9868de0ffd07b8a0166d46b0dbd9ca3ec319813444ec741b20fa74982` | ec2 host name (1) |
| `results/latency_8b_c8.jsonl.gz` | `results/latency_8b_c8.jsonl` | 388,142 | `9da7b7bf805c902cff4850c4535a237ff878a1887b76ded209d8e0fea69e37d6` | ec2 host name (1) |

The other 15 `.gz` files were already gzipped in the original folder and are byte-identical copies of the originals.

## Redaction

Applied to every copied text file, including the contents of gzipped files. Rules, and how many files each changed:

| Rule | Files changed |
|---|---|
| absolute path of the private workspace folder → `<capstone>` | 0 |
| absolute path of the local runtime folder → `<runtime>` | 0 |
| any other home-directory path → `<home>` | 0 |
| remaining local user name → `<user>` | 0 |
| AWS account number, also inside the S3 bucket name → `<aws-account>` | 9 |
| EC2 instance IDs → `<instance-id>` | 3 |
| EBS volume IDs → `<volume-id>` | 0 |
| security-group IDs → `<sg-id>` | 0 |
| subnet and VPC IDs → `<network-id>` | 0 |
| EC2 host names that embed a private IP address → `<ec2-host>` | 28 |
| the workstation's host name (and a campus Wi-Fi host name that embeds an IP address) → `<workstation>` | 4 |
| AWS SSO start URL → `<sso-url>` | 0 |
| names of people other than the two students → a role ("the sandbox administrator", "the advisor", "a third student") | 5 |
| links to private Google documents → removed | 0 |

No e-mail address, access key or token was found.

`README.md` was also edited for readers of this repository: a short summary, a pointer to these notes, an attribution line, definitions of the labels it uses, descriptive names and links in place of workspace experiment IDs, and notes where a later study corrected a number. No number was changed. References to files of the private workspace were reworded.

`checksums.json` identifies the original bytes. Files that were redacted, reworded (`README.md`) or compressed here will not match it, and files listed under "Left out" are absent.

## What a rerun needs that is not here

- Frameworks: ACORN `416bf9918025e98470d99da3180fe91b3cd37ee3`, ContrAgent `e517b35963bb405923fc627a8c3e49a8084011af`, unmodified clones under `vendor/`.
- Data: Amazon SOP-Bench, Hugging Face dataset `amazon/sop-bench` (`data/<domain>/`; CC BY-NC 4.0; per-file SHA-256 in `environment.json`); far distractors also use BFCL function definitions (Apache 2.0); data hashes in `configs/data_sha256.json`.
- Models: Qwen/Qwen3-4B-Instruct-2507 @ `cdbee75f17c01a7cc42f958dc650907174af0554`; Qwen/Qwen3-8B @ `b968826d9c46dd6066d109eabc6255188de91218` (thinking off). Closed loop: HF Transformers 5.20.2, float32, greedy, on an Apple M5 Max (MPS, torch 2.14.1) and on AWS g6e.xlarge (one NVIDIA L40S, torch 2.14.1+cu130, TF32 off); each result line records its machine.
- Latency replay: vLLM 0.31.0 (torch 2.13.0+cu130, bf16, prefix caching on) on an on-demand g6e.xlarge, NVIDIA L40S, driver 595.112.07; run metadata is the first line of each `results/latency_*.jsonl.gz`.
- Seeds: 20261026 (episodes), 20261101 (analysis).
- The generated environment: `requirements.lock` lists the packages; `reproduce.sh` expects the runtime folder and, where used, `vendor/` next to it.
