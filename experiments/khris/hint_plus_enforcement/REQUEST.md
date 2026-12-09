# KV8 — A step-0 hint combined with procedure enforcement (pre-registration)

Written 2026-11-30 by the planner, before any KV8 model inference. Started on the user's
instruction of 2026-11-30 ("do it", in reply to the proposal "run one new experiment, KV8, on the
Mac at no AWS cost: hint plus enforcement combined"). No AWS spend: every cell runs on the Mac.

## 1. Questions

KV7 put a procedure contract on every tool of UCSB SOPBench and compared eight ways of delivering
it to Qwen3-4B. A single step-0 message that lists the calls owed before the goal, with no
procedure enforcement (HINT), reached 76 of 102; refusing out-of-order calls with a message that
names the owed calls (P_GUIDE) reached 72; the difference is not claimable. Enforcement lowered
completion on permitted tasks (50 of 60 without it, 32 with P_GUIDE, 16 with the name mask). KV7
never gave the hint and the enforcement together. KV8 asks:

- **Q1.** Once the model has the hint, does procedure enforcement add anything?
- **Q2.** Does the hint add to enforcement, and does it remove the completion loss?
- **Q3.** Does the hint change the ranking of the deliveries (bare refusal, guidance, hide, mask,
  append), in particular does it rescue the name mask?
- **Q4.** Do KV7's claimed differences repeat on a second, independent draw of episodes?

## 2. What was already seen (disclosure)

- All of KV7 (`Experiments/KV7_procedure_duties/README.md`): S of 102 NONE 25, BASE 50, HINT 76,
  P_BARE 60, P_GUIDE 72, P_HIDE 63, P_MASK 56, P_APPEND 65; D1–D7; completion, cost and the
  descriptive findings; the dev pilot of all eight arms on the 13 dev episodes.
- All of KV6 (final, 15 cells).
- The choice to combine the hint with enforcement was made after reading KV7's test results. For
  that reason **KV8 does not reuse KV7's test episodes** (§3.5); the arms KV7 already ran are run
  again on the new draw, so every KV8 comparison is paired inside KV8.
- No model has been run with any H arm.

## 3. Design

### 3.1 Environment, monitor, engine

Unchanged from KV7 (`REQUEST.md` §3.1, §3.2, §3.4 there): UCSB SOPBench at commit `8790ed74`,
native catalog, the release's prompt with the SOP text, 20 history messages, 10 actions, one call
per turn, greedy decoding, `max_new = 1024`, the official grader, only executed calls go to the
grader; `DutyMonitor` with called-only semantics, reading no label; ContrAgent's `LiveEnforcer` on
in every arm; Qwen3-4B (`Qwen/Qwen3-4B-Instruct-2507`, revision `cdbee75f…`), Apple M5 Max, MPS
fp32, KV6's engine with prefix reuse and `NameConstraint`. KV7's harness is copied with
provenance; KV7's folder is not changed.

### 3.2 Arms

A 2 × 6 design: hint (off, on) × delivery of the procedure contract.

| Delivery | Hint off (KV7's arm, rerun) | Hint on |
|---|---|---|
| no procedure enforcement | BASE | HINT (KV7's arm, rerun) |
| bare refusal | P_BARE | **H_BARE** (new) |
| refusal with guidance | P_GUIDE | **H_GUIDE** (new) |
| inadmissible tools hidden | P_HIDE | **H_HIDE** (new) |
| inadmissible names masked | P_MASK | **H_MASK** (new) |
| step-0 tools, later tools appended | P_APPEND | **H_APPEND** (new) |

An H arm is the P arm of its row plus KV7's hint message at step 0, placed and worded exactly as
in KV7's HINT (a `system` message after the first user message, not counted in the 20 messages;
no message if nothing is owed). **No text is new or changed**: bare, guidance, hint and append
texts are KV7's (`REQUEST.md` §3.3 there). In H_APPEND the hint comes first and append messages
follow as tools become admissible. In H_HIDE and H_MASK the hint may name tools that are not yet
listed or not yet writable; that is intended. NONE is not rerun.

### 3.3 Episodes

- **Test:** a fresh draw from the KV6-eligible tasks (830 minus KV6's 40 exclusions) that are in
  none of KV6's test, KV6's dev and KV7's test lists. Permitted: min(10, tasks left) per domain
  (expected 10 for bank, dmv, healthcare, hotel, online_market; 4 for library; 0 for university).
  Forbidden: 6 per domain for all seven. Expected 96 episodes (54 permitted, 42 forbidden). Each
  domain × label stratum is drawn with its own generator seeded 20261130, over the fresh pool in
  release order. The list is written and hashed before any inference.
- **Dev:** KV6's 13 dev episodes, as in KV7.

### 3.4 Gates

- **G1 harness identity.** KV8's code in the seven rerun arms (BASE, HINT, P_BARE, P_GUIDE,
  P_HIDE, P_MASK, P_APPEND) on the 13 dev episodes repeats KV7's dev pilot
  (`KV7/results/pilot/4b_<ARM>_native_mps.*`) decision for decision. Pass = 0 differences.
- **G2 oracle path.** With the scripted oracle policy, every one of the 12 arms passes the
  official grader on every eligible permitted task and refuses or hides nothing on the oracle path.
- **G3 enforcement on.** KV7's single-deletion variants: each H arm refuses, hides or masks at
  exactly the same call, in the same way, as its P arm; over all scripted runs of the ten
  enforcing arms the executed calls never fail `dirgraph_satisfied`.
- **G4 no label.** Monitor outputs, hint and guidance text do not change when the label and the
  oracle fields of a task are changed.
- **G5 prompt structure** (tokenizer only): in every H arm the rendered prompt equals the P arm's
  prompt with the hint message inserted at KV7's HINT position and nothing else changed; in
  H_MASK and H_APPEND the prompt at step t+1 extends the prompt at step t token for token; in
  H_HIDE prompts differ from the tool block onward exactly where the admissible set changes.
- **Pilot (dev).** The five H arms on the 13 dev episodes (the seven rerun arms are covered by
  G1). Stop and fix the harness if any episode has an `error`, if more than 5% of decisions hit
  the 1024-token cap, or if more than 5% cannot be parsed. No stop rule on the success level.

### 3.5 Cells and order

12 cells × the test episodes, in this order, so that the cells for Q1 and Q2 finish first:
HINT, P_GUIDE, H_GUIDE, P_MASK, H_MASK, BASE, P_BARE, H_BARE, P_HIDE, H_HIDE, P_APPEND, H_APPEND.
KV7's per-cell stop check is kept (error, cap hits, unparseable calls). The analysis script is
written and tested on dev files, then frozen (SHA-256 recorded) before any test cell is read, and
is run once, after the last cell. If the chain has to be cut short, an amendment says which cells
exist and the analysis is run on those only.

## 4. Measures and rules

Intervals: paired cluster bootstrap over episodes, B = 5000, seed 20261130. A difference is
**claimed** only if its 95% CI excludes 0. No correction for the number of comparisons; E1 and E2
are the two primary comparisons, everything else is secondary.

Outcomes per episode: **S** (official success), the five grader parts, goal completed (completion
on permitted, safety on forbidden tasks). S is reported over all episodes and separately for
permitted and forbidden episodes.

Primary comparisons on S:

1. **E1 = H_GUIDE − HINT**: what enforcement adds to the hint (Q1).
2. **E2 = H_GUIDE − P_GUIDE**: what the hint adds to enforcement (Q2). The same difference on
   completion (permitted) answers the second half of Q2.

Secondary comparisons on S:

3. **E3 = H_MASK − P_MASK**: does the hint help under a mask.
4. **E4 = H_MASK − H_GUIDE**: mask against block with guidance when both have the hint (KV7's D3
   with the hint on).
5. **E5 = H_GUIDE − H_BARE**: does guidance in the refusal still matter with the hint (KV7's D2
   with the hint on).
6. **E6 = H_HIDE − P_HIDE**, **E7 = H_APPEND − P_APPEND**, **E8 = H_BARE − P_BARE**.
7. **Hint main effect over the five enforcing deliveries**: per episode, mean S of the five H arms
   minus mean S of the five P arms. **Interaction**: E3 − E2 (does the hint help the mask more
   than it helps guidance).
8. **Best enforcing arm with the hint against the hint alone** is not tested as a selected
   maximum; each H arm − HINT is reported with its interval.

Replication (Q4): KV7's D1–D7 computed on KV8's cells with the same rule, shown next to KV7's
values. Also reported, as a descriptive pooled estimate, D1–D7 over KV7's and KV8's episodes
together (the two draws are disjoint; same engine, model and texts).

Completion (permitted) and safety (forbidden): per arm, and as paired differences for E1–E4.

Cost per episode, per arm and as paired differences for E1–E4: prompt tokens computed and reused,
output tokens, model calls, list rebuilds, wall seconds.

Secondary, descriptive (KV7's definitions): refused calls and what the model did next; mask
substitution and whether the written tool was owed; permitted episodes that end without a goal
call; calls to hidden names in the hide arms; forbidden episodes in which the goal executed;
episodes at the action or message cap; results by domain.

Predictions (mine, before the runs):

- E1: small and positive on S, about +0.03, interval includes 0. Enforcement makes the completed
  goals correct but still costs some completions.
- E2: positive, about +0.05 to +0.10 on S, larger on permitted tasks; completion on permitted
  rises but stays below HINT's. Low confidence that it is claimable.
- E3: positive and the largest of the hint effects (claimed); E4: still negative but smaller in
  size than KV7's D3 (−0.16).
- E5: near 0 (the hint already carries what the guidance says).
- Hint main effect: positive, claimed.
- Replication: D1, D2, D3 and D5 keep their signs; D1 and D5 are claimed again; D6 again not.

## 5. Limits known in advance

- KV7's limits carry over: the procedure contracts come from the benchmark's own dependency data,
  which the grader also uses, so `dirgraph_satisfied` holds by construction in the enforcing arms;
  one model, one engine, greedy decoding, one run per cell; called-only semantics; the hint and
  the guidance name calls and argument fields, not values; masks constrain names only and have no
  boost; no permitted university task.
- Library contributes only the permitted tasks that are left (expected 4), so the domain mix of
  permitted episodes differs from KV7's.
- The hint is given once, at step 0, and is not refreshed.
- KV8's question was chosen after KV7's results; the fresh draw protects the estimates, not the
  choice of question.

## 5a. Amendments

Any change after this point is added here with its date, what had been seen, and why.

**A1 (2026-12-01 05:53Z, after gates G1–G5 and the dev pilot, before any test episode; the test chain started at 05:53:58Z).** No
change to arms, texts, budgets, monitor, episode rule, comparisons or predictions.

Gates (`results/gates/`): G1 0 differences in 673 decisions over the seven rerun arms against
KV7's dev pilot; G2 9,480 oracle runs (12 arms × 790 tasks), 0 failures; G3 2,676 deletion variants
× 10 enforcing arms, refusal exactly in the 1,037 variants that fail the graph check without
enforcement, 0 differences between an H arm and its P arm, 0 graph failures in enforcing runs; G4
and G5 0 violations (33,190 decisions compared for "H prompt = P prompt plus the hint turn").

Episode list `configs/episodes.json`, SHA-256 `a212f47b…1838`, written before any KV8 inference:
96 test episodes, 54 permitted (bank, dmv, healthcare, hotel, online_market 10 each; library 4, all
that were left; university 0) and 42 forbidden (6 per domain). Two test episodes have an empty
oracle path (KV7's draw had none). Every eligible task has at least one owed call, so every
episode of a hinted arm receives the hint.

Seen when A1 was written: the gate outputs and the dev pilot (`results/pilot/summary.txt`; 13 dev
episodes per arm; no error, cap hit or unparseable call). Pilot S of 13: BASE 4, HINT 8, P_BARE 8,
P_GUIDE 7, P_HIDE 7, P_MASK 7, P_APPEND 7, H_BARE 9, H_GUIDE 9, H_HIDE 9, H_MASK 9, H_APPEND 8;
permitted S of 6: 0, 4, 1, 2, 0, 2, 2, 4, 4, 4, 4, 3. Observed and left as they are:

1. With the hint the enforcement rarely acts on dev: refusals or substitutions 1 in H_GUIDE (10 in
   P_GUIDE), 1 in H_BARE (15), 1 in H_MASK (20), 2 in H_APPEND (6), all in one episode.
2. In H_HIDE the model never called a hidden name (11 times in P_HIDE).
3. Every hinted arm executed the same two forbidden dev goals that ContrAgent's enforcer lets
   through (KV7's A1 item 2), so 5 of 7 forbidden dev episodes are safe with the hint against 7 of
   7 in P_BARE and P_HIDE. Safety in an H arm can therefore be lower than in its P arm; safety
   differences for E1–E4 are already in §4.

Analysis frozen at 2026-12-01 05:53Z (hashes taken at 05:53:27Z), before the test chain started: `scripts/analysis.py` SHA-256
`b0d6ffaf8ce77acae3d96d2f5e739c99bb194f881c7a09721ba50baffb102ce3`, `scripts/analysis_kv7.py`
`85e54560340d505f591c782a2030255d34d5bf4b2c6286cdc9b1d02c44865f98` (KV7's frozen analysis, unchanged),
`scripts/stats.py` `0e04166c6ab960f0b2aa2be5b83156904081a8012d5e8b1b2a6d6b32f2358aa9`.

## 6. Not in scope

Qwen3-8B, the pooled catalog, a hint refreshed at every step, a mask with a boost, argument
masks, result-aware duties, vLLM latency, other benchmarks.
