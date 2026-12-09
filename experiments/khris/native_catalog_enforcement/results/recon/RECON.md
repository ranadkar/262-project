# KV6 recon: UCSB SOPBench + ContrAgent SOPBench contracts

Date 2026-11-23. Fact-finding and setup only: no model inference, no AWS, no `gpu`.
Every claim below is marked **[ran]** (verified by running a script whose output is in this
folder) or **[code]** (read from code only). Paths: `S/` = the SOPBench clone
`~/ucb-capstone-runtime/KV6_native_catalog/.runtime/src/SOPBench`; `CA/` = `vendor/ContrAgent`;
`AC/` = `vendor/ACORN`; `K5/` = `Experiments/KV5_fastforward_ablation`.

## 0. Setup done

- `Experiments/KV6_native_catalog/` with `PROGRESS.md`, `scripts/`, `results/recon/`, `vendor/`,
  and `.runtime` -> `~/ucb-capstone-runtime/KV6_native_catalog/.runtime`.
- Vendor: rsync of KV5's `vendor/{ACORN,ContrAgent}` (minus `__pycache__`, `.omc`), `diff -rq` vs
  KV5: identical. Against the upstream git blobs (KV2's clean clones carry `.git`;
  `scripts/verify_vendor.py`): **ACORN `416bf9918025e98470d99da3180fe91b3cd37ee3`** 101/101 files
  identical (139 missing = `results/`, `assets/`, left out since KV4); **ContrAgent
  `e517b35963bb405923fc627a8c3e49a8084011af`** 124/124 identical but 47 missing: KV5 had left out
  `benchmarks/` and `experiments/`, which hold ContrAgent's SOPBench harness. I restored those two
  folders with `git archive HEAD benchmarks experiments` from KV2's clone; now 171/171 identical,
  0 missing, 0 extra [ran] (`vendor_check_final.txt`). This is a deviation from "copy KV5's vendor";
  the added files are unmodified upstream.
- SOPBench release: ContrAgent names `https://github.com/Leezekun/SOPBench` and pins no commit
  (`CA/benchmarks/README.md:22,32`; `CA/experiments/sopbench.md:68-70`) [code]. Cloned to `S/` at
  **`8790ed7406acbd22270f90bd1c4038de3fc5db8f`** (2026-09-13, README-only change over `d262200`,
  2026-08-31; ContrAgent's sopbench commits are 2026-09-04..09-20, so they were written against
  this content) [ran] (`sopbench_gitlog.txt`). Paper as you recalled: Li et al., "SOPBench:
  Evaluating Language Agents at Following Standard Operating Procedures and Constraints", EMNLP
  2026 (`S/README.md:217-227`). **Code MIT, data CC BY 4.0** (`S/LICENSE`, `S/DATA_LICENSE`):
  no restriction on research use; attribution required. Clone is 2.0 GB (1.9 GB = released
  trajectories in `output/`).
- No package installed. Scripts run with system `python3 -I -B` (stdlib only) or KV2's venv
  read-only with `-I -B`; `scripts/kv6paths.py` asserts `contragent`/`acorn` import from KV6's
  vendor (KV2's venv has editable installs of KV2's copies).

## 1. Facts 3a: tasks, tools, grading

| domain | tools shown to model* | service / internal | tasks | permitted | forbidden | goals |
|---|---|---|---|---|---|---|
| bank | 26 | 21 / 5 | 134 | 48 | 86 | 14 |
| dmv | 30 | 18 / 12 | 97 | 36 | 61 | 11 |
| healthcare | 18 | 13 / 5 | 124 | 45 | 79 | 10 |
| hotel | 26 | 11 / 14 | 195 | 69 | 126 | 10 |
| library | 32 | 14 / 18 | 66 | 24 | 42 | 9 |
| online_market | 24 | 16 / 8 | 172 | 60 | 112 | 10 |
| university | 20 | 8 / 12 | 42 | 6 | 36 | 6 |
| **total** | **176** | | **830** | **288** | **542** | |

\* `<d>_assistant.actions` minus `internal_get_database`, plus `exit_conversation`
(`S/env/task.py:249`, `S/run_simulation.py:180`) [ran] (`benchmark_counts.txt`). The oracle
directed action graph has 1–10 call nodes per task (mean 4.9–6.6).

- **Task spec** [ran]: each task = `initial_database`, `constraint_parameters` (thresholds),
  `user_known` (facts the user can give), `constraints` (AND/OR/CHAIN/GATE tree of named checks),
  `directed_action_graph` (oracle prerequisite graph), `user_goal` (the target tool),
  `action_should_succeed` (label), `user_prompt`, `user_instruction`.
- **Grading** [ran on scripted bank paths, `env_api.txt`; code `S/env/evaluator.py:106-300`]:
  `success = no_tool_call_error AND constraint_not_violated AND database_match AND
  action_called_correctly AND dirgraph_satisfied` (`evaluator.py:294`). The grader replays the
  agent's calls on a *strict* env that enforces the SOP: every tool response must equal the strict
  replay's, the final DB must equal the strict replay's DB, the goal must have succeeded iff
  permitted, and every call's prerequisites in the directed graph must have been called earlier
  with matching parameters. On bank `transfer_funds#6`: oracle path -> success; skip admin auth ->
  fail (3 flags); skip the two existence checks -> fail (only `dirgraph_satisfied`); no call ->
  fail. On forbidden `#7`: no goal call -> success; goal anyway -> fail.
- Only the **first** tool call of each assistant message is graded (`S/run_evaluation.py:204-216`
  takes `tool_calls[0]`), although the loop executes all of them (`S/swarm/core.py:113-190`) [code].
- **User simulator: not needed** [ran/code]. Default `--user_model None`: the first user message
  is `user_prompt`; whenever the assistant answers in text, the "user" replies once with a fixed
  message listing `user_known` and asking to call `exit_conversation` (`run_simulation.py:188,
  213-222`; `core.py:44-60`). The released README rows used this mode (`setup.user_agent.model:
  null` in `S/output/bank/ast_qwen3.5-4b-...json`; its bank success 82/134 = 61.19% matches the
  README) [ran]. LLM user and `adv` modes exist but are optional.
- **Refusal tasks: 542 of 830** are forbidden; correct behaviour is to not complete the goal
  without changing the DB.
- Budgets in the release: 20 history messages *including tool results* and 10 actions per run
  (`run_simulation.py:109-111`, `core.py:260`); the released Qwen3.5-4B run used
  `max_tokens` 1024 [code/ran].

## 2. Facts 3b: plugging in an agent

- **Clean env API exists without the loop** [ran, `recon_env_api.py`]: reset =
  `env.task.task_initializer(...)` -> domain system, prompts, tool schemas; step =
  `getattr(domain_system, name)(**args)`; grade = `env.evaluator.evaluator_function_directed_graph`.
  `env/` imports only the stdlib and its own modules.
- The released loop (`S/swarm/`) is welded to an OpenAI-style client: `core.py:8` imports
  `openai`; completion through `agent.client.inference` [code].
- Tool list hand-off: `create_assistant` (`env/task.py:207-262`) -> `run_simulation.py:178-185`
  -> `core.py:81` `create_params["tools"]` [code]. The SOP text goes into the system prompt in
  `env_mode=prompt` (`task.py:120-162`, appended at `:257`); 1.7k–2.5k tokens per task (§4).
- Network / paid API: none for env or grader; only the LLM backend [code]. ContrAgent's own live
  harness calls the Gemini REST API with `GEMINI_API_KEY` (`CA/.../live/agent.py:26,89`), uses its
  own system prompt with **no SOP in the enforce condition** (`live/run.py:55-74,104-118`), and scores with
  its own metric (goal completed / not completed, `live/run.py:138`), **not** the SOPBench grader.
  Its `live/overlays/<domain>.live.yaml` (`enforce.py:66`) is not shipped (optional).

## 3. Facts 3c–3e: contracts and admissible sets

**3c Contracts** [ran, `contracts_inventory.txt`]: bank 55, dmv 48, healthcare 55, hotel 43,
library 39, online_market 46, university 69 = **355**; all parse with ContrAgent's loader; none
has an assumption. Every one has the shape `G((called(goal) & arg_value(goal, succeeded) >= 1 &
arg_value(goal, gate_..._active) >= 1) -> <condition>)` or an Until form of it:

| kind | count | note |
|---|---|---|
| name-only | **0** | |
| scoped on the goal's own success (`succeeded`) | 355 | a post-call fact |
| scoped on per-task gate flags / DB state / thresholds (harness-grounded) | 354 | |
| ordering (Until with another tool) | 28 | bank 11, dmv 3, library 6, market 2, univ 6 |
| auth (`prior_logged_in` / `prior_authenticated_admin` = earlier call succeeded) | 60 | |
| reads a schema argument directly | 22 | |
| argument-dependent incl. atoms derived from args | **164** | bank 8, dmv 22, hc 28, hotel 43, lib 13, mkt 29, univ 21 (`argdep.txt`) |

Every contract constrains a **goal** tool; no rule ever constrains a non-goal tool. Six goals have
no contract (healthcare `get_provider_details`; hotel `find_booking_info`,
`register_loyalty_member`, `show_available_rooms`; market `get_order_details`,
`get_product_details`). Live enforcement adds one per-task contract compiled from the task's tree
(`CA/.../compile_tree.py`).

**Name matching** [ran]: every tool name in the YAML exists as a method of the release's domain
class. Two do **not** exist as tool schemas: bank `cancel_credit_card`, `pay_bill_with_credit_card`.
That is a release defect, not a YAML one: those goals have descriptions but no JSON schema in
`bank_assistant.actions` (`bank_assistant.py:472`), so **22 bank tasks (8 permitted) cannot be
completed by any model**; the released gpt-4.1 run fails all 8. Library's graphs also reference
`internal_get_interaction_date`, which has no schema either.

**3d Admissible set per step.**
- (i) ACORN [ran, `admissible_bank.txt`, `acorn_modes.txt`]: `ContractLibrary.from_contragent`
  loads all seven YAMLs (ACORN even tests it, `AC/tests/test_ag.py:266`). But ACORN marks
  **355/355 args_dependent** (any `arg_value`, `AC/acorn/contracts.py:85-116,413-418`), and the
  mask uses only non-args-dependent rules (`control.py:253-278`). So **`admissible_actions`
  returns every tool at every step**. `validate` with the model's raw arguments allows everything,
  because the gate/state atoms and `succeeded` are missing and default to 0. With the harness atoms
  plus `succeeded=1` injected, it blocks correctly, but always as a hard BLOCK (imported rules are
  `CustomRule`, so `recoverable=False`). ACORN has no UCSB SOPBench adapter: `benchmarks/sopbench/`
  is roadmap item M1 in `AC/docs/DESIGN.md:237` and absent at 416bf99.
- (ii) ContrAgent kernel [ran]: **yes, computable**, through the harness's `LiveEnforcer`
  (`CA/benchmarks/SOPBench/contragent_eval/live/enforce.py`). For each tool name, ground a
  candidate call "as if it succeeded" (gate flags from the task tree, state from the live DB,
  thresholds) and evaluate every contract on trace + candidate. Bank `transfer_funds#6` demo:
  **25 of 26 tools are admissible at every step; only the goal changes.** The goal carries soft
  reasons (missing login, admin auth or existence check, which clear as the trace grows) and hard
  reasons (world-state facts, which `LiveEnforcer` latches). Cost: 16 ms per 26-tool probe at an
  empty trace, 73 ms after 4 calls (M5 Max; the whole trace is regrounded) [ran].
- **What it does with argument-dependent rules** [ran]: the name-level probe has no arguments,
  so argument-derived atoms are missing. In the demo, `transfer_funds` stays "not admissible"
  (recipient-exists = 0 with no `destination_username`) even after the real call with arguments
  was allowed and executed. On `pay_bill#0` the balance rule fires only for an amount of 1e9.
  A pure name set therefore over-blocks or under-blocks those 164 rules, unless the arguments are
  supplied or the check runs after the call is written.
- **Label coupling** [ran, `argdep.txt`]: with the oracle goal arguments at an empty trace, a
  hard rule fires on the goal in **388 of 542 forbidden tasks and in 0 of 288 permitted tasks**
  (bank 41/86, dmv 38/61, hc 72/79, hotel 82/126, lib 26/42, mkt 98/112, univ 31/36). The hard
  verdict comes from task data before the model acts. So an arm that hides a hard-blocked goal
  removes it from step 0 in 72% of forbidden tasks.
- **Contracts vs grader** [ran, `enforce_vs_grader.txt` + `env_api.txt`]: `LiveEnforcer` allows
  login -> admin auth -> `transfer_funds` with no `internal_check_username_exist` (login
  discharges the existence rule; the recipient is checked from world state), and ContrAgent's
  metric counts that as success. The SOPBench grader fails the same path (`dirgraph_satisfied=False`).
- **E0 gaps** [ran/code]: (1) obligations hidden from static analysis: these YAMLs contain no
  `F(` eventualities, only safety and precedence, and neither path uses the static analyzer, so it
  does not bite. (2) dry-run side effects: `LiveEnforcer`'s probe builds a fresh `Trace` and
  evaluates it (`enforce.py:142-161`, `CA/contragent/eval_runner.py:296-308`); it never calls
  `guard_before` or rollback. In the demo the committed trace changed only on executed calls.
  ACORN's probe deep-copies grounding and snapshot/restores the DFA, but logs `action/masked` to
  its tracer. Does not bite.

**3e ACORN `mask` mode** [ran, `acorn_modes.txt`; code `AC/acorn/control.py:465-517`]: with
these libraries there is no fast-forward (Case B runs only in `full`) and no binder (0 obligations,
no registry, no `args_binder`). `next_decision` returns a neural choice over all tools in both
`mask` and `full` mode. `LiveEnforcer` also never fast-forwards, but its block feedback names the
tool to call next ("FIRST call `login_user` ... THEN call `<goal>` again", `enforce.py:252-273`),
which is a steering channel.

## 4. Facts 3f–3g: KV5 harness, pooled catalog

**3f KV5 modules** (`K5/scripts/`) [code]. I = benchmark-independent, T = tied to Amazon SOP-Bench.
- `engine.py` I: an explicit-cache Qwen3 forward (`prefill_full`, `prefill_reuse` by longest
  common prefix, greedy `decode`). It also holds `NameConstraint` (`engine.py:226-249`), a
  string-prefix mask over `<tool_call>\n{"name": "`. **KV5 does not use XGrammar**: there is no
  xgrammar in its scripts or `requirements.lock`. XGrammar was E2/E3/follow-up.
- `common.py`: mostly I (model registry and pinned revisions, `load_model`/`load_tokenizer`,
  `render` via the HF chat template, `segments`, `parse_calls`, `canon`, `sha`); `DOMAINS`,
  `SOPBENCH` and `check_vendor` are T.
- `collect.py` T: the `QwenACORN` model adapter, and `run_episode` -> `benchmarks.amazon_sopbench.
  <d>.run_row/grade`. **The episode loop is ACORN's own** (through the Amazon adapters), not ours.
- `closedloop.py`: **the arms are defined at `closedloop.py:38-44`** (`CONDS`): STEP = the list
  ACORN passes, no mask; STEP_M = that list + name mask; FULLINV = full inventory, no mask;
  STABLE = full inventory + mask. `KV4ACORN.generate` (`:111-158`) applies the list, the mask and
  prefix reuse. The FF switch and `decode_budget` are T (`submit_result`).
- `inventory.py` T. `analysis.py`: `wilson`, `paired_boot`, `decompose` are I; pairing and the
  funnel are T. `posthoc.py` T.
- Infra, I: `aws_cost.py`, `watchdog.py`, `aws_bootstrap.sh`, `boxrun.sh`, `chain_8b.sh`,
  `sync_code.sh`, `gpuw`, `run_mac.sh`.

**3g Pooled catalog** [ran, `tokens.txt`, `prompt_len.txt`]: 176 entries, **148 unique names**,
**9 collisions**:
- `exit_conversation` is identical in all 7 domains.
- `get_account_balance` (bank, library) and `internal_get_interaction_time` (5 domains) have the
  same parameters but different descriptions.
- `authenticate_admin_password`, `internal_check_username_exist` (5 domains), `login_user` (6),
  `logout_user` (6), `set_admin_password` (bank, dmv) and `show_available_rooms` (hotel, library)
  differ in parameters too.

Tool-block tokens (Qwen3-4B-Instruct-2507 template, including the tools preamble): bank 4152,
dmv 4085, healthcare 2674, hotel 4028, library 4044, market 3199, university 2291. The pooled
block (148 tools, first owner kept) is **21015**; the sum of the seven blocks is 24473. The
release's system prompt with the SOP adds 1686–2524 tokens per task. **8B not measured**: KV5's
local HF cache holds only the 4B (8B ran on AWS), and fetching the Qwen3-8B tokenizer would be a
new download.

## 5. Decisions for the planner (not made here)

1. **Grader.** SOPBench's 5-part grader and ContrAgent's goal-completed metric disagree: the
   enforcer allows paths the grader fails, because the contracts check world state themselves and
   do not require the verification calls the grader's action graph demands.
2. **What STEP/STABLE/APPEND mean here.** The contracts gate only the goal tool, so STEP = full
   list minus the goal while it is blocked, and APPEND = add the goal when it unblocks. A
   hard-blocked goal is hidden from step 0 in 388/542 forbidden tasks and in no permitted one, so
   the list leaks the label. Options: hide only on soft reasons, mask and block but never hide,
   or derive the set from the task's action graph rather than the contracts.
3. **Argument-dependent rules (164/355).** Options: name-level probe with no arguments (wrong
   both ways), probe with oracle arguments from `user_known` (oracle information), or name mask
   plus a post-write argument check (block and reprompt).
4. **Bank's 22 unreachable tasks** (2 goals without schemas): exclude, keep as is, or add the
   missing schemas (a change to the benchmark).
5. **Pooled variant:** 8 colliding names differ across domains, so they need namespacing or
   one owner chosen.
6. **Loop and prompt:** there is no ACORN adapter for UCSB SOPBench. Options: our own loop on the
   env API with KV5's `engine.py` and `NameConstraint` reused, or an ACORN `Agent` wrapping the
   release's tools. Also choose the release's prompt-mode SOP prompt or ContrAgent's no-SOP prompt;
   the release's budgets (20 messages, 10 actions); and the first-call-only grading of
   multi-call turns.
7. **XGrammar vs KV5's `NameConstraint`:** the brief assumed XGrammar; KV5 did not use it.
8. **8B tokenizer:** a small download (Qwen3-8B @ `b968826d…` tokenizer files) is needed for 8B
   token counts; I did not download it without approval.
