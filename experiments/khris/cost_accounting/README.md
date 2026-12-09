# Cost accounting from saved logs

Names that remain in data files and records are explained in [`../README.md`](../README.md).

Log-only analysis, no model run, no GPU. It recomputes three cost figures for the class project
"Runtime Verification Overheads in Tool-Using LLM Agents" from raw logs that four earlier studies
already saved (read only): the [tool-count scaling study](../tool_count_scaling/), the
[native-catalog enforcement study](../native_catalog_enforcement/), the
[procedure-contract study](../procedure_contracts/) and the
[hint-plus-enforcement study](../hint_plus_enforcement/). Pre-registration: `REQUEST.md`
(2026-12-07, with amendment A1 written before any figure). Running log: `PROGRESS.md`. Every
number below comes from `results/tables.md`, `results/*.csv` and `results/summary.json`, written
by one run of `scripts/run_all.py figures` (B = 5000 bootstrap resamples, seed 20261207). Gates:
`results/gates_A1.md`.

**Engine caveat (applies to every time number).** All wall clocks come from the project's own HF
research engine (`engine.py` in the source studies: hand-written fp32 forward pass, eager
attention, Python greedy decode loop, one request at a time), not from a serving engine such as
vLLM. The source READMEs say the same. Shares describe where this engine's time went. They are not
serving latencies.

**Labels used below.** A *cell* is one logged run configuration (model, tool-list policy, catalog,
device). Tool-list policies of the tool-count scaling study: **STEP+M** rebuilds the tool list at
every step with only the tools the contracts allow, plus a decode-time mask on the tool name;
**STABLE** shows the full native tool list at every step, plus the same name mask. Arms of the
enforcement studies: **NONE** no enforcement; **BLOCK** (called **BASE** in the procedure-contract
and hint-plus-enforcement studies) checks the finished call against the goal-only contracts and
refuses it; **STEP** hides a tool while it is not allowed; **APPEND** adds a tool's schema at the
end of the context when it becomes allowed; **HINT** states the owed calls once at the first step,
with no procedure enforcement; **P_BARE**, **P_GUIDE**, **P_HIDE**, **P_MASK**, **P_APPEND**
deliver a per-tool procedure contract as a bare refusal, a refusal that names the owed calls, a
hidden tool, a masked tool name and an appended schema; **H_** in front of a P arm's suffix is the
same arm with the hint added. "Mac" is an Apple M5 Max (PyTorch MPS backend); "L40S" is one NVIDIA
L40S.

## Results

### A. Where the time goes (`results/fig_a_time.csv`)

Four native cells of the tool-count scaling study on the L40S (CUDA fp32, prefix reuse on), share
of episode wall time, 95% bootstrap over 60 episodes:

| cell | decode | prefill | residual | residual per executed call | residual per decision |
|---|---|---|---|---|---|
| 4B STEP+M | 93.2% [92.5, 93.7] | 6.7% [6.1, 7.4] | 0.13% [0.12, 0.15] | 5.3 ms | 6.3 ms |
| 4B STABLE | 95.6% [95.1, 96.0] | 4.3% [3.9, 4.8] | 0.13% [0.11, 0.14] | 5.4 ms | 9.1 ms |
| 8B STEP+M | 90.5% [89.9, 91.1] | 9.4% [8.8, 10.0] | 0.11% [0.10, 0.13] | 4.8 ms | 7.5 ms |
| 8B STABLE | 94.0% [93.5, 94.5] | 5.9% [5.4, 6.4] | 0.11% [0.10, 0.13] | 6.0 ms | 9.8 ms |

(4B and 8B are Qwen3-4B-Instruct-2507 and Qwen3-8B.)

- Decode time dominates. The residual (everything outside the two GPU timers: ACORN's controller and
  monitors, the simulated tools, rendering, tokenization, KV copies, Python) is about 0.1% of wall
  time, about 5–6 ms per executed call. The tool-count scaling study saved no separate timer for
  any part of the residual.
- Prefill share grows with the tool list. 4B STABLE goes from 4.3% (native) to 8.0% (25 tools),
  10.4% (50), 13.0% (100) and 19.8% (200). On the Mac without prefix reuse (that study's MPS
  cells) prefill is 23–34%.
- Native-catalog enforcement study (L40S): decode 82–91% native and 75–79% in the pooled catalog of
  148 tools. The residual is 0.5–1.2% of wall time and 38–102 ms per executed call. This residual is
  larger than in the tool-count scaling study because it also holds the UCSB SOPBench grader, the
  environment and the ContrAgent enforcer, which are built once per episode. In the pooled catalog,
  rendering plus tokenizing the 148-tool prompt (R_gen) is about 115 ms per decision.
- Procedure-contract and hint-plus-enforcement studies (Mac, MPS): decode 71–85%, prefill 14–28%,
  residual 0.66–0.89% of wall time.
- *Descriptive, not pre-registered as a comparison.* The time outside the generate call (R_loop)
  is 0.05–0.07 s per episode in the native-catalog study's NONE arm (no enforcer). It is 0.18–0.22 s
  in the four enforcing arms, still under 1% of an episode.

**Earlier quoted numbers** (from the project's notes of 2026-11-15, written after a first reading
of the same logs):
- "Decode 90–96%, prefill 4–9%, tools + controller + Python 0.1%": **reproduced**
  (90.5–95.6%, 4.3–9.4%, 0.11–0.13%).
- "Under 5 ms per call": **changed**. It holds in 1 of the 4 cells (8B STEP+M, 4.8 ms). The other
  three are 5.3, 5.4 and 6.0 ms per executed call (5.2–6.4 ms per call the model wrote).
- A later informal check of the same logs (its definitions were not recorded) gave "4.5–5.5 ms":
  **changed** to 4.8–6.0 ms. Its definition of an executed call is not known. Mine counts calls the
  model wrote that ACORN ran, plus fast-forward steps (steps ACORN executes itself because its
  contracts fully determine them).
- That informal check's shares (90.5–95.6 / 4.3–9.4 / 0.11–0.13): **reproduced** exactly.

### B. Cost of refused calls (`results/fig_b_refusals.csv`, `results/fig_b_contrasts.csv`)

Share of an arm's generation time (prefill + decode) spent on decisions in which the enforcer or
gate refused the call (primary definition, REQUEST §3). 95% bootstrap over episodes. In the
first column, "procedure" is the [procedure-contract study](../procedure_contracts/), "hint" the
[hint-plus-enforcement study](../hint_plus_enforcement/) and "native catalog" the
[native-catalog enforcement study](../native_catalog_enforcement/) (native = each domain's own
tools, pooled = all seven domains' 148 tools).

| study | arm (decisions per episode) | refused decisions | share of generation time |
|---|---|---|---|
| procedure | BASE (5.7) / HINT (6.7) | 31 / 15 | 5.7% / 3.3% |
| procedure | P_BARE (7.3) / P_GUIDE (7.0) | 111 / 86 | **19.0%** [15.0, 22.9] / **14.0%** [11.5, 16.4] |
| procedure | P_HIDE (7.0) / P_MASK (6.8) / P_APPEND (7.1) | 52 / 7 / 13 | 11.6% / **0.8%** / 2.3% |
| hint | BASE / P_BARE / P_GUIDE / P_HIDE / P_MASK / P_APPEND | 21 / 94 / 70 / 45 / 7 / 13 | 4.7 / 15.2 / 10.5 / 8.2 / 0.4 / 1.6% |
| hint | HINT / H_BARE / H_GUIDE / H_HIDE / H_MASK / H_APPEND | 12 / 24 / 22 / 12 / 10 / 18 | 2.4 / 5.1 / 4.0 / 2.1 / 2.2 / 4.7% |
| native catalog, 4B native | BLOCK / STEP / STABLE / APPEND | 24 / 23 / 18 / 16 | 4.8 / 5.4 / 3.5 / 2.9% |
| native catalog, 8B native | BLOCK / STEP / STABLE / APPEND | 55 / 76 / 43 / 34 | 13.3 / 16.3 / 8.8 / 9.5% |
| native catalog, 4B pooled | BLOCK / STEP / STABLE / APPEND | 25 / 37 / 16 / 20 | 5.9 / 8.4 / 3.2 / 3.9% |

In the native-catalog study, STABLE keeps the goal tool listed and masks its name while a
prerequisite is missing; STEP hides it.

The shares of output tokens are close to the shares of time (CSV). The shares of computed prompt
tokens differ more, because refusals often come late in an episode, where most of the prompt is
reused.

Paired contrasts (blocking arm minus mask or hide arm, percentage points of generation time;
pairs = the same tasks):
- **Blocking minus mask: positive and excluding 0 in every pair.** Procedure study: P_BARE − P_MASK
  +18.2 [+14.2, +22.2], P_GUIDE − P_MASK +13.2 [+10.5, +15.7]. Hint study without the hint: +14.8
  and +10.1. Hint study with the hint: +2.8 [+0.7, +5.8] and +1.8 [+0.7, +3.2]. Native catalog
  BLOCK − STABLE: +1.3 (4B native), +4.5 (8B native), +2.7 (4B pooled).
- **Blocking minus hide is mixed.** A bare refusal costs more than hiding (P_BARE − P_HIDE +7.4 in
  the procedure study and +7.0 in the hint study). Guidance does not differ claimably from hiding
  (+2.4 in both). Neither hinted pair excludes 0. In the native-catalog study the hide arm (STEP)
  spends more than BLOCK: −0.6 (4B native, not claimable), −3.0 (8B), −2.5 (4B pooled), because
  STEP's hidden goal is still written and then refused.
- The hint cuts the refused share of the bare, guided and hide arms (hint study: 15.2 → 5.1,
  10.5 → 4.0, 8.2 → 2.1%). It raises it for the mask and append arms (0.4 → 2.2, 1.6 → 4.7%).

Read with the scope rule: **only the refused decision itself is counted**. The later turns a
refusal causes (re-planning, the owed calls) are not attributed to it, so the decisions per
episode column matters. A small share in the mask arms does not mean the mask is free:
- The mask rewrote a tool name in 181 decisions (procedure study, P_MASK) and 121 (hint study,
  P_MASK).
- Those arms complete fewer goals (see those studies' READMEs).

**Earlier quoted numbers** (the informal check above, definition unknown): **13 of 17
reproduced** at 0.1 percentage points, plus the hint study's hinted range "2.1–5.1" (mine
2.12–5.05). Four changed:
- Procedure study P_HIDE 11.5 → 11.55 (rounding boundary).
- Native catalog 8B BLOCK 13.2 → 13.25 and STEP 16.2 → 16.26 (within 0.06 points).
- Hint study P_HIDE 8.4 → 8.15. The earlier 8.4 matches my secondary definition (8.42), which also
  counts 2 calls to invented tool names. The earlier check apparently counted every refused call in
  that arm.

### C. Output tokens fixed by the grammar (`results/fig_c_tokens.csv`)

Each model turn of the tool-count scaling study is re-tokenized with the cell's tokenizer, and
every output token is assigned to the character categories it covers (fractional; a majority-vote
version is in the CSV). The 8B rows use the local Qwen3-4B tokenizer (amendment A1). Evidence for
that, `results/tok8b_roundtrip.json`: all 498 logged 8B prompts (1,290,567 tokens) decode with the
4B tokenizer and re-encode to identical ids.

| cell (native, L40S) | wrapper + JSON | tool name | arg keys | arg values | free text | malformed | end of turn | **S1** wrapper + keys | **S2** wrapper + names + keys |
|---|---|---|---|---|---|---|---|---|---|
| 4B STEP+M | 20.6% | 3.8 | 19.5 | 30.0 | 16.4 | 8.6 | 1.0 | 40.1 | 43.9 |
| 4B STABLE | 26.5 | 4.7 | 25.4 | 37.6 | 1.6 | 3.5 | 0.7 | 51.9 | 56.6 |
| 8B STEP+M (4B tokenizer) | 27.0 | 5.0 | 25.7 | 38.7 | 0.0 | 2.6 | 1.0 | 52.7 | 57.7 |
| 8B STABLE (4B tokenizer) | 26.8 | 5.0 | 25.5 | 37.0 | 0.8 | 4.1 | 0.7 | 52.3 | 57.3 |

- **"40–58% of output tokens are scaffold, tool names and argument keys" (project notes,
  2026-11-15): not reproduced under either sum.**
  - S2 (scaffold + names + keys, the quote's wording) is 43.9–57.7%. The upper end matches. The
    lower end is 4 points higher, because 4B STEP+M writes 16% free text and 9% malformed calls.
  - S1 (scaffold + keys) is 40.1–52.7%. The lower end matches. The upper end is 5 points lower.
  - The majority-vote version moves each sum by +0.5–0.7 points and does not change this.
- Argument values are 30–39% of output tokens in the four cells. Tool names are only 4–5%.
- All 4B cells of the tool-count scaling study (12 more, CUDA and MPS): S2 40–57%.
- These are tokens a schema-aware grammar *could* fix. In the tool-count scaling study the only
  decode-time constraint was the tool-name mask.
- Re-tokenization equals the logged count exactly in 9 of 16 cells, including both 8B cells. In
  masked STABLE cells, up to 9.4% of decisions differ (the mask can force a non-canonical token
  split). That is at most 0.22% of tokens, under the pre-registered 10% decision threshold (G4).

## Definitions (short; full text in REQUEST.md)

- **Figure A:**
  - Shares are ratios of sums over a cell's episodes. Residual = episode wall − Σ prefill − Σ decode.
  - The native-catalog, procedure-contract and hint-plus-enforcement studies split the residual
    with their per-decision `wall` timer: R_gen covers rendering, tokenization, KV copies and
    detokenization; R_loop covers everything outside generate (the enforcer, the monitor, tools,
    the grader, Python).
  - The tool-count scaling study has no timer inside the residual. The name mask's CPU work sits
    inside `t_decode`.
  - Executed calls: in the tool-count scaling study, calls ACORN ran plus fast-forward steps; in
    the other three studies, decisions with outcome `executed`.
- **Figure B:**
  - A decision counts as refused (primary) if the outcome is `blocked` or `refused_procedure`, or
    `refused_unlisted` for a real tool of the domain that the arm withheld.
  - The secondary definition adds invented names and other-domain tools.
  - Mask rewrites are counted separately, never as refusals.
  - Contrasts are paired by task. Which arm is "the blocking arm" was set in REQUEST: both P_BARE
    and P_GUIDE (and their hinted versions); in the native-catalog study, BLOCK against STABLE
    (mask) and STEP (hide).
- **Figure C:** the characters are labelled by the tool-count scaling study's own call parser.
  Keys include their quotes and colon. The name's quotes count as wrapper. Whitespace between calls
  is wrapper. End of turn is its own category, in the denominator but in neither sum.

## Gates

- First run (`results/gates.{json,md}`, kept unchanged): G1 280 of 284, G2 126 of 126, G3 pass.
  It stopped before any figure.
- Diagnosis (`results/gates_diagnosis.md`): all four failures sit in hand-written README numbers,
  not in the readers.
- Amendment A1 (REQUEST.md):
  - Procedure-contract and hint-plus-enforcement references come from their `summary.json`, with
    the same tolerance.
  - The native-catalog study's range is checked for 4B only.
  - The tool-count scaling study's "82–86" is checked over far and near cells.
  - Definitions and the stop rule are unchanged.
- **Under A1 (`results/gates_A1.{json,md}`): G1 284 of 284, G2 126 of 126 (episodes and decisions
  per cell), G3 pass** (140 source files match their `checksums.json`; the procedure-contract
  study's README has no entry).
- G4 (re-tokenization) passes in all 16 Figure C cells.
- Tests: 42 passed (`results/tests/`, red run first).

## Limits

- **Engine:** see the caveat at the top. The procedure-contract and hint-plus-enforcement cells ran
  one after another on one Mac, so their wall times carry run-order and machine-state effects (see
  the hint-plus-enforcement README).
- **Residuals have no internal timers.** "Residual" mixes contract checking with tools, rendering,
  KV copies and (in the enforcement studies) grading. It is an upper bound on verification
  overhead, not a measurement of it. The [parallel tool call study](../parallel_tool_calls/)
  measured ACORN's controller alone at 0.41–0.50 ms per call (Mac).
- **Figure B counts only the refused decision**, not the turns it causes.
- **Figure C's 8B rows use the 4B tokenizer.** This is backed by the round trip of all 498 logged
  8B prompts, but the 8B tokenizer itself was not loaded.
- **Small errors in earlier READMEs** (findings; those READMEs are not edited):
  1. Procedure-contract README, cost table, NONE computed prompt tokens per episode: "5,606". The
     analysis value is 5,605.45 (double rounding via 5,605.5).
  2. Hint-plus-enforcement README, cost table, H_GUIDE computed prompt tokens per episode:
     "5,853". The analysis value is 5,852.46.
  3. Native-catalog README, Cost: "computed prompt tokens 5.5k–5.6k in NONE, BLOCK, STABLE and
     APPEND" holds for 4B only. 8B is 5,695–5,847 (that study's own `summary.md`).
  4. Tool-count scaling README, latency section: "82–86 [output tokens per decision] at 25–50"
     covers the far and near cells (82.4, 85.3, 82.5, 86.2), not the far cells alone. ("far" cells
     add tools from other domains, "near" cells add tools that resemble the real ones.)
- The quoted project-notes statements "under 5 ms per call" (Figure A) and "40–58%" (Figure C) do
  not hold as written; see above.

## Layout

- `scripts/`: readers.py, stats.py, fig_a.py, fig_b.py, fig_c.py, gates.py, run_all.py,
  tok8b_roundtrip.py
- `tests/`: pytest plus fixtures
- `results/`:
  - `tables.md`
  - `fig_a_time.csv`, `fig_b_refusals.csv`, `fig_b_contrasts.csv`, `fig_c_tokens.csv`
  - `comparisons.csv`, `fig_b_native_tools.json`, `summary.json`
  - `gates*.{json,md}`, `gates_diagnosis.md`, `tok8b_roundtrip.json`
- `reproduce.sh`: `test`, `tok8b`, `gates` (A1), `figures`, `all`. Running `all` took a few minutes
  on the Mac. It reads the source studies' raw logs from sibling folders under their original workspace names
  (`scripts/common.py`) and expects
  the original `.runtime` environment (a Python venv and a copy of the Qwen3-4B tokenizer pinned at
  `cdbee75f`), neither of which is in this copy; `IMPORT_NOTES.md` says what a rerun needs.
