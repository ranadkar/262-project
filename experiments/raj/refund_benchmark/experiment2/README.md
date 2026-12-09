# Experiment 2: masking, fast-forward and exact-prefix KV reuse

This directory preserves Experiment 1 and reuses its model, pinned llama.cpp
binary, `uv` environment, tasks, policy, tool implementations and independent
auditor. No changes are made to either framework repository.

From the parent `refund_benchmark/` directory:

```bash
uv pip install -r experiment2/requirements-analysis.txt
uv run --no-sync pytest -q tests experiment2/test_experiment2.py
bash experiment2/serve.sh > experiment2/logs/server.log 2>&1
```

In another terminal, after the server is healthy:

```bash
uv run --no-sync experiment2/run.py --repetitions 3 > experiment2/logs/run.log 2>&1
uv run --no-sync experiment2/analyze.py
```

Use `--no-sync` to reuse the existing environment with the added plotting
packages without editing Experiment 1's `pyproject.toml` or `uv.lock`. Exact
installed versions are saved in `results/environment.json`. The run refuses
to overwrite `results/episodes.jsonl`; archive a completed run before
repeating. `--validate-only` runs cache validation and the six warmup episodes
without creating a measured episode file. The analyzer expects the full
three-repetition, 360-episode design.

`common_loop.py` is copied from Experiment 1's `run_episode` with exactly one
assignment changed: controller selection. `loop_diff.patch` shows the entire
functional difference, and an AST-based test checks that every other loop
statement is unchanged. The `contragent` condition uses native external hooks;
`mask_only` uses native `acorn.Controller(control_mode="mask", cache=False)`;
`acorn_full` uses `control_mode="full"`. Native `route()` in mask mode returns
`NEURAL_CHOICE` for singleton actions and `execute()` verifies model proposals.
There is no custom planner or hidden symbolic receipt execution in mask-only.
The `cache=False` controller argument disables the symbolic probe cache,
independently of llama.cpp's KV setting.

The original loop's end-of-session handling is also preserved. ContrAgent
uses `guard_finish`; ACORN reports native finalization violations. The imported
strong-next rule narrows the next tool to the receipt, but if a mask-only model
finishes with text instead of calling that singleton tool, the auditor scores
the missing receipt as a violation. The experiment does not repair that failure
with fast-forward or change the contract to make it pass.

Server setup is shared by both cache settings. `cache_prompt` is switched per
request; `id_slot=0` and `n_cache_reuse=0` are explicit. `--cache-ram 0` disables
the server's separate RAM prompt store, while the active slot can retain exact
prefix KV. `--no-cache-idle-slots` avoids a second cache path. Non-prefix KV
shifting is disabled by `--cache-reuse 0`. In this pinned server, all slot action
requests, including erase, require `--slot-save-path`; `serve.sh` sets it.

`POST /slots/0?action=erase` runs before every episode, outside its wall timer.
The erase response and elapsed time are preserved. Every first model request
must report `cache_n=0`, and every cache-off request must report zero reuse.
Preflight validates cold, exact-repeat, extended-prefix and reset requests in
both modes. It fails before measurement if the cache behaves incorrectly.
Six complete agent warmups verify tool calling, mask-only receipt generation
and symbolic routing before the measured run.

Each task/repetition block runs all six configurations in a balanced Latin
square order. With three repetitions there are 60 blocks and 360 episodes;
every configuration occupies each within-block position 10 times. Every
configuration starts each episode from an erased slot. No requests run in
parallel.

Artifacts:

- `results/episodes.jsonl`: all raw episodes and requests/responses, with actual
  tool traces, schemas, model usage and server timing fields.
- `results/summary.csv`: all-task, normal-only and matched-success aggregates.
- `results/episode_metrics.csv`, `results/request_metrics.csv`: scalar exports.
- `results/per_repetition_summary.csv`: repetition-level aggregates.
- `results/cache_validation.json`, `results/warmup.json`: excluded preflight.
- `results/cache_output_comparison.csv`, `results/output_differences.json`:
  cache-dependent output changes, ignoring random response/tool-call IDs.
- `results/repetition_output_differences.json`: output changes across repeats.
- `plots/wall_time.{png,pdf}`, `plots/prefill_and_reuse.{png,pdf}`,
  `plots/time_breakdown.{png,pdf}`: standalone plots.
- `report.md`, `meeting.md`: findings and presentation summary.
- `results/original_artifact_hashes.json`, `results/preservation_check.json`:
  evidence that all 43 original result/script/log artifacts stayed unchanged.

Total prompt tokens are logical input volume. `prompt_n` is actual prefill
work; `cache_n` is reused prompt tokens. The analyzer verifies that these sum
to logical input for every request. `prompt_ms` and `predicted_ms` partition
reported inference time; other time is the residual to end-to-end episode
wall time, not a direct profile. Matched-success uses the task/repetition
blocks successful in all six configurations, and is explicitly outcome-selected.
