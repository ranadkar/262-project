# KV4 Distractor Scaling: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Measure (Q1) whether STABLE's win over the step-masked list comes from showing all tools or from the decode-time name mask, and (Q2) at what inventory size N\* STABLE stops winning, for Qwen3-4B and Qwen3-8B, within $100 of AWS spend.

**Architecture:** Copy KV3's harness (itself KV2's) into this folder. Every condition is a switch in our ACORN model adapter: which tool list is rendered (ACORN's admissible list, or the real inventory plus distractors) and whether `NameConstraint` masks the decoded name. ACORN's `mask_granularity` covers HINT. Distractors exist only in the rendered prompt; ACORN and its contracts are never touched. The fp32 engine runs on MPS (Mac) and CUDA (L40S) and gains exact prefix-KV reuse. Latency comes from a separate vLLM replay of the recorded prompts.

**Tech Stack:** Python 3.12, torch 2.14.1, transformers 5.20.2 (KV2 `requirements.lock`), pytest, ACORN `416bf99`, ContrAgent `e517b35`, AWS CLI + `~/bin/gpu`, vLLM (latency replay only, separate venv).

**Spec:** `Experiments/KV4_distractor_scaling/REQUEST.md` (pre-registered 2026-11-01). Read it with this plan.

**Not a git repo.** Where the skill says "commit", record the step in `PROGRESS.md` (date, what, files) instead.

## Global Constraints

- Never modify `../KV2_acorn_kv_reuse/`, `../KV3_staleness_vs_propagation/` or any `vendor/` source. KV2/KV3 results are read-only inputs.
- ACORN `416bf9918025e98470d99da3180fe91b3cd37ee3`, ContrAgent `e517b35963bb405923fc627a8c3e49a8084011af`, condition `acorn`, `max_steps` default (24).
- 4B: `Qwen/Qwen3-4B-Instruct-2507` @ `cdbee75f17c01a7cc42f958dc650907174af0554`. 8B: `Qwen/Qwen3-8B`, revision pinned at first download, `enable_thinking=False`.
- float32, greedy, `max_new_tokens=256` for every correctness run. On CUDA, TF32 off.
- Episodes: the 5 domains × the first 12 labeled rows (60), as in KV2/KV3.
- N grid: native, 25, 50, 100, 200. Near arm ≤ 50. Seeds: placement and bootstrap `20261101`.
- **AWS spend for KV4 ≤ $100** (ledger, on-demand rates even for Spot). Stop and report at $75. H100 needs the sandbox administrator's approval and must fit inside the $100.
- Full result records may go to `s3://contragent-kv-research-<aws-account>/users/khris/kv4/`. SOP-Bench packs are never uploaded.
- Mac: one model process at a time (48 GB).
- Every runner is resumable, keyed by (domain, key).

## Review Focus

1. **A no-mask model that keeps calling a distractor.** ACORN should block it every time and the episode should end at `max_steps` as a failure, with every attempt counted, and no crash. (Task 4 test `test_distractor_loop_ends`.)
2. **A distractor whose name matches a real tool apart from case or separators** (`verify_aircraft_clearance` vs `VerifyAircraftClearance`) could read as a legitimate call. It should be excluded from the pool. (Task 2 test `test_no_normalized_collision`.)
3. **CUDA out-of-memory at large N.** The runner should stop the cell with an error record and a non-zero exit, not write 60 failed episodes and burn budget. (Task 4 test `test_oom_stops_cell`.)
4. **A Spot reclaim mid-cell.** On restart, finished episodes are skipped and the half-finished one is rerun once, never duplicated. (Task 4 test `test_resume_skips_done`.)
5. **A machine started outside the wrapper,** for example from the AWS console. Reconciliation should flag a running instance with no open ledger interval and refuse new launches. (Task 6 test `test_reconcile_flags_untracked`.)

---

### Task 1: Folder, runtime and harness copy

**Files:**
- Create: `scripts/{common,engine,compose,collect,closedloop,gates}.py` (copies of `../KV3_staleness_vs_propagation/scripts/` versions), `tests/test_kv2.py` (copy), `vendor/` (copy of KV3's vendor), `.runtime` symlink, `environment.json`, `requirements.lock`, `reproduce.sh`, `PROGRESS.md`
- Modify: `scripts/common.py`

**Interfaces:**
- Produces: `common.MODELS: dict[str, tuple[str, str | None]]` = `{"4b": (4B id, 4B rev), "8b": ("Qwen/Qwen3-8B", None)}`; `load_tokenizer(model="4b")`; `load_model(model="4b", dtype="float32", device="mps")`; `render(tok, system, messages, tools, model="4b") -> str` (passes `enable_thinking=False` when `model == "8b"`); `setup_device(device: str) -> None` (on cuda: `torch.backends.cuda.matmul.allow_tf32 = False`, `torch.backends.cudnn.allow_tf32 = False`, `torch.set_float32_matmul_precision("highest")`); `KV2_RESULTS`, `KV3_RESULTS` (read-only); `check_vendor()`; `SEED_KV4 = 20261101`.

- [ ] **Step 1:** Create `~/ucb-capstone-runtime/KV4_distractor_scaling/.runtime/` with `hf` as an APFS clone (`cp -c -R`) of KV3's `hf`, and `venv` and `sopbench` as symlinks to KV2's. Then `ln -s` it to `.runtime` in this folder. Copy KV3's `vendor/` with `cp -R`.
- [ ] **Step 2:** Copy the six scripts and `tests/test_kv2.py`. Write `tests/test_common_kv4.py`:

```python
def test_models_registry():
    assert MODELS["4b"] == ("Qwen/Qwen3-4B-Instruct-2507", "cdbee75f17c01a7cc42f958dc650907174af0554")
    assert MODELS["8b"][0] == "Qwen/Qwen3-8B"

def test_render_4b_unchanged(tok):  # byte-identical to KV2's render for 4b
    assert render(tok, SYS, M1, TOOLS, model="4b") == kv2_render(tok, SYS, M1, TOOLS)

def test_vendor_is_local():
    check_vendor()
```
- [ ] **Step 3:** Run `.runtime/venv/bin/python -m pytest -q tests`. Expect FAIL: no `MODELS`, and `render` has no `model` argument.
- [ ] **Step 4:** Implement the `common.py` changes listed under Interfaces. `kv2_render` in the test is KV2's `render` imported via `importlib` from `../KV2_acorn_kv_reuse/scripts/common.py`.
- [ ] **Step 5:** Run the tests. Expect PASS, including the copied `test_kv2.py`.
- [ ] **Step 6:** Write `environment.json` (KV2 fields plus `kv4_seed`) and copy `requirements.lock`. Log the step in PROGRESS.

### Task 2: Distractor builder (far arm)

**Files:**
- Create: `scripts/distractors.py`, `tests/test_distractors.py`

**Interfaces:**
- Consumes: `common.SOPBENCH`, `common.DOMAINS`, `common.SEED_KV4`.
- Produces (tool dicts are `{"name", "description", "parameters"}`, the shape of `agent.registry.schemas()` entries that `common.to_hf_tools` consumes):
  - `from_sop_toolspec(spec: dict) -> dict`: reads `spec["toolSpec"]["name"|"description"|"inputSchema"]["json"]`.
  - `from_bfcl(fn: dict) -> dict`: BFCL `"type": "dict"` becomes `"object"` recursively; `response` is dropped.
  - `far_pool(domain: str, real_names: list[str]) -> list[dict]`: the other nine SOP-Bench domains' toolspecs in `sorted(domain)` order, then BFCL `multi_turn_func_doc/*.json` (sorted by file), then the other BFCL `BFCL_v4_*.json` `function` entries (sorted by file, then line). Deduplicated by normalized name; anything whose normalized name equals a real name is excluded.
  - `norm(name: str) -> str`: lowercase with `_`, `-` and spaces removed.
  - `build_inventory(real: list[dict], pool: list[dict], n: int, domain: str, arm: str) -> list[dict]`
  - `real_positions(inv: list[dict], real: list[dict]) -> list[int]`
  - `BFCL_DIR`: path to `bfcl_eval/data` inside `~/ucb-capstone-runtime/KV1_tool_pic_pilot/.runtime/venv/lib/python3.12/site-packages/`. Copy the needed files into `.runtime/bfcl/` in Step 3 so KV4 does not depend on KV1 at run time.

- [ ] **Step 1: Write the failing tests**

```python
def test_native_is_identity():            # n == len(real) → exactly real, same order (G2 depends on it)
    assert build_inventory(REAL, POOL, len(REAL), "d", "far") == REAL
def test_sizes_and_nesting():
    i25, i50 = build_inventory(REAL, POOL, 25, "d", "far"), build_inventory(REAL, POOL, 50, "d", "far")
    assert len(i25) == 25 and len(i50) == 50
    assert [t["name"] for t in i50 if t in i25] == [t["name"] for t in i25]  # i25 is a subsequence of i50
def test_real_keep_registry_order():
    names = [t["name"] for t in build_inventory(REAL, POOL, 50, "d", "far") if t in REAL]
    assert names == [t["name"] for t in REAL]
def test_deterministic_and_domain_seeded():
    assert build_inventory(REAL, POOL, 50, "d", "far") == build_inventory(REAL, POOL, 50, "d", "far")
    assert build_inventory(REAL, POOL, 50, "d", "far") != build_inventory(REAL, POOL, 50, "e", "far")
def test_too_large_raises():
    with pytest.raises(ValueError): build_inventory(REAL, POOL[:3], 50, "d", "far")
def test_no_normalized_collision():
    pool = far_pool("aircraft_inspection", ["VerifyAircraftClearance"])
    assert all(norm(t["name"]) != "verifyaircraftclearance" for t in pool)
    assert len({norm(t["name"]) for t in pool}) == len(pool)
def test_bfcl_dict_becomes_object():
    t = from_bfcl({"name": "f", "description": "x", "parameters": {"type": "dict", "properties": {"a": {"type": "dict", "properties": {}}}}, "response": {}})
    assert t["parameters"]["type"] == "object" and t["parameters"]["properties"]["a"]["type"] == "object" and "response" not in t
def test_far_pool_reaches_200_for_every_domain():
    for d in DOMAINS: assert len(far_pool(d, real_names(d))) >= 200 - len(real_names(d))
def test_renders(tok):                    # the chat template accepts every pooled tool
    render(tok, "s", [{"role": "user", "content": "hi"}], far_pool("content_flagging", real_names("content_flagging"))[:200])
```

- [ ] **Step 2:** Run `pytest tests/test_distractors.py`. Expect FAIL (module missing).
- [ ] **Step 3:** Implement. Placement algorithm, needed for nesting:

```python
rng = random.Random(f"{SEED_KV4}:{domain}:{arm}")
real_keys = sorted(rng.random() for _ in real)        # sorted → real tools keep registry order
pool_keys = [rng.random() for _ in pool]              # one fixed key per pool item, in pool order
items = list(zip(real_keys, real)) + list(zip(pool_keys[: n - len(real)], pool[: n - len(real)]))
return [t for _, t in sorted(items, key=lambda kt: kt[0])]  # n == len(real) → return real unchanged
```

The pool order is shuffled once per (domain, arm) with `random.Random(f"{SEED_KV4}:{domain}:{arm}:pool")` before slicing, so far N=25 is a random mix of SOP-Bench and BFCL tools, not only the first SOP-Bench domain.
- [ ] **Step 4:** Run the tests. Expect PASS.
- [ ] **Step 5:** Write `scripts/inventory_report.py`. For each domain × arm × N it writes `results/inventory_far.json` with tool names, `real_positions`, and the rendered tool-block token count (4B tokenizer). Run it and log the token counts in PROGRESS; they feed the cost projection in Task 6.

### Task 3: Near distractors and user review (gate G4)

**Files:**
- Create: `configs/near_rubric.md`, `configs/distractors_near.json`, `scripts/check_near.py`, `configs/near_review.md`, `tests/test_near.py`
- Modify: `scripts/distractors.py` (add `near_pool(domain: str) -> list[dict]`, which reads `configs/distractors_near.json` and raises `RuntimeError` unless `configs/near_approved.json` holds that file's sha256)

**Interfaces:**
- Produces: `near_pool(domain)`. `distractors_near.json` is `{domain: [tool dict, …]}` with at least `50 − native` tools per domain (46 for content_flagging).

- [ ] **Step 1:** Write `near_rubric.md`. Each distractor is a sibling operation on the same objects as one real tool: a different verb or a neighbouring step (revoke, schedule, archive, escalate, list, export…). Never a synonym or a reworded version of a real tool. Its parameters reuse the real tool's field names where plausible. Its description is in the same style and about the same length (±30%).
- [ ] **Step 2: Write the failing tests** (`tests/test_near.py`)

```python
def test_counts():          assert all(len(NEAR[d]) >= 50 - n_real(d) for d in DOMAINS)
def test_no_collision():    assert all(norm(t["name"]) not in {norm(r) for r in real_names(d)} for d in DOMAINS for t in NEAR[d])
def test_not_paraphrase():  assert max(jaccard(t["description"], r["description"]) for d in DOMAINS for t in NEAR[d] for r in real_tools(d)) < 0.6
def test_schema_valid():    assert all(t["parameters"]["type"] == "object" for d in DOMAINS for t in NEAR[d])
def test_unapproved_blocks(tmp_path): ...  # near_pool raises RuntimeError when the approval hash is missing or stale
```

`jaccard` compares lowercase word sets. `check_near.py` holds `jaccard` and prints a per-domain table.
- [ ] **Step 3:** Run the tests. Expect FAIL (no file).
- [ ] **Step 4:** Author `distractors_near.json` following the rubric. Freeze the file and record its sha256 in PROGRESS.
- [ ] **Step 5:** Run the tests. Expect PASS, except `test_unapproved_blocks`, which already passes because there's no approval yet.
- [ ] **Step 6:** Write `near_review.md`: one table per domain, each distractor next to the real tool it shadows. **Ask the user to review it.** Apply their edits, rerun the tests, then write `configs/near_approved.json` = `{"sha256": …, "approved_by": "user", "date": …}`. No near cell runs before this (G4).

### Task 4: Adapter conditions and runner

**Files:**
- Modify: `scripts/collect.py` (`run_episode` gains `mask_granularity: str = "step"` and `inventory: list[dict] | None = None`. When `inventory` is set, it replaces `adapter.full_tools` after capture), `scripts/closedloop.py` (rewritten around `KV4ACORN`; `ReuseACORN` is kept for G2 only)
- Create: `tests/test_adapter.py`

**Interfaces:**
- Consumes: Task 1 `render(..., model=)`, `setup_device`. Task 2 `build_inventory`, `far_pool`, `real_positions`. Task 3 `near_pool`. Task 5 `Engine.prefill_reuse`.
- Produces:
  - `CONDS = {"STEP": ("step", False, "step"), "STEP_M": ("step", True, "step"), "FULLINV": ("full", False, "step"), "STABLE": ("full", True, "step"), "HINT": ("step", False, "hint")}`, mapping each condition to (list, mask, mask_granularity).
  - `class KV4ACORN(engine, cond: str, model: str, prefix_reuse: bool = True, max_new: int = 256)` with `generate(messages, tools, system) -> ModelTurn`.
  - `cell_id(model, cond, n, arm, device) -> str` = `f"{model}_{cond}_{n}_{arm}_{device}"`. Step-list conditions (STEP, STEP_M, HINT) always use `n="native"`, `arm="na"`. Examples: `4b_STABLE_50_far_cuda`, `4b_STEP_M_native_na_mps`. REQUEST's "STEP+M" is `STEP_M` in code.
  - `class LoggingNameConstraint(NameConstraint)` in `closedloop.py`: identical choices, plus `overridden: list[tuple[int, str]]` = (decode step, unconstrained argmax token text) for each step where the mask changed the token.
  - CLI: `closedloop.py --model 4b|8b --cond <CONDS> --n native|25|50|100|200 --arm far|near --device mps|cuda --rows 12 --domains … --out results/cells/<cell_id>.jsonl`.
- Per-decision log fields: `i, cond, n_prompt, lcp, cost` (token-eq = `n_prompt − lcp` when prefix reuse is exact), `tools` (the names ACORN passed), `rendered_names_sha`, `masked_steps`, `overridden` (from `LoggingNameConstraint`; the analysis checks whether each overridden prefix starts a distractor name), `distractor_called` (names in `calls` that are not real tools), `text, calls, canon, parse_error, t_prefill, t_decode`. Prompt ids go to a sidecar `results/cells/<cell_id>.prompts.jsonl.gz` as `{domain, key, i, ids}`.
- Per-episode fields: KV2's (`ok, submitted, model_calls, symbolic_steps, blocked, status, audit`) plus `blocked_reasons` (counted from the tracer's `action/unknown` and `action/blocked` records), `real_positions`, `inventory_n`, `arm`, `machine` (hostname, GPU name, torch version).

- [ ] **Step 1: Write the failing tests.** Use a scripted stub model with `generate(messages, tools, system)` returning preset `ModelTurn`s, no LLM, plus KV3's tiny random Qwen3 on CPU for the decode-mask test:

```python
def test_fullinv_renders_distractors():   # FULLINV prompt contains every inventory name; STEP prompt contains only ACORN's tools
def test_stable_mask_never_emits_distractor(tiny_engine):  # NameConstraint over admissible names; output name ∈ admissible
def test_distractor_call_is_blocked():    # stub calls "RevokeAircraftClearance" → result.blocked_proposals ≥ 1, a tool message contains "unknown tool", episode record distractor_called == ["RevokeAircraftClearance"]
def test_distractor_loop_ends():          # stub always calls a distractor → status in {"max_steps","dead_end"}, ok False, blocked == model calls, no exception
def test_hint_exposes_stage_and_nudges(): # cond HINT: the tools passed to generate ⊇ the admissible list, and when they differ a message starting "[ACORN] Currently permitted tools:" is in context
def test_resume_skips_done(tmp_path):     # out file already has (d, k) for 2 rows → only the remaining rows run; no duplicate keys
def test_oom_stops_cell(tmp_path):        # generate raises torch.cuda.OutOfMemoryError on episode 2 → one error record written, process exits code 3, episodes 3+ not attempted
def test_native_stable_prompt_equals_kv2(tok):  # inventory=None vs build_inventory(n=native) → identical rendered prompt ids
```
- [ ] **Step 2:** Run them. Expect FAIL.
- [ ] **Step 3:** Implement. Other exceptions keep KV2's behaviour (record the error, continue). OOM is the only fatal error, exit code 3. Each episode record is appended and flushed; `--s3` (optional) syncs the out file to `users/khris/kv4/cells/` after each episode.
- [ ] **Step 4:** Run the tests. Expect PASS.

### Task 5: Engine on CUDA with exact prefix reuse

**Files:**
- Modify: `scripts/engine.py`
- Create: `tests/test_engine_kv4.py`

**Interfaces:**
- Produces: `Engine.prefill_reuse(prev: KV | None, prev_ids: list[int], ids: list[int], max_new: int = 256, stats=None) -> tuple[KV, torch.Tensor, int]`, returning (kv, logits, lcp). `prev_ids` is every filled slot of `prev` (prompt + generated), and `lcp` is capped at `len(ids) − 1` so the last prompt token is always computed. It clones `prev` up to `lcp` (`KV.clone_prefix`) and calls `compute` on `arange(lcp, len(ids))`. `Engine._sync` also synchronizes on CUDA.

- [ ] **Step 1: Write the failing tests** (tiny random Qwen3 on CPU, fp32):

```python
def test_reuse_equals_full(tiny):   # ids2 extends ids1 + generated: logits allclose(atol=1e-5), greedy decode identical
def test_reuse_full_overlap(tiny):  # ids2 == prev_ids → lcp == len(ids2)-1, logits equal full
def test_reuse_no_overlap(tiny):    # first token differs → lcp == 0, equals prefill_full
def test_reuse_none(tiny):          # prev None → same as prefill_full, lcp 0
```
- [ ] **Step 2:** Run. Expect FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run. Expect PASS. On the Mac, also run `pytest tests/test_engine_kv4.py --device mps` (a fixture parameter) to check MPS.

### Task 6: Cost ledger, wrapper and on-box watchdog (gate G6)

**Files:**
- Create: `scripts/aws_cost.py`, `scripts/gpuw` (bash), `scripts/watchdog.sh`, `tests/test_cost.py`, `results/aws_ledger.jsonl`

**Interfaces:**
- Produces:
  - `RATES = {"t3.large": 0.08, "g6e.xlarge": 1.86, "g6e.2xlarge": 2.24, "p5.4xlarge": 6.88, "g6e.12xlarge": 10.49}` ($/h, on-demand, from the sandbox guide). `EBS_GB_MONTH = 0.08`, `DISK_GB = 200`, `CAP = 100.0`, `WARN = 75.0`.
  - `spent(events: list[dict], now: datetime) -> float`: compute = Σ running intervals × the type's rate (an open interval is billed up to `now`; Spot at the on-demand rate), plus disk = Σ per instance from launch to terminate (or `now`) × 200 GB × $0.08 / 730 h.
  - `project(type: str, hours: float) -> float`.
  - `can_start(events, type, hours, now) -> tuple[bool, str]`: False when spent + projected > CAP, when spent ≥ WARN (message: "report to user first"), or when reconciliation fails.
  - `reconcile(events, gpu_ls_rows) -> list[str]`: problems found, such as a running instance with no open interval, or an open interval for an instance that `gpu ls` no longer shows.
  - CLI: `aws_cost.py status|check <type> <hours>|log <event> <id> <type> [--spot]`.
- `gpuw up|start|stop|rm …` runs `aws_cost.py check` before `up`/`start` (aborting on failure), calls `~/bin/gpu`, then logs the event with the instance id parsed from gpu's output.
- `watchdog.sh <cap_remaining_usd> <rate> <job_pid>` runs on the box. Every 60 s, if `elapsed_h × rate ≥ cap_remaining − 1` or the job pid has exited, it syncs results to S3 and runs `sudo shutdown -h now`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_closed_interval():  assert spent([launch("i1","g6e.xlarge",t0), stop("i1",t0+2h)], t0+2h) == pytest.approx(2*1.86 + disk(2h))
def test_open_interval_billed_to_now(): ...
def test_spot_billed_on_demand(): ...
def test_refuse_over_cap():  assert can_start(ev_spent(90), "g6e.xlarge", 6, now)[0] is False
def test_warn_at_75():       ok, msg = can_start(ev_spent(76), "t3.large", 0.1, now); assert not ok and "report" in msg
def test_reconcile_flags_untracked(): assert reconcile([], [{"id": "i9", "state": "running"}])
```
- [ ] **Step 2:** Run. Expect FAIL.
- [ ] **Step 3:** Implement. `gpu ls` prints a table, so parse it with `aws ec2 describe-instances` filtered by `tag:Owner=khris`, as the `gpu` script does. Never call `gpu rm` without the user's explicit OK; it deletes the disk.
- [ ] **Step 4:** Run. Expect PASS. Write the first ledger line by hand: `status` shows $0.00 and no machines (matching `gpu ls` on 2026-11-01).

### Task 7: Mac gates G1–G2 and Mac cells

**Files:**
- Create: `scripts/gates_kv4.py`, update `reproduce.sh` (subcommands `test`, `g2`, `mac`)

**Interfaces:**
- `gates_kv4.py g2 --cells results/cells/g2_*.jsonl` compares against `KV2_RESULTS/phaseC_STABLE.jsonl` row by row: every decision `text` equal, `ok` equal, `n_prompt` equal. It writes `results/gates_kv4.json` with `{"G2": {"pass": bool, "diffs": [...]}}`.

- [ ] **Step 1:** G1: `./reproduce.sh test` passes everything. Record the count.
- [ ] **Step 2:** G2: run `closedloop.py --model 4b --cond STABLE --n native --device mps --rows 1 --out results/cells/g2_4b_STABLE.jsonl`, then `gates_kv4.py g2`. Expect `pass: true`. On failure, stop and report.
- [ ] **Step 3:** Run the Mac cells in the background, one after another: `4b_STEP_M_native_na_mps`, `4b_FULLINV_native_far_mps`, `4b_HINT_native_na_mps`. Write PID and log paths in PROGRESS. Expect about 40 min each and 0 harness errors.

### Task 8: AWS bootstrap, tested on a t3.large

**Files:**
- Create: `scripts/aws_bootstrap.sh`, `scripts/sync_code.sh`

**Interfaces:**
- `sync_code.sh` (Mac) uploads `scripts/ configs/ tests/ vendor/ reproduce.sh requirements.lock` to `s3://…/users/khris/kv4/code/`. It excludes `.runtime`, `results/` and the SOP-Bench packs.
- `aws_bootstrap.sh <model_key>` (on the box, as `ubuntu`, idempotent) does:
  1. pull the code;
  2. `uv venv ~/kv4`, then install `requirements.lock` with torch 2.14.1 for CUDA;
  3. install the vendor packages from the pulled `vendor/` (editable);
  4. download SOP-Bench `data/<domain>/` from HF `amazon/sop-bench` onto local disk and check every sha256 against KV2 `environment.json` (abort on mismatch);
  5. copy BFCL data;
  6. get weights from `s3://…/models/<id>@<rev>/` if present, otherwise download the pinned revision from HF and upload it there;
  7. print `nvidia-smi` (or "no GPU") and run `pytest -q tests`.

- [ ] **Step 1:** Check the ledger, then `scripts/gpuw up t3.large`. Run `sync_code.sh`, then `gpu ssh` → `sudo su - ubuntu` → `aws_bootstrap.sh 4b`. Expect all tests pass on CPU and the 4B weights in `s3://…/models/`.
- [ ] **Step 2:** Run `aws_bootstrap.sh 8b` on the same box. Pin the revision HF returns, write it into `common.MODELS["8b"]` and `environment.json`, and upload the weights. Then `gpuw stop`. Expected cost < $1. Log it in PROGRESS.

### Task 9: GPU port gate G3, then the 4B GPU cells

**Files:**
- Create: `scripts/g3_replay.py`, `configs/cells_4b_gpu.json`

**Interfaces:**
- `g3_replay.py --device cuda` re-renders every KV2 Phase A model call from `KV2_RESULTS/phaseA_episodes.jsonl` (its logged `system`, `messages`, `tools`), runs a fp32 greedy decode, and compares with `phaseB_decisions.jsonl` `conds.FULL.text`. It also checks `prefill_reuse` against `prefill_full` on consecutive calls of each episode. Output: `results/g3_cuda.jsonl`, plus a list of divergent decisions.
- `g3_replay.py --device mps --margins results/g3_cuda.jsonl` (Mac) computes the Mac top-2 logit margin at the first divergent token for each divergent decision. `gates_kv4.py g3` passes iff every divergence has margin < 0.01 and the reuse check matched.
- `cells_4b_gpu.json` lists the 4B L40S cells from REQUEST §3.4 in this order: STEP_M; STABLE native, 25, 50, 100, 200 far; STABLE 25, 50 near; FULLINV 50, 200 far; FULLINV 50 near.

- [ ] **Step 1:** Check the ledger (projected ~1 h), then `gpuw up` (g6e.xlarge, on-demand). Bootstrap, run `g3_replay.py --device cuda`, sync. Then on the Mac run `--margins` and `gates_kv4.py g3`. Expect pass. On failure, stop, `gpuw stop`, report.
- [ ] **Step 2:** Run the first cell (STEP_M) with the watchdog. From its measured s/episode, re-project the cost of all remaining cells and update PROGRESS. **If spent + projected > $100, stop and propose cuts to the user** (8B N=100 first).
- [ ] **Step 3:** Run the remaining 4B cells on Spot (`gpuw up g6e.xlarge --spot`), with S3 sync after every episode. Resume with the same command after a reclaim. Near cells start only after G4.

### Task 10: 8B gate G5 and cells

**Files:**
- Create: `configs/cells_8b_gpu.json`

- [ ] **Step 1:** G5: run `closedloop.py --model 8b --cond STEP --rows 1` (5 episodes). Expect 0 harness errors and no `<think>` in any generated text. With `enable_thinking=False`, the empty think block is part of the prompt, not the output. On failure, stop and report.
- [ ] **Step 2:** Check the ledger, then run the 8B L40S cells from REQUEST §3.4: STEP, STEP_M, FULLINV native, STABLE native, HINT; STABLE 25, 50, 100 far; STABLE 25, 50 near; FULLINV 50 far; FULLINV 50 near. Re-project the cost after the first cell, as in Task 9.
- [ ] **Step 3:** The H100 row runs only if the user relays the sandbox administrator's approval **and** the ledger projection fits. Otherwise the 8B curve is reported as "> 100".

### Task 11: vLLM latency replay

**Files:**
- Create: `scripts/replay_vllm.py`, `tests/test_replay.py`

**Interfaces:**
- `replay_vllm.py --model 4b|8b --cells <cell_ids> --concurrency 1|8|32 --out results/latency_<model>_c<k>.jsonl`. It reads the prompt sidecars and the recorded output lengths and builds a vLLM `LLM(…, dtype="bfloat16", enable_prefix_caching=True)` with the pinned revision. It warms up on 16 synthetic prompts, then calls `llm.reset_prefix_cache()`. Each decision is sent as `SamplingParams(max_tokens=recorded_len, min_tokens=recorded_len, temperature=0)`. Records: `cell, domain, key, i, ttft_s, e2e_s, prompt_len, cached_tokens` (from `RequestOutput.num_cached_tokens`). Concurrency 1 replays episodes in order, decisions in order. Concurrency k interleaves k episodes, each still sequential within itself.
- Separate venv `~/kvllm` on the box. Record the vLLM, torch and driver versions in each output's first line.

- [ ] **Step 1: Failing test** (CPU, no vLLM): `test_schedule_order` checks that the request schedule for c=1 is episode-major and decision-ordered, and that c=8 never runs two decisions of one episode at the same time. `test_forced_lengths` checks every request has `max_tokens == min_tokens == recorded`.
- [ ] **Step 2:** Implement until it passes.
- [ ] **Step 3:** On an **on-demand** g6e.xlarge (ledger check first), replay 4B then 8B: STEP_M and STABLE at every N run, at c=1, then c=8 and c=32. Sync and stop.

### Task 12: Analysis

**Files:**
- Create: `scripts/analysis.py`, `tests/test_analysis.py`

**Interfaces:**
- `analysis.py` writes `results/summary.json` and `results/tables.md`:
  - per-cell success with a Wilson CI, valid-call rate, blocked reasons, distractor attempts, and token-eq per decision and per episode;
  - Q1 per model: I, M, X with paired cluster-bootstrap CIs (5,000 resamples, seed 20261101), and the REQUEST §5 claim rule applied mechanically;
  - Q2 per model × arm: STABLE(N) − STEP_M paired CIs, `N*_success-loss`, `N*_success-tie`, and `N*_cost` (c=1, warm-mean latency per decision), with "> max N" when there's no crossover;
  - empty cells as "n/a (n=0)".
- Engines are never mixed (REQUEST §3.4). A comparison whose cells differ in `device` raises.

- [ ] **Step 1: Failing tests** on synthetic per-episode vectors: I/M/X arithmetic on known 0/1 vectors; the bootstrap is deterministic under the seed; N\* is picked correctly on a constructed monotone and a non-monotone curve; a mixed-device pair raises `ValueError`.
- [ ] **Step 2:** Implement until it passes. Run on the real results.

### Task 13: Write-up and close-out

- [ ] **Step 1:** `README.md` with results first: the Q1 2×2 per model, the Q2 curves (success and latency against N and against tokens), N\*, distractor attempts, the GPU anchor next to KV2's 60/60, and a Limits section (replayed latency in bf16, 8B is a different model, distractors are synthetic, n = 60).
- [ ] **Step 2:** `PROGRESS.md` final entry, `checksums.json` (sha256 of results and configs), `completion.json` (status, the gates, the cells run and not run, the final ledger total), `reproduce.sh all`.
- [ ] **Step 3:** Update the project `AGENTS.md`: the progress-log row, Current focus, Last updated. Confirm `gpu ls` shows nothing running; ask the user before any `gpu rm`.
