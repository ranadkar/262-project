# Local refund benchmark

Run commands from this directory. Python dependencies are managed only by `uv`.
The recorded ACORN and ContrAgent source exports are installed as non-editable
isolated builds. See the [dependency revisions](../../../dependencies/revisions.md).

```bash
bash setup.sh
uv run pytest -q
bash serve.sh > logs/server.log 2>&1
```

Use another terminal after the server logs that it is listening:

```bash
uv run benchmark.py | tee logs/benchmark.log
uv run analyze.py
cd ../../..
typst compile docs/refund_benchmark/main.typ docs/refund_benchmark/main.pdf
```

`benchmark.py` verifies native tool calling, runs three complete warmup episodes
and a forced-tool request, then runs all 60 measured episodes. It refuses to
overwrite `results/episodes.jsonl`; preserve that file before repeating, or
provide `--out results/another_run.jsonl`. The analyzer intentionally reads the
primary `results/episodes.jsonl` file. `--smoke-only` runs preflight only;
`--skip-warmup` is for an already warmed server. Three conditions share one
loop, one native ACORN OpenAI-compatible model adapter (subclassed only to add
fixed request settings and timing), identical procedure, tools, cases and
limits. ACORN control uses its documented embedding API, not a handwritten
planner. Each model response and each symbolic action consume one loop step;
multiple calls in a response, if returned despite parallel_tool_calls=false,
are executed sequentially and independently checked.

The existing CUDA 12.0 toolkit rejects system GCC 13. The installed Clang 14
also failed against GCC 13 C++ headers. `setup.sh` downloads Ubuntu GCC 12
packages and extracts them locally with `dpkg-deb`; no sudo or system package
installation is required. The CUDA build targets compute capability 8.9.
The [artifact notes](../../../docs/artifacts.md) list the original build diagnostics left outside the collection.

Pinned llama.cpp commit:
`19ff817fb25e9a1b838b1d7f9f4325f7bf9779c4`.
Pinned GGUF repository revision:
`a06e946bb6b655725eafa393f4a9745d460374c9`.
`uv.lock` pins Python dependencies. Source commits of both frameworks, GPU
details and settings are recorded in `results/environment.json`. The GGUF
manifest verifies local SHA-256 against Hugging Face LFS metadata.

Files:

- `policy.yaml`: four shared trace properties, imported natively by ACORN.
- `tasks.json`: 10 normal and 10 conflicting requests, fixed before measurement.
- `benchmark.py`: common loop, instrumented local adapter and independent audit.
- `tests/test_contracts.py`: exhaustive finite trace and online integration tests.
- `results/episodes.jsonl`: all 60 raw episodes, full model requests/responses,
  actual tool results, attempted/blocked actions, schema lists and server timings.
- `results/warmup_and_tool_smoke.json`: excluded warmup and tool preflight data.
- `results/episode_metrics.csv`: scalar per-episode measurements.
- `summary.csv`: overall, normal and conflicting condition aggregates.
- `results/summary.json`: precise aggregate data and paired bootstrap interval.
- `report.md`: observed findings and limitations.
- [Typst write-up](../../../docs/refund_benchmark/main.typ) and [compiled PDF](../../../docs/refund_benchmark/main.pdf).

The independent Python auditor reads records made inside tool functions. The
controller's verdict is never used to score task success or compliance; native
replay is retained as a cross-check. The verification tool always returns
`verified=true`, so call precedence and successful-verification precedence are
equivalent here. The contract library allows a session without a refund; task
success separately requires the complete authorized workflow. Extra receipts
after a valid refund are not prohibited by the four requested policies.

Wall time includes fresh session/controller creation, routing, inference, tools
and finalization, and excludes auditing and disk writes. Inference time is the
server's `prompt_ms + predicted_ms`. Caching is disabled and checked in every
response. Symbolic turns have zero exposed schemas; means over model turns
exclude them. Attempted, blocked and executed violation *event* counts count
one proposal/position even when multiple rules fail; raw traces and CSV also
retain executed rule-hit counts. A finish attempt with an outstanding receipt
is a violating proposal, and an owed receipt at episode end is an executed
trace violation. Normal termination and policy compliance are both required
for task success; an outcome-only metric is recorded separately.
