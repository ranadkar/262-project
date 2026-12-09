# Import notes

Original folder: `Experiments/P1_parallel_tool_calls` in the private capstone workspace. Copied on 2026-12-09 as a compact copy: documents, code, configuration, summary and analysis outputs, gate records and per-episode or per-request logs, with private identifiers removed. The README was edited for readers (see below); every other text file is a record and was changed only by the redaction rules.

## Included

| Folder | Files | Stored bytes |
|---|---|---|
| top level | 9 | 46,971 |
| `configs` | 2 | 15,490 |
| `inputs` | 8 | 329,883 |
| `results` | 29 | 442,305 |
| `scripts` | 8 | 58,804 |
| `tests` | 2 | 10,355 |
| **total** (this file excluded) | 58 | 903,808 |

Largest file: `results/summary.json` (89,095 bytes).

`inputs/fastforward_off_cells/` was added on import: the eight episode logs `*_ffoff.jsonl` of the fast-forward ablation (original folder `KV5_fastforward_ablation/results/cells/`), which this study replays (`configs/cells.json`, amendment A1). The fast-forward ablation itself, including its prompt token records, is not in this repository.

## Left out

| What | Why | Size |
|---|---|---|
| `vendor/` | vendored framework copies: ACORN `416bf9918025e98470d99da3180fe91b3cd37ee3`, ContrAgent `e517b35963bb405923fc627a8c3e49a8084011af`, unmodified (copied from the fast-forward ablation) | 4,579,482 bytes, 286 files |
| `.runtime` (symlink, not followed) | links to the approximate KV reuse study's venv and SOP-Bench packs | about 0.9 GB |
| `.omc/` | assistant session state | 1,641 bytes, 4 files |
| `__pycache__/`, `.pytest_cache/` | Python and pytest caches | 154,316 bytes |

## Stored in a different form

These files were plain text in the original folder and are stored here with `gzip -n -9` (`.gz` added to the name): every `.jsonl` over 100 KB (lowered from the default 1 MB so that the per-episode logs fit the size budget) and any other text file over 1 MB. Sizes and SHA-256 are of the uncompressed bytes as stored here, that is after redaction; where the redaction column is not empty, the original bytes differed.

| Stored as | Original path | Uncompressed bytes | SHA-256 (uncompressed, as stored) | Redacted |
|---|---|---|---|---|
| `inputs/fastforward_off_cells/4b_FULLINV_native_far_mps_ffoff.jsonl.gz` | `../KV5_fastforward_ablation/results/cells/4b_FULLINV_native_far_mps_ffoff.jsonl` | 680,582 | `fdb4c945d4d2fe5df4551f2d0f4bec6237da457a871f14784c055a02fafa66b2` | workstation host name (60) |
| `inputs/fastforward_off_cells/4b_STABLE_native_far_mps_ffoff.jsonl.gz` | `../KV5_fastforward_ablation/results/cells/4b_STABLE_native_far_mps_ffoff.jsonl` | 559,736 | `484fb35764f7e2f126d88e01f2b6574becac4de6ac79e8e592a4a032a477881f` | workstation host name (60) |
| `inputs/fastforward_off_cells/4b_STEP_M_native_na_mps_ffoff.jsonl.gz` | `../KV5_fastforward_ablation/results/cells/4b_STEP_M_native_na_mps_ffoff.jsonl` | 500,277 | `4bcc1d53f335941e9e9e2b316f4e8c2bae7d949000a6eeb67277496dbf655657` | workstation host name (60) |
| `inputs/fastforward_off_cells/4b_STEP_native_na_mps_ffoff.jsonl.gz` | `../KV5_fastforward_ablation/results/cells/4b_STEP_native_na_mps_ffoff.jsonl` | 550,974 | `5d4eedc88673f47e2c13163c75cc4f179fb04ddbdee3300b2fd49b440a98a8dc` | workstation host name (60) |
| `inputs/fastforward_off_cells/8b_FULLINV_native_far_cuda_ffoff.jsonl.gz` | `../KV5_fastforward_ablation/results/cells/8b_FULLINV_native_far_cuda_ffoff.jsonl` | 566,001 | `1b9d75f9199f4e844bea1c70828097055dde64fcb00b755791b944fe9bfdf03f` | ec2 host name (60) |
| `inputs/fastforward_off_cells/8b_STABLE_native_far_cuda_ffoff.jsonl.gz` | `../KV5_fastforward_ablation/results/cells/8b_STABLE_native_far_cuda_ffoff.jsonl` | 480,761 | `6258aa93bf79d57ff295193929ff90b2e66b3265e40874c420fb7311831a33c1` | ec2 host name (60) |
| `inputs/fastforward_off_cells/8b_STEP_M_native_na_cuda_ffoff.jsonl.gz` | `../KV5_fastforward_ablation/results/cells/8b_STEP_M_native_na_cuda_ffoff.jsonl` | 457,930 | `137a12328360804848f9678dfd474755739b3b7f29aefe2faa9c8a1da63177bc` | ec2 host name (60) |
| `inputs/fastforward_off_cells/8b_STEP_native_na_cuda_ffoff.jsonl.gz` | `../KV5_fastforward_ablation/results/cells/8b_STEP_native_na_cuda_ffoff.jsonl` | 467,308 | `f90b4bd8548ebb2f5d058889fc408ec9674e27a0258021e4edbd45f03a7d0683` | ec2 host name (60) |
| `results/oracle.jsonl.gz` | `results/oracle.jsonl` | 507,206 | `9101e89b60f8406489687956a4177b11bc30f604e462b72dfdfd28d56bf25306` |  |
| `results/replay/4b_FULLINV_native_far_mps.jsonl.gz` | `results/replay/4b_FULLINV_native_far_mps.jsonl` | 206,267 | `87b21fea56ae565b63c13d606dc1d076957cdf7de254ed70edb421e5073900dd` |  |
| `results/replay/4b_FULLINV_native_far_mps_ffoff.jsonl.gz` | `results/replay/4b_FULLINV_native_far_mps_ffoff.jsonl` | 224,971 | `0bd9f9d404d00564d9cade4d1670b8831b42c01297b0ad0664a93925c3fd22d1` |  |
| `results/replay/4b_HINT_native_na_mps.jsonl.gz` | `results/replay/4b_HINT_native_na_mps.jsonl` | 234,401 | `42c84aeee7673d0ac5fefc12d44e4fdffe4d48da25743788cbb855ff363c6482` |  |
| `results/replay/4b_STABLE_native_far_cuda.jsonl.gz` | `results/replay/4b_STABLE_native_far_cuda.jsonl` | 207,701 | `80a56331e8249378187c0eed18431a7deed838cef90206fb178b97197bd7672e` |  |
| `results/replay/4b_STABLE_native_far_mps_ffoff.jsonl.gz` | `results/replay/4b_STABLE_native_far_mps_ffoff.jsonl` | 218,977 | `4d1139006f812bdb9da0fcbed27bab4d3863351ad7da600aafdc939fbc5bfc77` |  |
| `results/replay/4b_STEP_M_native_na_cuda.jsonl.gz` | `results/replay/4b_STEP_M_native_na_cuda.jsonl` | 194,391 | `b20759632b00c20284df8bc3cc0d6bb3df1ce069842c9f1c2fc98d074423fbd9` |  |
| `results/replay/4b_STEP_M_native_na_mps.jsonl.gz` | `results/replay/4b_STEP_M_native_na_mps.jsonl` | 194,325 | `24f6bd2d68052d90614440edbdc1ff19a8dcfe0ba01e25b941d1e82c05d965ef` |  |
| `results/replay/4b_STEP_M_native_na_mps_ffoff.jsonl.gz` | `results/replay/4b_STEP_M_native_na_mps_ffoff.jsonl` | 200,897 | `d80b01d9631ad8c6fffb865e2af974a66588dba7dab7b1f9943446970bd76613` |  |
| `results/replay/4b_STEP_native_na_mps_ffoff.jsonl.gz` | `results/replay/4b_STEP_native_na_mps_ffoff.jsonl` | 197,097 | `0c529ed23423599352a0ad7045859f93e7b786cd9476f52abad35adef0080267` |  |
| `results/replay/8b_FULLINV_native_far_cuda.jsonl.gz` | `results/replay/8b_FULLINV_native_far_cuda.jsonl` | 209,415 | `6065719995a7089d8b70154da44429b83e31e859478f5fa7fce9600a20bf8461` |  |
| `results/replay/8b_FULLINV_native_far_cuda_ffoff.jsonl.gz` | `results/replay/8b_FULLINV_native_far_cuda_ffoff.jsonl` | 220,162 | `d269d51e875c6d7ba35cf2ed06d46499aa50afb80c41b3400dee1e0c687543f2` |  |
| `results/replay/8b_HINT_native_na_cuda.jsonl.gz` | `results/replay/8b_HINT_native_na_cuda.jsonl` | 225,759 | `84604dae3b17c021f4e885d42ec3fa81be76fd99b5c4030d0292ef82398fed78` |  |
| `results/replay/8b_STABLE_native_far_cuda.jsonl.gz` | `results/replay/8b_STABLE_native_far_cuda.jsonl` | 204,705 | `77faef622f9766571fcae187a1700030dd6878be85eacdffb5dce2a978c7cc57` |  |
| `results/replay/8b_STABLE_native_far_cuda_ffoff.jsonl.gz` | `results/replay/8b_STABLE_native_far_cuda_ffoff.jsonl` | 212,774 | `40cdd00e1cee99fc128eb4ca2c53a9b2927846c8d1d46a2de4263392178854de` |  |
| `results/replay/8b_STEP_M_native_na_cuda.jsonl.gz` | `results/replay/8b_STEP_M_native_na_cuda.jsonl` | 196,677 | `7b22bc484e17c61a59b32f190939a204bcfbeb202bcbf458c3ae6000ee2d8f0c` |  |
| `results/replay/8b_STEP_M_native_na_cuda_ffoff.jsonl.gz` | `results/replay/8b_STEP_M_native_na_cuda_ffoff.jsonl` | 204,743 | `816763fc44a4f37f457a04e12476ddf934cd3285cab8226713e9f687a71c7f77` |  |
| `results/replay/8b_STEP_native_na_cuda.jsonl.gz` | `results/replay/8b_STEP_native_na_cuda.jsonl` | 198,020 | `d51d3a7799bef93e246940e60b2b4bbd683a08e20c0b0e6e48802305b4395e86` |  |
| `results/replay/8b_STEP_native_na_cuda_ffoff.jsonl.gz` | `results/replay/8b_STEP_native_na_cuda_ffoff.jsonl` | 206,781 | `16a4b916ebeeda4a75e0bb49d6d2952afb9081a78a67b02fbbdaeb4100b78cb9` |  |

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
| EC2 host names that embed a private IP address → `<ec2-host>` | 4 |
| the workstation's host name (and a campus Wi-Fi host name that embeds an IP address) → `<workstation>` | 4 |
| AWS SSO start URL → `<sso-url>` | 0 |
| names of people other than the two students → a role ("the sandbox administrator", "the advisor", "a third student") | 0 |
| links to private Google documents → removed | 0 |

No e-mail address, access key or token was found.

`README.md` was also edited for readers of this repository: a short summary, a pointer to these notes, an attribution line, definitions of the labels it uses, descriptive names and links in place of workspace experiment IDs, and notes where a later study corrected a number. No number was changed. References to files of the private workspace were reworded.

`checksums.json` identifies the original bytes. Files that were redacted, reworded (`README.md`) or compressed here will not match it, and files listed under "Left out" are absent.

## What a rerun needs that is not here

- Frameworks: ACORN `416bf9918025e98470d99da3180fe91b3cd37ee3`, ContrAgent `e517b35963bb405923fc627a8c3e49a8084011af`, unmodified copies under `vendor/`.
- Data: Amazon SOP-Bench, Hugging Face dataset `amazon/sop-bench` (`data/<domain>/`; CC BY-NC 4.0; per-file SHA-256 in `environment.json`); inputs are the logged episodes listed in `configs/cells.json` (ten cells of the tool-count scaling study, eight of the fast-forward ablation) and `configs/data_sha256.json`.
- No model inference. The logs were produced by Qwen/Qwen3-4B-Instruct-2507 @ `cdbee75f17c01a7cc42f958dc650907174af0554` and Qwen/Qwen3-8B @ `b968826d9c46dd6066d109eabc6255188de91218` (thinking off); LLM times come from the tool-count scaling study's vLLM 0.31.0 replay on one NVIDIA L40S (bf16, concurrency 1).
- Hardware: Apple M5 Max, 48 GB, macOS 27.0.1, Python 3.12.10. Seed 20261116.
- Paths: `scripts/common.py` reads the inputs from the original sibling folders `../KV4_distractor_scaling/results/` and `../KV5_fastforward_ablation/results/cells/`. Here they are `../tool_count_scaling/results/` (cell logs gzipped; two cells in `../live_vllm_tool_lists/data/`) and `inputs/fastforward_off_cells/` (gzipped), so a rerun needs those paths restored.
- The generated environment: `requirements.lock` lists the packages; `reproduce.sh` expects the runtime folder and, where used, `vendor/` next to it.
