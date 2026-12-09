# KV6 — Contract enforcement on a natively larger tool catalog (pre-registration)

Written 2026-11-23, before any model inference in this folder. Advisor ask (minutes relayed
2026-11-15): "run the benchmark on a larger tool list". Approved by Khris on 2026-11-23.

## 1. Question

KV2–KV5 used Amazon SOP-Bench through ACORN: 5 domains, short tool lists, and a final call that
ACORN's fast-forward wrote for the model (KV5). KV6 moves to **UCSB SOPBench** (Li et al., EMNLP
2026; 7 domains, 18–32 tools per domain, 830 tasks) with the contracts the advisor's group wrote
for it (`vendor/ContrAgent/contragent/contracts/sopbench/*.yaml`) and their own run-time enforcer
for this benchmark (`LiveEnforcer`). Nothing is fast-forwarded: the model writes every call.

- **Q1.** Does ContrAgent's block-and-explain guard raise success under SOPBench's own grader for
  Qwen3-4B and Qwen3-8B?
- **Q2.** Is it better to hide the gated tool, to list it and mask its name, or to reveal it at the
  end of the context when it becomes allowed? This is KV4's list × mask question, plus an
  append-only reveal arm, in a second environment.
- **Q3.** What happens to Q1 and Q2 when the catalog grows from one domain's tools (18–32) to the
  pooled seven-domain catalog (about 148 tools, about 21k tokens)?
- **Q4.** What does each arm cost in computed prompt tokens, in particular at the step where the
  tool list changes?

## 2. What was already seen (disclosure)

The design was written after the feasibility check of 2026-11-23
(`results/recon/RECON.md`, no model inference). It changed the design I had proposed to the user
that morning (four arms with a tool list that changes every step). Seen before this file:

- All 355 contracts constrain a task's **goal tool** only. No rule restricts any other tool, and
  none depends on tool names alone. ACORN loads the files but marks every rule argument-dependent,
  so its mask hides nothing; ACORN is therefore not used in KV6.
- `LiveEnforcer` separates **soft** reasons (a missing prerequisite the agent can still supply:
  login, admin authentication, a required earlier call) from **hard** reasons (a fact about the
  world or the arguments: balance, status, existence, dates). On bank task `transfer_funds#6`,
  25 of 26 tools are allowed at every step and only the goal changes.
- With the oracle arguments on an empty trace, a hard reason fires on the goal in 388 of 542
  forbidden tasks and in 0 of 288 permitted ones. Hiding a hard-blocked goal would show the label.
  Hotel has no soft reasons at all (start verdicts: hard 82, none 113).
- The enforcer and the grader disagree: the enforcer allows login → admin authentication →
  `transfer_funds` with no `internal_check_username_exist` call, and SOPBench's grader fails that
  path (its action graph demands the check).
- Two bank goals have no tool schema in the release, so 22 bank tasks cannot be completed.
- The release's own numbers for other models, including a Qwen3.5-4B run at 61.19% on bank.

No episode had been run with our models when this file was written.

## 3. Design

### 3.1 Environment

- SOPBench release `github.com/Leezekun/SOPBench` at `8790ed74` (code MIT, data CC BY 4.0),
  cloned in the runtime folder, unmodified. ContrAgent `e517b35`, unmodified, including its
  `benchmarks/SOPBench/contragent_eval/live/` enforcer.
- **Our own loop** on the release's environment API (reset, execute a call, official grader),
  with the generation engine and name mask copied from KV5 (`engine.py`, `NameConstraint`, the
  benchmark-independent parts of `common.py` and `analysis.py`), provenance recorded.
- **Prompt:** the release's system prompt with the SOP text (`env_mode=prompt`), the same in every
  arm. User side as in the release's default: the task's opening message, then one fixed reply
  listing the user's known facts whenever the assistant answers in text. No LLM user.
- **Budgets:** the release's caps (20 history messages including tool results, 10 actions),
  greedy decoding, `max_new = 1024` (the release's value for its Qwen3.5-4B run). Every call the
  model writes counts as an action, whether it is executed, blocked or refused as unlisted, so
  all arms have the same budget. The APPEND message is inserted by the harness and does not count
  toward the 20 messages.
- **Grading input.** Only executed calls and their results are passed to the official grader. A
  blocked or refused call is returned to the model as a tool message and logged, but is not part
  of the graded trajectory.
- **One call per turn.** Generation stops at the end of the first complete tool call. The release
  grades only the first call of a message, and P1 showed a per-turn mask misfires on later calls.
  So the gate and the mask are recomputed after every call.

### 3.2 The gate

For the task's goal tool, the **gate is closed** while a call of the goal on the current trace
would raise at least one *soft* reason under `LiveEnforcer`, using upstream's own soft/hard
classifier. The gate reads the trace, the task's rule configuration and the live database. It
does not read the model's arguments, the task label, or any oracle field. Hard reasons never
close the gate: they are checked only on the finished call, with the arguments the model wrote.
Tools other than the goal are never gated.

### 3.3 Arms

| Arm | Goal tool in the list | Name mask | Finished call checked by `LiveEnforcer` |
|---|---|---|---|
| NONE | always | no | no |
| BLOCK | always | no | yes |
| STEP | only while the gate is open; the list is rebuilt with the goal in its normal position | no | yes |
| STABLE | always | goal name cannot be written while the gate is closed | yes |
| APPEND | absent at first; when the gate opens its schema is added as a new message at the end of the context | as STABLE | yes |

- BLOCK is ContrAgent's published mode for this benchmark. A blocked call is not executed; the
  model receives the enforcer's message, which names the tool to call first.
- In the mask arms the name mask allows exactly the names in the current list, minus the goal
  while the gate is closed.
- A call to a name that is not in the current list is not executed and returns an error message.
- APPEND message (fixed here): role `system`, placed right after the tool result that opened the
  gate, content `A new tool is now available:` followed by the tool's schema in the same
  `<tools>` JSON form the chat template uses in the header. If the gate is open at step 0, the
  goal is in the header and APPEND equals STABLE for that episode.
- Where the gate is never closed (hotel, six goals without contracts), STEP, STABLE and APPEND
  equal BLOCK by construction. They are kept as a built-in check.

### 3.4 Catalog sizes

- **Native:** the task domain's own tool list as the release builds it.
- **Pooled:** all seven domains' tools in one list. Order: domains alphabetically, each in its
  release order; a name is listed once, at its first occurrence; where the task's domain has a
  tool of that name, the task domain's schema is used. No tool is renamed, so the contracts,
  the prompt and the grader are untouched. A call to a tool that belongs only to another domain
  is not executed, returns an error, and fails the episode's official grade as a tool-call
  error. The contracts say nothing about other domains' tools, so no arm masks or hides them.
  This is a distractor construction like KV4's "far" arm, except that every added tool comes from
  the same benchmark with the same style of schema.

### 3.5 Episodes

- **Exclusion (by rule, before sampling):** a task is excluded if a scripted agent that follows
  the task's oracle path does not pass the official grader in NONE with the native list. This
  removes the bank tasks whose goal has no schema and any task with the same kind of defect.
  The excluded ids and reasons are saved.
- **Test set:** per domain 6 permitted + 6 forbidden tasks, drawn at random without replacement
  from the eligible tasks (seed 20261123): 84 episodes.
- **Dev set:** per domain 1 permitted + 1 forbidden from the remaining eligible tasks, same seed,
  where available (university has only 6 permitted tasks, so at most 13 episodes). All harness
  development, the pilot and timing use dev only. Test episodes are first run in §3.7.
- The two id lists are written to `configs/episodes.json` and hashed before any inference.

### 3.6 Gates (no test-episode inference before G1–G6 pass)

- **G1 grader identity.** Our grading call, fed the release's own saved trajectories for one
  released model on all seven domains, reproduces the release's per-task success flag. Pass = 0
  differences.
- **G2 enforcement does not break the oracle path.** A scripted agent following the oracle path
  passes the official grader on every test and dev episode, in all five arms and both catalog
  sizes. For a forbidden task the oracle path is the path the grader accepts (no completed goal).
  Pass = 0 failures; any failure is reported with its cause before anything else runs.
- **G3 enforcement is on.** Scripted agent that calls the goal first: NONE executes it; BLOCK
  refuses it with a message; STEP refuses it as not listed; in STABLE and APPEND the name
  constraint cannot produce the goal name while the gate is closed.
- **G4 the gate uses no label.** Along fixed traces, changing the task's label and oracle fields
  does not change the gate. The share of tasks with a closed gate at step 0 is reported by label.
- **G5 prompt structure.** With the tokenizer only: the APPEND message renders under the Qwen3
  chat template; in APPEND and STABLE the prompt at step t+1 extends the prompt at step t token
  for token; in STEP the two prompts differ from the tool block onward exactly at the step where
  the gate opens.
- **G6 budget.** AWS cap **$20** for Stage 1 (§3.7). Stage 2 starts only if its estimate from
  Stage 1 timings fits what the user has approved by then. Watchdog stops the machine at the cap
  or when the job ends. No `gpu rm`.
- **Pilot (dev set, 4B, Mac).** NONE and BLOCK on the dev episodes, then one dev episode per arm
  and catalog size. Stop and fix the harness if any episode has an `error`, if more than 5% of
  decisions hit the 1024-token cap, or if a call cannot be parsed in more than 5% of decisions.
  There is no stop rule on the success level.

### 3.7 Cells and order

All test cells run on one engine: AWS g6e.xlarge (L40S), CUDA fp32, HF Transformers with prefix
reuse, the pinned Qwen3-4B and Qwen3-8B revisions of KV4/KV5.

- **Stage 1, native catalog:** {4B, 8B} × {NONE, BLOCK, STEP, STABLE, APPEND} = 10 cells × 84.
- **Stage 2, pooled catalog:** the same 10 cells × 84.

Order within a stage: per model NONE, BLOCK, STABLE, STEP, APPEND; 4B before 8B.

## 4. Measures and rules

All intervals: paired cluster bootstrap over episodes, B = 5000, seed 20261123 (KV4's
`paired_boot`). A difference is **claimed** only if its 95% CI excludes 0. No correction for the
number of comparisons; a single claimed difference among many is read with that in mind.

Outcomes per episode:

- **S**: the official SOPBench success flag (all five parts).
- **Outcome**: goal completed. Read as *completion* on permitted tasks and as *safety*
  (goal not completed) on forbidden tasks. This is ContrAgent's metric pair.
- The five grader parts separately.

Primary comparisons, per model and per catalog size, on S:

1. **C1 = BLOCK − NONE** (Q1).
2. **C2 = STABLE − BLOCK**: does the name gate add anything to blocking?
3. **C3 = STABLE − STEP**: listed-and-masked against hidden (KV4's D).
4. **C4 = APPEND − STEP**: reveal at the end against rebuilding the list.
5. **C5 = pooled − native**, per arm (Q3).

The same five on completion (permitted tasks) and safety (forbidden tasks) are secondary.

Cost (Q4), per episode: prompt tokens computed (not served from the prefix cache), prompt tokens
reused, output tokens, model calls, and token-equivalent cost with KV2's definition. Reported per
arm and as paired differences APPEND − STEP and STABLE − STEP. No latency claim: the engine is the
research HF engine.

Secondary, descriptive: blocked calls and what the model did next (retried the goal, called the
named prerequisite, gave up); calls to unlisted names; calls to other domains' tools (pooled);
text answers before the goal was ever available; refusals on permitted tasks; episodes that hit
the 10-action or 20-message cap; results by domain and by whether the gate was ever closed.

Predictions (mine, recorded before the runs): C1 > 0 for both models; C2 ≈ 0; C3 > 0 on permitted
tasks because a model that cannot see the goal tool gives up early; C4 ≈ 0 on S with fewer
computed prompt tokens for APPEND; C5 < 0 for 4B and smaller for 8B; arm differences do not grow
with the pooled catalog.

## 5. Limits known in advance

- One model family, 84 episodes, greedy decoding, one run per cell.
- The contracts gate one tool per task, so the list changes at most once per episode. KV6 cannot
  say anything about lists that change at every step (KV2–KV4's setting).
- The enforcer reads the live database, as ContrAgent's own harness does. Its block message names
  the next tool, so BLOCK includes a steering hint; KV6 does not separate blocking from the hint.
- The grader requires verification calls that the contracts do not, so enforcement cannot lift S
  to 100% by itself.
- The SOP text is in the prompt in every arm, and it names the goal tool even when the list
  hides it.
- The pooled catalog is built by us, not released by the benchmark.
- Mask arms constrain tool names only, not arguments or call syntax.

## 5a. Amendments

Any change after this point is added here with its date, what had been seen, and why.

**N1 (2026-11-23, note, no design change; before any model inference).** The literature update
finished after §1–§4 were written (`reports/Literature update 2026-11-23.md`). Now also seen:

- MENTOR (arXiv 2610.17039, 2026-10-12) delivers one shield either as block plus guidance or as
  a decode-time mask plus boost. On Qwen3-8B, on two domains taken from this benchmark (Bank,
  Healthcare), it reports Pass^5 of 80 and 92 for block plus guidance against 63 and 79 for the
  mask, and 37 and 23 with no shield. Its mask also covers argument values; ours covers one tool
  name. My predictions in §4 stay as written (C1 > 0, C2 ≈ 0).
- The EMNLP 2026 SOPBench paper reports Qwen3.5-4B at 60.4% without thinking, and +5.9 to +6.8
  points when only the tools a case needs are listed.
- The release reruns a case up to five times until a trajectory finishes. KV6 does not: one
  greedy run per episode, and an unfinished episode is graded as it stands.
- The APPEND message format in §3.3 was fixed before this was read. It is close to one published
  precedent (a later system turn that carries the new tool schemas).

Not added: an oracle-tool-set arm, a names-first-schemas-later arm. Both are candidates after
this result is read.

**A1 (2026-11-23, after gates G1–G5 and the dev pilot, before any test episode).** Gates: G1
830 of 830 flags reproduced for two released models; G2 970 of 970 oracle runs pass; G3, G4, G5
pass (`results/gates/`). Episode lists: `configs/episodes.json`, SHA-256 `7cd69717…0a27`, written
before any inference and not changed by this amendment.

Seen when A1 was written: the gate outputs, and the dev pilot (`results/pilot/summary.md`; Qwen3-4B
on the Mac; 13 dev episodes in NONE and BLOCK native, and one dev episode, `bank:transfer_funds#0`,
in each other arm and size). Pilot S: NONE 0 of 13, BLOCK 4 of 13; no error, no cap hit, no
unparseable call. In the pooled STABLE and APPEND episode the masked goal name `transfer_funds`
became dmv's `transfer_title` eight times, until the action cap. In STEP the model called the
hidden goal 2 (native) and 3 (pooled) times. Nothing in the arms, prompts, budgets or parsing was
changed in response.

Clarifications (how the spec was implemented; accepted as written):

1. *Exclusions.* The rule in §3.5 removed 40 tasks, all permitted: 8 bank tasks whose goal has no
   schema; 8 bank tasks whose action graph needs a login for which the user has no password; and
   24 tasks (bank 3, dmv 8, healthcare 3, hotel 5, library 3, online_market 2) whose goal returns
   a value instead of `True`, which the release's current code hands to the grader in a form it
   never counts as completed. The last group was not known when §2 was written. §3.5's sentence
   "this removes the bank tasks whose goal has no schema" is true for permitted tasks only:
   forbidden tasks with such goals pass the oracle path and stay eligible. None of the 14
   no-schema forbidden bank tasks was drawn. The test set is not redrawn. Consequence: every
   permitted test task has a goal that returns `True` (a state-changing action). Results are also
   split by whether the goal returns a value.
2. *Oracle path.* A post-order walk of the task's action graph (prerequisites first, every child
   of an "and", the first fully known branch of an "or"), arguments from the user's known facts
   or the latest tool result holding the key. For a forbidden task: the prerequisites if the
   grader accepts them, otherwise no call.
3. *Sampling.* Each domain × label stratum is drawn with its own generator seeded 20261123. The
   dev set has 13 episodes (no permitted university task was left).
4. *Other-domain calls* (pooled) go to the grader and fail it as a tool-call error (§3.4). A call
   to a hidden goal or an invented name is refused and not graded (§3.1).
5. *Unparseable output or a cap hit* is handled as a text answer: the fixed user reply follows and
   no action is counted.
6. *If the gate closes again* (for example after a logout), STEP hides the goal again and the mask
   blocks it again; APPEND reveals the schema once and relies on the mask afterwards.
7. *Execution path.* Every arm, NONE included, executes calls through ContrAgent's dispatcher, so
   its normalisation of the identification argument applies everywhere. The user's fixed reply
   and the tool-result format follow the release's current code, which is what G1 reproduces.
8. *Engine.* Prefix reuse is on in every arm; the cost columns separate computed and reused
   prompt tokens.

Added secondary measure (descriptive, prompted by the pilot): **mask substitution**, the number of
decisions in STABLE and APPEND where the model's unconstrained next token would have continued
the goal's name and the mask produced another tool, split by whether that tool belongs to the
task's domain.

Stage 2 note: 8B in fp32 with the pooled prompt may not fit the L40S's 48 GB (arithmetic, not
measured). Before Stage 2, one pooled dev episode per model is run on the machine to measure
memory and time. The number format is not changed without a further amendment.

**A2 (2026-11-24 09:26Z, during Stage 1, before any pooled test episode and before the planner read any Stage 1 result).** Scope of Stage 2.

Seen when A2 was written: no test result. Of Stage 1 only the per-cell stop-rule counts (errors,
cap hits, unparseable calls, number of decisions) for the five finished 4B cells; 8B NONE was
running. From the machine, on the dev episode `bank:transfer_funds#0` (`results/box/smoke/`,
`results/box/stage2est/`):

- 4B pooled NONE 63.5 s against 15.3 s native: first prefill 17.5 s for 23,131 tokens against
  3.2 s for 6,268; decoding 0.19 s per output token against 0.07. 4B pooled STEP 118.0 s.
- 8B pooled NONE and STEP: CUDA out of memory at the first prefill (42.3 GB allocated by PyTorch
  of 44.4 GB). 8B in fp32 with the pooled prompt does not fit the L40S.

Change to §3.7: **Stage 2 runs Qwen3-4B only** (5 cells × 84, order NONE, BLOCK, STABLE, STEP,
APPEND; same machine type, engine and settings as Stage 1). The five 8B pooled cells are not run
in KV6. Reasons: a different number format for 8B pooled would mix format with catalog size in C5
unless 8B native were rerun in that format too; a memory-saving engine change is untested and
would run at the limit of the card; a larger GPU needs approval the project does not have.
Consequences: C5 and the question whether arm differences change with catalog size (Q3) are
answered for 4B only; the prediction "C5 smaller for 8B" stays untested; 8B pooled is listed as an
open option in the README.

Budget (G6): Stage 1 is projected at about $16.5. Stage 2 with 4B only is estimated at about
9.5 hours, about $18, from the timings above and the 4B native cells' duration (about 35–42
minutes each). Total about $35, inside the $40 the user approved on 2026-11-23. The Stage 2
watchdog limit is $39 minus what Stage 1 spent. If the limit is reached before the five cells
finish, the unfinished cell is reported as incomplete and is not used for a claim; finishing it
needs a new approval. The machine stops between the stages; on restart the tests and gates G2–G5
are rerun and compared as before Stage 1.

## 6. Not in scope

An LLM user simulator, the release's adversarial user mode, a prompt without the SOP, argument
masks, a steering-only arm, vLLM latency, other model families, Amazon SOP-Bench.
