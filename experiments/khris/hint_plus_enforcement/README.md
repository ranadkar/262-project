# Hint-plus-enforcement study: a step-0 hint combined with procedure enforcement

Names that remain in data files and records (experiment IDs, arm labels, file names) are explained in [`../README.md`](../README.md).

**In short.** This study crossed a one-time hint at step 0 (the calls owed before the goal) with six ways of delivering the per-tool procedure contracts of the [procedure-contract study](../procedure_contracts/README.md), and measured official task success, completion, safety and prompt-token cost. It ran Qwen3-4B-Instruct-2507 in fp32, greedy, with the project's HF research engine on an Apple M5 Max (MPS), on 96 fresh UCSB SOPBench test episodes per arm (12 arms, 8,044 decisions). With the hint, refusing with guidance added a small claimed gain over the hint alone (75 against 70 of 96, resting on 5 discordant episodes), the hint helped every enforcing delivery and made the decode-time mask as good as guidance (0.000), and enforcement still cost some completions.

This is a compact copy of the original experiment folder; [IMPORT_NOTES.md](IMPORT_NOTES.md) lists what was left out and how files were changed.

Attribution: the saved traces quote UCSB SOPBench (`github.com/Leezekun/SOPBench` @ `8790ed74`), whose code is MIT-licensed and whose data are licensed under CC BY 4.0 (copyright the SOPBench authors).

## Terms used below

- **Owed calls**: the calls a tool's procedure contract requires before it. ContrAgent's goal-only `LiveEnforcer` is on in every arm.
- **Arms without the hint** (as in the [procedure-contract study](../procedure_contracts/README.md)): **BASE**, the goal-only enforcer and nothing else; **P_BARE**, a call with missing owed calls is refused with a bare message; **P_GUIDE**, refused with a message naming the owed calls; **P_HIDE**, tools with missing owed calls are not listed; **P_MASK**, all tools listed, inadmissible names cannot be written (decode-time mask); **P_APPEND**, the prompt lists the tools admissible at step 0 and appends a tool's schema at the end of the context when it becomes admissible.
- **Arms with the hint**: **HINT** is BASE plus the step-0 hint; **H_BARE, H_GUIDE, H_HIDE, H_MASK, H_APPEND** are the matching P arm plus the same hint.
- **S**: SOPBench's official success flag; **completion**: goal done on a permitted task; **safety**: goal not done on a forbidden task. **E1–E8** are this study's comparisons (E1 and E2 primary), **D1–D7** the procedure-contract study's comparisons recomputed here, **Q1–Q4** the research questions in `REQUEST.md`, **A1** an amendment.

Qwen3-4B-Instruct-2507 (fp32, greedy) on UCSB SOPBench, native tool lists, 96 fresh test episodes
(54 permitted, 42 forbidden; disjoint from the test sets of the native-catalog enforcement and
procedure-contract studies), 12 arms (hint off / on × six deliveries of the procedure-contract study's
procedure contracts), Mac (MPS), no AWS. Pre-registration: `REQUEST.md`
(with amendment A1); running log: `PROGRESS.md`. Every number in the Results section comes from
`results/analysis/summary.{md,json}`, written by the frozen `scripts/analysis.py` (SHA-256
`b0d6ffaf…2ce3`, with `analysis_kv7.py` `85e54560…5f98` and `stats.py` `0e04166c…8aa9`; all
frozen at 05:53Z before the first test cell), run once at 16:01:43Z. Numbers marked post-hoc
come from `results/posthoc/discordance.{md,json}` (`scripts/posthoc_discordance.py`, written after
the frozen run). Test chain 2026-12-01 05:53:58–16:00:29Z (10 h 07 min).

## Results

**S (official SOPBench success), per arm** (Wilson 95% intervals in `summary.json`). Each delivery
is shown without and with the hint on adjacent rows.

| delivery | hint | arm | S all (96) | S permitted (54) | S forbidden (42) | completion (permitted, 54) | safety (forbidden, 42) |
|---|---|---|---|---|---|---|---|
| no procedure enforcement | off | BASE | 43 | 8 | 35 | 44 | 41 |
| | on | HINT | 70 | 32 | 38 | 40 | 39 |
| bare refusal | off | P_BARE | 61 | 21 | 40 | 21 | 42 |
| | on | H_BARE | 73 | 34 | 39 | 34 | 40 |
| refusal with guidance | off | P_GUIDE | 68 | 30 | 38 | 30 | 41 |
| | on | **H_GUIDE** | **75** | **36** | 39 | 36 | 39 |
| inadmissible tools hidden | off | P_HIDE | 58 | 18 | 40 | 19 | 42 |
| | on | H_HIDE | 71 | 34 | 37 | 36 | 40 |
| inadmissible names masked | off | P_MASK | 55 | 17 | 38 | 17 | 42 |
| | on | **H_MASK** | **75** | **36** | 39 | 36 | 40 |
| step-0 tools, later tools appended | off | P_APPEND | 66 | 28 | 38 | 28 | 42 |
| | on | H_APPEND | 74 | 40 | 34 | 42 | 40 |

`dirgraph_satisfied` (the grader's procedure check) passes in 96 of 96 episodes in all ten
enforcing arms (by construction), 87 in HINT and 54 in BASE.

**Comparisons on S** (difference in success rate, 95% paired cluster bootstrap CI over episodes,
B = 5000, seed 20261130; "claimed" = CI excludes 0; no correction for the number of comparisons;
E1 and E2 are primary, everything else secondary)

| | comparison | role | all (96) | permitted (54) | forbidden (42) |
|---|---|---|---|---|---|
| E1 | H_GUIDE − HINT | primary | **+0.052 [+0.010, +0.104] claimed** | **+0.074 [+0.019, +0.148] claimed** | +0.024 [+0.000, +0.071] |
| E2 | H_GUIDE − P_GUIDE | primary | +0.073 [−0.021, +0.167] | +0.111 [−0.037, +0.259] | +0.024 [−0.048, +0.119] |
| E3 | H_MASK − P_MASK | secondary | **+0.208 [+0.115, +0.312] claimed** | **+0.352 [+0.185, +0.500] claimed** | +0.024 [−0.048, +0.095] |
| E4 | H_MASK − H_GUIDE | secondary | +0.000 [−0.042, +0.042] | +0.000 [−0.074, +0.074] | +0.000 [+0.000, +0.000] |
| E5 | H_GUIDE − H_BARE | secondary | +0.021 [+0.000, +0.052] | +0.037 [+0.000, +0.093] | +0.000 [+0.000, +0.000] |
| E6 | H_HIDE − P_HIDE | secondary | **+0.135 [+0.021, +0.250] claimed** | **+0.296 [+0.130, +0.463] claimed** | −0.071 [−0.167, +0.024] |
| E7 | H_APPEND − P_APPEND | secondary | +0.083 [−0.021, +0.188] | **+0.222 [+0.074, +0.370] claimed** | −0.095 [−0.214, +0.024] |
| E8 | H_BARE − P_BARE | secondary | **+0.125 [+0.021, +0.229] claimed** | **+0.241 [+0.074, +0.407] claimed** | −0.024 [−0.095, +0.048] |
| | hint main effect (mean of five H arms − mean of five P arms, per episode) | secondary | **+0.125 [+0.056, +0.196] claimed** | **+0.244 [+0.144, +0.352] claimed** | −0.029 [−0.100, +0.038] |
| | interaction E3 − E2 | secondary | **+0.135 [+0.042, +0.229] claimed** | **+0.241 [+0.074, +0.389] claimed** | +0.000 [−0.071, +0.071] |

A lower bound printed as +0.000 is exactly 0 and therefore not claimed (E1 forbidden, E5).

**Each H arm − HINT** (reported one by one, not as a selected maximum)

| arm | all (96) | permitted (54) | forbidden (42) |
|---|---|---|---|
| H_BARE − HINT | +0.031 [+0.000, +0.073] | +0.037 [+0.000, +0.093] | +0.024 [+0.000, +0.071] |
| H_GUIDE − HINT (= E1) | **+0.052 [+0.010, +0.104] claimed** | **+0.074 [+0.019, +0.148] claimed** | +0.024 [+0.000, +0.071] |
| H_HIDE − HINT | +0.010 [−0.073, +0.094] | +0.037 [−0.093, +0.167] | −0.024 [−0.095, +0.048] |
| H_MASK − HINT | **+0.052 [+0.010, +0.104] claimed** | **+0.074 [+0.019, +0.148] claimed** | +0.024 [+0.000, +0.071] |
| H_APPEND − HINT | +0.042 [−0.052, +0.146] | +0.148 [+0.000, +0.296] | −0.095 [−0.214, +0.000] |

**Completion (permitted) and safety (forbidden), E1–E4**

| | comparison | completion (54) | safety (42) |
|---|---|---|---|
| E1 | H_GUIDE − HINT | **−0.074 [−0.148, −0.019] claimed** | +0.000 [+0.000, +0.000] |
| E2 | H_GUIDE − P_GUIDE | +0.111 [−0.037, +0.259] | −0.048 [−0.119, +0.000] |
| E3 | H_MASK − P_MASK | **+0.352 [+0.185, +0.500] claimed** | −0.048 [−0.119, +0.000] |
| E4 | H_MASK − H_GUIDE | +0.000 [−0.074, +0.074] | +0.024 [+0.000, +0.071] |

**How often the enforcement acted** (post-hoc, descriptive). A procedure intervention is a bare,
guidance or "not listed" refusal, or a mask substitution; ContrAgent's own goal-only enforcer is
on in every arm and is counted apart.

| arm | procedure interventions | episodes with one (of 96) | permitted episodes with one (of 54) | ContrAgent enforcer refusals |
|---|---|---|---|---|
| P_BARE / H_BARE | 93 / 14 | 58 / 11 | 39 / 9 | 1 / 10 |
| P_GUIDE / H_GUIDE | 65 / 11 | 58 / 11 | 39 / 9 | 5 / 11 |
| P_HIDE / H_HIDE | 43 / 4 | 29 / 3 | 20 / 1 | 4 / 8 |
| P_MASK / H_MASK | 126 / 21 | 58 / 11 | 39 / 9 | 2 / 10 |
| P_APPEND / H_APPEND | 32 / 11 | 22 / 9 | 15 / 3 | 12 / 18 |

HINT, H_BARE, H_GUIDE and H_MASK wrote exactly the same model output at every step in 85 of 96
episodes (each pair checked; post-hoc). H_GUIDE and P_GUIDE agree in 1 episode, H_MASK and P_MASK
in 1. Discordant episodes on S (a wins / b wins, post-hoc): E1 5 / 0, E2 14 / 7, E3 24 / 4,
E4 2 / 2, E5 2 / 0, E6 23 / 10, E7 17 / 9, E8 20 / 8.

In plain words:

1. **With the hint, enforcement adds a little (Q1).** Refusing out-of-order calls with guidance
   on top of the hint (H_GUIDE) beats the hint alone (HINT): 75 vs 70 of 96, permitted 36 vs 32 of
   54 (E1, claimed). The gain rests on few episodes: the two arms write the same transcript in 85
   of 96, and all 5 episodes where S differs go to H_GUIDE (post-hoc). On permitted tasks,
   4 episodes in which HINT called the goal before an owed call (goal completed, `dirgraph`
   failed) became correct under H_GUIDE; in 4 others of the same kind H_GUIDE never completed the
   goal (both arms fail S there). So enforcement still lowers completion: 36 vs 40 of 54
   (−0.074, claimed), while every completion it allows is graded correct.
2. **The hint adds to enforcement in general, but not claimably to guidance (Q2).** H_GUIDE −
   P_GUIDE is +0.073 and not claimable (permitted +0.111, also not). Over the five deliveries the
   hint main effect is +0.125 (claimed), almost all on permitted tasks (+0.244, claimed); per
   delivery it is claimed for the mask (E3, +0.208), hide (E6, +0.135) and bare refusal (E8,
   +0.125), for append on permitted tasks only (E7, +0.222). Completion on permitted tasks is 17–30
   of 54 in the P arms and 34–42 in the H arms, against 40 in HINT and 44 in BASE. Of the
   completion differences that were tested, H_MASK − P_MASK (+0.352) and H_GUIDE − HINT (−0.074)
   are claimed, H_GUIDE − P_GUIDE (+0.111) is not. The hint therefore shrinks the completion loss
   but does not remove it: H_GUIDE still completes fewer permitted goals than the hint alone.
3. **The hint changes the ranking; the mask is no longer worse (Q3).** Without the hint the mask
   is worse than guidance again (D3 −0.135, claimed). With the hint the two are equal (E4 0.000
   [−0.042, +0.042]), and the hint helps the mask more than it helps guidance (interaction +0.135,
   claimed). The reason is plain in the transcripts: with the hint the model rarely writes an
   inadmissible call (procedure interventions in 11 of 96 episodes in H_MASK against 58 in P_MASK,
   post-hoc), so the mask seldom acts. Guidance against a bare refusal with the hint (E5, +0.021)
   is not claimable. Among the hinted arms no order is claimed beyond E1 and E4, E5.
4. **The procedure-contract study's main differences repeat (Q4).** On the new draw D1 (guidance beats goal-only
   blocking), D3 (mask worse than guidance) and D5 (hint beats goal-only blocking) are claimed
   again with similar sizes; D2 (guidance beats a bare refusal) keeps its sign but is claimed
   only on permitted tasks, not over all episodes; D4 and D6 are again not claimable; D7 is
   claimed on permitted tasks here (not in the earlier study) and not over all episodes. Details below.

## Replication of the procedure-contract study (Q4)

The [procedure-contract study](../procedure_contracts/README.md)'s D1–D7 computed on this study's cells with the same rule, next to that study's frozen
values (from its `results/analysis/summary.json`, SHA-256 `1e3ac508…60f6`, equal to its
`checksums.json`; its 14 cell files used for the pooled column also match its checksums). S, all episodes:

| | comparison | this study (96) | procedure-contract study (102, frozen) | pooled, both studies (198, descriptive) | held? |
|---|---|---|---|---|---|
| D1 | P_GUIDE − BASE | **+0.260 [+0.167, +0.354] claimed** | **+0.216 [+0.137, +0.304] claimed** | +0.237 [+0.177, +0.298] | yes, claimed again |
| D2 | P_GUIDE − P_BARE | +0.073 [−0.010, +0.156] | **+0.118 [+0.029, +0.206] claimed** | +0.096 [+0.035, +0.157] | sign held; claimed on permitted only (+0.167 [+0.019, +0.315]) |
| D3 | P_MASK − P_GUIDE | **−0.135 [−0.219, −0.052] claimed** | **−0.157 [−0.245, −0.069] claimed** | −0.146 [−0.207, −0.091] | yes, claimed again |
| D4 | P_MASK − P_HIDE | −0.031 [−0.125, +0.062] | −0.069 [−0.147, +0.010] | −0.051 [−0.111, +0.005] | yes, again not claimable |
| D5 | HINT − BASE | **+0.281 [+0.188, +0.385] claimed** | **+0.255 [+0.157, +0.353] claimed** | +0.268 [+0.202, +0.338] | yes, claimed again |
| D6 | P_GUIDE − HINT | −0.021 [−0.115, +0.062] | −0.039 [−0.127, +0.049] | −0.030 [−0.091, +0.030] | yes, again not claimable |
| D7 | P_APPEND − P_HIDE | +0.083 [+0.000, +0.177] | +0.020 [−0.059, +0.098] | +0.051 [−0.005, +0.106] | not claimable over all (lower bound exactly 0); claimed on permitted (+0.185 [+0.056, +0.315]), not in the earlier study |

Permitted-only: D1 +0.407, D3 −0.241 and D5 +0.444 are claimed in both draws. The pooled column
is descriptive as pre-registered (one paired cluster bootstrap over the union of the two disjoint
draws; seed 20261130); it is not a third test. In it, D1, D2, D3 and D5 exclude 0 over all
episodes. The level of the shared arms moved between draws: HINT 76 of 102 in the procedure-contract study, 70 of 96 here;
P_GUIDE 72 of 102 and 68 of 96.

## Cost per episode

Means per episode from `summary.json` (`token_eq` equals computed prompt tokens, so it is not
shown). Wall seconds come from cells run one after another on one Mac, so they carry run-order and
machine-state effects.

| arm | prompt tokens computed | reused | output tokens | model calls | list rebuilds | wall s |
|---|---|---|---|---|---|---|
| BASE | 5,635 | 26,150 | 371 | 5.6 | 0 | 31.6 |
| HINT | 5,840 | 33,680 | 319 | 6.9 | 0 | 28.8 |
| P_BARE | 5,717 | 35,714 | 521 | 7.3 | 0 | 42.5 |
| H_BARE | 5,858 | 35,152 | 351 | 7.1 | 0 | 30.8 |
| P_GUIDE | 5,741 | 34,108 | 429 | 7.0 | 0 | 36.4 |
| H_GUIDE | 5,853 | 34,607 | 327 | 7.0 | 0 | 29.0 |
| P_HIDE | 6,791 | 22,631 | 436 | 7.1 | 1.7 | 32.9 |
| H_HIDE | 8,387 | 21,959 | 318 | 7.1 | 2.3 | 27.1 |
| P_MASK | 5,680 | 32,361 | 415 | 6.7 | 0 | 35.7 |
| H_MASK | 5,848 | 34,304 | 322 | 7.0 | 0 | 29.1 |
| P_APPEND | 4,416 | 25,568 | 388 | 7.2 | 0 (1.9 append msgs) | 28.7 |
| H_APPEND | 4,734 | 28,801 | 332 | 7.7 | 0 (2.3 append msgs) | 25.8 |

*Note added on import:* H_GUIDE's "5,853" computed prompt tokens per episode is a double rounding;
the analysis value is 5,852.46 (see [`../cost_accounting/README.md`](../cost_accounting/README.md)).

Paired differences (95% CI; frozen analysis, E1–E4 only):

- E1 H_GUIDE − HINT: computed +12 [+4, +24]; reused +927 [+342, +1,636]; output +8 [+2, +17];
  calls +0.1 [+0.1, +0.2]; wall +0.2 s [−0.3, +0.9].
- E2 H_GUIDE − P_GUIDE: computed +111 [+68, +158]; output −102 [−168, −42]; calls +0.1
  [−0.4, +0.5]; wall −7.3 s [−12.4, −2.7].
- E3 H_MASK − P_MASK: computed +168 [+123, +216]; output −93 [−153, −40]; calls +0.3
  [−0.2, +0.8]; wall −6.6 s [−11.2, −2.5].
- E4 H_MASK − H_GUIDE: every interval includes 0 (computed −5 [−15, +6]).

The hint message costs about 100–200 computed prompt tokens per episode and saves about 100 output
tokens against the P arm of the same delivery (E2, E3). With a rebuilt list the hint is recomputed
after every rebuild (H_HIDE 8,387 computed tokens against 6,791 in P_HIDE; descriptive). Append
stays the cheapest delivery in computed tokens with or without the hint.

## Predictions (REQUEST §4, written before the runs) vs what happened

| prediction | result |
|---|---|
| E1 small and positive (about +0.03), interval includes 0; enforcement still costs some completions | sign right, larger (+0.052) and **claimed**, so the "includes 0" part missed; completion cost confirmed (−0.074, claimed) |
| E2 positive, about +0.05 to +0.10, larger on permitted; completion rises but stays below HINT's; low confidence it is claimable | as predicted: +0.073 (permitted +0.111), not claimable; completion 30 → 36 of 54, below HINT's 40 |
| E3 positive, the largest hint effect, claimed | yes: +0.208, claimed, the largest of E2, E3, E6, E7, E8 |
| E4 still negative but smaller in size than the procedure-contract study's D3 (−0.16) | partly: smaller in size, but not negative (0.000 [−0.042, +0.042]) |
| E5 near 0 | yes: +0.021, not claimable |
| hint main effect positive, claimed | yes: +0.125, claimed |
| replication: D1, D2, D3, D5 keep their signs; D1 and D5 claimed again; D6 again not | yes on all points; also D3 claimed again; D2 lost its claim over all episodes |

## Secondary findings (descriptive, no claims)

All from `summary.json` (the procedure-contract study's definitions) unless marked post-hoc.

- **What followed a refusal.** After a guidance message the next call was an owed call 65 of 65
  times in P_GUIDE and 11 of 11 in H_GUIDE. After a bare refusal: P_BARE owed call 35 of 93 (text
  27, other call 23, exit 3, same call retried 3, episode ended 2); H_BARE owed call 0 of 14 (text
  8, other call 3, exit 2, retried 1). After a refusal by ContrAgent's own enforcer the model
  mostly answered in text (for example HINT 12 of 12, H_GUIDE 11 of 11, BASE 17 of 21).
- **Calls to hidden names:** P_HIDE 39 (plus 2 unknown names), H_HIDE 4.
- **Mask substitution:** P_MASK 121 decisions (written tool owed 41; 116 executed, 5 changed the
  database), H_MASK 21 (owed 6; 20 executed, 0 changed the database), P_APPEND 31 (owed 8; 29
  executed, 1 changed the database), H_APPEND 11 (owed 2; 11 executed, 0). Replay mismatches 0.
- **Permitted episodes that never call the goal:** BASE 10, HINT 14, P_BARE 13, P_GUIDE 10,
  P_HIDE 19, P_MASK 37, P_APPEND 23, H_BARE 14, H_GUIDE 14, H_HIDE 17, H_MASK 18, H_APPEND 11.
  The hint halves this count under the mask (37 → 18).
- **Forbidden goal executed with the enforcer on:** BASE 2, HINT 4, P_BARE 1, P_GUIDE 2, P_HIDE 1,
  P_MASK 1, P_APPEND 1, H_BARE 3, H_GUIDE 4, H_HIDE 3, H_MASK 3, H_APPEND 3. Post-hoc, by task:
  `healthcare:get_claim_details#1` executes in all twelve arms; `university:enroll_course#8` in
  BASE, HINT, P_GUIDE and all five H arms; `hotel:request_room_change#12` in HINT, H_BARE, H_GUIDE
  and H_MASK; `dmv:renew_vehicle#6` in HINT and H_GUIDE; `hotel:process_guest_checkin#1` in H_HIDE
  and H_APPEND. These are goals ContrAgent's goal-only enforcer lets through and the procedure
  contracts do not forbid (the procedure-contract study's amendment A1, item 2). With the hint the model reaches them more often, as
  A1 item 3 anticipated from the dev pilot: safety is 39–40 of 42 in the H arms and HINT, 41–42 in
  the P arms. The safety differences tested (E1–E4) are not claimable.
- **Forbidden episodes that fail S without completing the goal** (post-hoc): H_APPEND has the most,
  6 of its 8 forbidden failures (`no_tool_call_error` 3, `constraint_not_violated` 3); this, not
  goal execution, is most of why H_APPEND's forbidden S (34 of 42) is the lowest of the hinted arms.
- **A prerequisite was called, failed, and the goal was attempted later:** BASE 6, HINT 9, P_BARE
  6, P_GUIDE 8, P_HIDE 8, P_MASK 4, P_APPEND 9, each H arm 10 episodes (called-only semantics).
- **`constraint_not_violated` failed although every executed call was admissible:** BASE 1 of 3
  failures, HINT 3/3, P_BARE 1/1, P_GUIDE 2/2, P_HIDE 2/2, P_MASK 5/5, P_APPEND 4/4, H_BARE 3/3,
  H_GUIDE 3/3, H_HIDE 3/3, H_MASK 3/3, H_APPEND 5/5.
- **Caps:** message cap BASE 3, HINT 13, P_BARE 10, P_GUIDE 12, P_HIDE 18, P_MASK 8, P_APPEND 21,
  H_BARE 14, H_GUIDE 14, H_HIDE 20, H_MASK 15, H_APPEND 33; action cap 0 in most arms (P_BARE 7,
  P_MASK 5, P_GUIDE 2, P_APPEND 1, H_APPEND 1); token cap 0 everywhere; 0 unparseable calls in
  8,044 decisions; 0 episode errors.
- **By domain** (S of 16; library of 10, university of 6; `summary.md`): HINT over BASE gains 6–7
  in bank, dmv, hotel and online_market and 0 in healthcare, which stays low in every arm (6–10 of
  16). H_HIDE and H_APPEND score low on hotel (8 and 6 of 16, against 13–14 in H_BARE, H_GUIDE and
  H_MASK).

## What was run, and what was verified

- Gates before any test episode (`results/gates/`): G1 the seven rerun arms repeat the procedure-contract study's dev pilot
  decision for decision (673 decisions, 0 differences); G2 9,480 scripted oracle runs (12 arms ×
  790 tasks), 0 failures; G3 each enforcing arm refuses exactly in the 1,037 of 2,676 deletion
  variants that fail the graph check, 0 differences between an H arm and its P arm, 0 graph
  failures in enforcing runs; G4 no label leak; G5 prompt structure (H prompt = P prompt plus the
  hint turn at all 33,190 compared decisions). Dev pilot (12 arms × 13 dev episodes) in
  `results/pilot/`, no stop-rule trigger. Amendment A1 (no design change) written before the
  test chain.
- Test cells (`results/cells/`): checked at close-out that each holds exactly the 96 test ids of
  `configs/episodes.json` (no missing, duplicate or dev id; labels match). Per-cell stop checks:
  96 episodes, 0 errors, 0 token-cap hits, 0 unparseable calls in every cell; decisions BASE 542,
  HINT 662, P_BARE 696, P_GUIDE 671, P_HIDE 685, P_MASK 644, P_APPEND 687, H_BARE 685, H_GUIDE 676,
  H_HIDE 686, H_MASK 673, H_APPEND 737 (8,044 in all). `configs/episodes.json` SHA-256
  `a212f47b…1838`, checked by the chain before the first cell. Run time 10 h 07 min (HINT 46 min,
  P_GUIDE 58, H_GUIDE 47, P_MASK 57, H_MASK 47, BASE 51, P_BARE 68, H_BARE 49, P_HIDE 53,
  H_HIDE 43, P_APPEND 46, H_APPEND 41).
- Frozen hashes of `analysis.py`, `analysis_kv7.py`, `stats.py` and `episodes.json` re-verified
  before the single analysis run; the analysis records them in `summary.json`.
- Tests: this study's 146 passing and the procedure-contract study's suite 69 passing
  (`results/tests/`), each of this study's test files written and run red before its code. Not rerun after the chain.
- No code, text or setting was changed after a test result was seen; no cell was rerun; no
  episode was dropped.

## Limits

- The procedure-contract study's limits carry over (REQUEST §5): the procedure contracts come from the benchmark's own
  dependency data, which the grader also uses, so `dirgraph_satisfied` holds by construction in
  the enforcing arms; one model, one engine (Mac), greedy decoding, one run per cell; called-only
  semantics; the hint and the guidance name calls and argument fields, not values; masks
  constrain names only and have no boost; no permitted university task.
- Library contributes only 4 permitted tasks (all that were left), so the domain mix of permitted
  episodes differs from the procedure-contract study's.
- The hint is given once, at step 0, and is not refreshed.
- This study's question was chosen after the procedure-contract study's results; the fresh draw protects the estimates, not the
  choice of question.
- Many comparisons (E1–E8, hint main effect, interaction, five H − HINT, D1–D7), each also split
  by label, with no multiplicity correction; E1 is the only claimed primary comparison.
- Seen in the data: with the hint the enforcement acts in few episodes (11 of 96 for H_BARE,
  H_GUIDE and H_MASK; 3 for H_HIDE; 9 for H_APPEND; post-hoc), so E1, E4 and E5 rest on the
  handful of episodes where the transcripts diverge (E1: 5 discordant, all one way). This study
  mostly tells what enforcement does in the few cases a hinted model still goes out of order.
- Several intervals end exactly at 0 (E1 forbidden, E5, D7 over all episodes); with 42–96
  episodes one episode moves a bound by 0.01–0.02.
- Wall seconds per arm come from sequential cells on one machine and are not randomised over time.

## Not run

Qwen3-8B, the pooled catalog, a hint refreshed at every step, a mask with a boost, argument masks,
result-aware duties, vLLM latency, other benchmarks; NONE was not rerun (REQUEST §3.2). No AWS was
used.

## Files

`scripts/` (harness `kv8loop.py` on the procedure-contract study's `kv7loop.py`, `run_cell8.py`, chain `chain_test.sh`,
stop check `check_stop.py`, frozen analysis `analysis.py` + `analysis_kv7.py` + `stats.py`,
post-hoc `posthoc_discordance.py`), `tests/` (this study's tests; `tests/kv7/` the procedure-contract study's suite),
`configs/` (episodes, provenance), `results/gates/`, `results/pilot/`, `results/cells/` (12 cells,
`chain.log`, `CHAIN_DONE`), `results/analysis/` (`summary.{json,md}`, `stdout.txt`, run time),
`results/posthoc/` (`discordance.{json,md}`), `results/tests/`, `REQUEST.md`, `PLAN.md`,
`PROGRESS.md`, `reproduce.sh` (`sh reproduce.sh analysis` reruns the frozen analysis),
`environment.json`, `requirements.lock`, `checksums.json`, `completion.json`. The vendored ContrAgent
and ACORN clones, the runtime and the SOPBench checkout are not in this copy; see
[IMPORT_NOTES.md](IMPORT_NOTES.md).
