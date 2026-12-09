# P1 running log

Spec: `REQUEST.md`. Plan: `PLAN.md`. Not a git repo: this file replaces commits.
Note for this machine: `cd ..` in zsh opens a picker and hangs; use absolute paths.

## Log

2026-11-16 — The user asked "how do you think about cpu parallel during tool calls" and then
"also do a small experiment or redo the literatures". Both were done: this folder, and
`research_notes/Parallel tool execution 2026/` with the report
`reports/Parallel tool execution 2026.md`.

2026-11-16 — Before `REQUEST.md` was written, a first look at the logs showed that the models
already put several calls in one turn (4B STABLE: 412 calls in 235 turns). That changed the
design from "inject latency into sequential traces" to "classify the batches the models already
write, then bound what a scheduler could add". Everything seen before the pre-registration is
listed in `REQUEST.md` §2.

2026-11-16 — Task 1. Vendor copied from KV5 with rsync (`acorn/` byte-identical by `diff -rq`;
`__pycache__` and `.omc` left out). Runtime links to KV2's venv and SOP-Bench. No HF cache: P1
loads no model.

2026-11-16 — Task 2. `depgraph.py`, `batching.py`, `budget.py`. Ruling: `tests/test_units.py` was
written before the modules but first run after them (15 passed on the first run), so this was
not red-then-green — cost if wrong: a test that cannot fail. Checked by the toy-contract tests,
which exercise ACORN's real `verify_batch` and include negative cases (precedence, count bound,
a call that needs a sibling's result).

2026-11-16 — Task 3. `harness.py`. The only seam is `acorn.agent.iterate`: it is wrapped so the
`Controller` is built in the harness with the arguments `iterate` itself uses (`loop.py:100`),
and a post-execution hook records tool outputs. Ruling: no change to vendored code and no call
into `run_row` internals — cost if wrong: the hooked episode behaves differently from a logged
one; gate G1 tests exactly that on all 840 episodes. `tests/test_harness.py`: 9 passed on the
first run (again not red-first).

2026-11-16 — Task 4. `replay.py`: G1 PASS, 840 of 840 episodes identical to the logs (admissible
tool list at every decision, `ok`, `submitted`, `status`, `model_calls`, `symbolic_steps`,
`blocked`, `blocked_reasons`, `unknown_called`, `audit`, `final_text`), and the replay with
`verify_batch` calls is identical to the plain replay in 840 of 840.

2026-11-16 — Task 5. `oracle.py`: G2 PASS, 0 failing runs in 120 episodes × {SEQ; PAR and PAR-C
in 4 execution orders}.

2026-11-16 — Clarification made before Part D was computed: `REQUEST.md` §6 says "the median
T_seq / T_oracle is ≥ 1.5 in at least 3 of 5 domains" without naming the reference cell. It is
evaluated on each reference cell and counts as met only if both meet it.

2026-11-16 — Deviation from `REQUEST.md` §4 B2: tool outputs are the adapter's `OUTPUT_COLUMNS`
plus the keys each registered tool returns when called once on row 0 of the pack
(`harness.domain_graph`), not keys observed during the replay. Same information, available
before any replay.

2026-11-16 — Bug found in the first analysis and fixed. The reversed replay of some FULLINV
episodes ran out of logged turns; the harness then attributed the divergence to the last
reversed batch and counted earlier non-order-free batches as "same result" (5 in 4B FULLINV, 1
in 8B). Fix: keep the partial turns of an exhausted replay and locate the first differing turn;
a changed tool list is attributed to a reversed turn before it. Tests RED→GREEN:
`test_reversing_a_batch_that_needs_a_siblings_result_diverges_at_that_turn`,
`test_blocked_calls_keep_their_reasons_and_duplicates_are_flagged`. After the fix "not
order-free, same result" is 0 in every cell and those 6 batches are "untested (after a
divergence)". Suite: 26 passed.

2026-11-16 — Post-hoc addition (labelled, not pre-registered), written after B1 was read:
`analysis.posthoc_blocked` splits blocked calls by position, flags a second call to a tool
already called in the same turn that its count bound stops, records whether the name mask
overrode a token in that turn, and measures the share of output characters in blocked calls.
Reason: in STABLE every blocked call sits at position ≥ 2 (76 in 4B, 37 in 8B). Checked by hand
on two turns (aircraft `a_00155`, patient_intake `P100012`): the model's top token was the next
tool's name (`submit`, `register`), the mask replaced it with the only admissible name, and the
result is a copy of the previous call. All 76 copies in 4B STABLE have identical arguments.

2026-11-16 — Task 6–7. `analysis.py`, `README.md`, `completion.json`, `checksums.json`.
`sh reproduce.sh all`: 26 passed, G1 PASS, G2 PASS. Replay about 11 s, oracle 21 s.
`reproduce.sh all` calls `sh ./reproduce.sh <step>`: the `"$0" step` form used in KV5 fails when
the script is started as `sh reproduce.sh`.

2026-11-16 — Amendment A1 (after the folder was closed). The user wrote "8B is done, maybe you
should redo it": KV5's four 8B fast-forward-off cells had finished (KV5 `PROGRESS.md`, 17:54 PST).
Ruling: add them to this folder as an amendment instead of opening a new folder — cost if wrong:
a completed folder's results are overwritten. Guarded by (a) `REQUEST.md` §9 written before the
replay, (b) a copy of the 14-cell outputs in `results/v1_14cells/`, (c) `replay.py --cell` for the
four new cells only; `shasum -c` on the 14 earlier `results/replay/*.jsonl` files: all unchanged.
G1 PASS on the new cells (60 of 60 each, classification pass identical), so 18 of 18 cells and
1,080 of 1,080 episodes. `analysis.py` rerun: Parts A and B of the 14 earlier cells, Part C,
Part D, predictions 1–3 and 5 and the reading rule are equal to the archived `summary.json`.
New cells: same batches as 8B fast-forward-on (48/48, 48/48, 62/62 safe; FULLINV 28/50), same 37
forced duplicates in STABLE (35 of 35 turns with a mask override; 7.3% of output characters),
same guessed inputs (25 of 36 wrong in FULLINV), one more LLM turn per episode (STABLE 4.07 →
5.07) for the same 6.63 calls and 5.03 rounds. 8B FULLINV has 16 more blocked first-position
calls with fast-forward off (82 against 66); not looked into. Tests: 26 passed. README timer
ranges updated to the 18 cells (controller 0.41–0.50 ms; order-free check up to 4.9 ms).
`README.md`, `completion.json`, `checksums.json`, the report and `AGENTS.md` updated.

## Not done

- No concurrent execution was run and no latency was measured; Part D is arithmetic.
- No PDF or deck. Not discussed with the advisor.
- Not started: a per-call mask (advance the admissible set after each call in a turn), which
  result 6 points to. It needs model inference and its own pre-registration.
