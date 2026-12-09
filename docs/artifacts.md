# Archived artifacts

The import preserves the saved measurement CSVs and traces, schedules, task selections, environment manifests, code, figures, reports, and recorded validation outputs. The 24-tool extension keeps its separately named `extension_*` artifacts beside the eight-tool study because both share one runner and analyzer. The original refund cache and mask-only comparison remains under `refund_benchmark/experiment2/` with its own results. Pilots, failures, cache-disabled runs, and the stopped KYB relay trial retain their original labels.

## Offline analysis

Run `python3 docs/verify_findings.py` at the collection root to recompute headline aggregates from the compact episode measurements. For the original plotting and analysis scripts, use a disposable copy of the collection because those scripts regenerate reports, figures and CSVs in place. In that copy, restore the archived traces with:

```bash
find experiments related -type f -name '*.jsonl.gz' -exec gzip -kd -- {} +
```

Use the study’s locked Python environment and run its `analyze.py` from its own directory with `CS262A_ARCHIVE_ANALYSIS=1`. For `refund_benchmark/experiment2/`, use the refund study’s environment. For Customer Service and initial KYB, the original analyzer also reads the [pinned official benchmark](../dependencies/revisions.md#official-benchmark-inputs). No model server is needed for these analysis steps. The archive flag bypasses the historical workstation and pre-relocation source checks. The original validation records and hashes remain the evidence for those historical checks. Historical inference entry points and final audit scripts that check earlier artifacts may still require Raj’s original source workspace and layout.

During import, the seven `analyze.py` entry points were run against copies of the saved traces using existing environments. Headline and linked paired-estimate CSVs reproduced byte-for-byte. The 84 existing offline tests passed. The original inference commands and server build were inspected as provenance.

## Retained in a different form

- Twelve bulk traces were stored as lossless gzip files. The [trace archive manifest](trace-archives.json) maps each to its path relative to the original capstone directory, original size, and SHA-256 of the uncompressed content. The largest is the Customer Service primary trace, 109,504,264 bytes before compression. The original JSONL hashes were verified against the archives.
- The two-page original refund report lives in [docs/refund_benchmark](refund_benchmark/). Its Typst source and compiled PDF match the original `doc/main.typ` and `doc/main.pdf`. No separate project proposal or current poster source/PDF was found in the scoped sources.
- Setup paths and a few historical links were updated to fit this collection. The [portability diff](portability.patch) records the edits to imported source and text. The saved environment and checksum manifests continue to identify the original bytes.

## Omitted from the import

Paths in this section are relative to the original capstone directory.

- `experiments/refund_benchmark/models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf` is the 2,497,281,120-byte model. Its identity is recorded in the [model manifest](../experiments/raj/refund_benchmark/results/model_manifest.json). The model, package environments, extracted CUDA toolchain, llama.cpp build, and slot caches are reproducible runtime dependencies or generated state. Their server settings, model checks, and revisions are retained. Full official SOP-Bench checkouts were omitted in favor of pinned upstream retrieval and saved task-level evidence.
- `experiments/refund_benchmark/experiment2.zip` is a duplicate export, SHA-256 `2bbc16d5d62d828d6613eb871f48858df194ac58409a668310960d7ba4474634`. The completed experiment directory is retained. The render exports at `experiments/refund_benchmark/results/final-report-page-{1,2}.png` duplicate pages of the preserved PDF.
- The generated `logs/server.log` files and installation/build/download transcripts contain setup and server diagnostics. Compact phase/test logs, request timings, config and metrics dumps, warmups, and validation outputs are retained. Prior-artifact hash manifests also contain entries for omitted workstation files and upstream material.
- Standalone framework experiments and tracked output that had no link to the Raj run manifests stayed in their source checkouts. The imported framework source is scoped to the recorded packages and adapters. Benchmark contact-shaped strings in the KYB results were checked against the official dataset. The refund environment uses mock tools and input fixtures.

## Khris’s studies

The [three class studies](../experiments/khris/README.md#class-studies) are copied whole apart from vendored framework code and generated environments. The [ten earlier studies](../experiments/khris/README.md#earlier-studies-the-class-studies-read-from) are compact copies. Each study folder has an `IMPORT_NOTES.md` that lists what was omitted, which files were compressed, and what a rerun needs.

- **Check.** `python3 docs/verify_findings_khris.py` recomputes the checker timings from the raw samples, the live vLLM numbers from the per-request records, and the time split and refused-call shares from the per-episode logs of the earlier studies. It needs no model and no third-party package.
- **Offline analysis.** In a disposable copy, the analysis steps of the checker scaling sweep and of the live vLLM run regenerated their saved tables byte-for-byte without edits; the live vLLM run’s 40 offline tests passed. The cost accounting’s 41 offline tests passed and one was skipped because it needs the tokenizer. Its gate and figure steps, and the parallel tool call study’s replay, still read the original workspace’s folder names and the vendored framework copies, so they do not run from this collection as it stands.
- **Identifiers replaced.** Workstation paths, cloud account and instance identifiers, internal host names and names of people outside the team were replaced by placeholders in every file, data included. No diff of these replacements is kept, because it would restate what was removed. Saved `checksums.json` files and the live vLLM run’s `configs/frozen_sha256.json` identify the original bytes; the files that no longer match are listed in each `IMPORT_NOTES.md`.
- **Wording.** Study READMEs were reworded to replace short workspace labels with study names and to define condition labels. Requests, plans, progress logs, code and data keep their original wording apart from the replaced identifiers. The [index](../experiments/khris/README.md#names-that-remain-in-data-files-and-records) maps the labels that remain.
- **Omitted.** Vendored ACORN and ContrAgent copies, benchmark dataset files, models, tensor dumps of the cache composition pilot (87 MB), its BFCL item dump (40 MB), the nine largest prompt-token files of the tool-count scaling study (39 MB), and exact duplicates in the native-catalog study (3 MB). Capstone experiments on task success that no class study reads are not part of this collection.
- **Benchmark excerpts.** Prompts and traces quote Amazon SOP-Bench (CC BY-NC 4.0), UCSB SOPBench (data CC BY 4.0) and BFCL (Apache 2.0) and keep those terms.
