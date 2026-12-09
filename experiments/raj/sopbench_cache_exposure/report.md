# Cache-preserving tool exposure on official Amazon SOP-Bench

Completed **180 primary episodes** on **30 official Customer Service tasks**, with
three strategies and two repetitions, plus **30 separate cache-disabled control
episodes** on ten matched tasks. Nine official-task pilot episodes are excluded.
The model is the existing local Qwen3-4B-Instruct-2507 Q4_K_M on an RTX 4070 SUPER.
Every condition uses the complete native ACORN Customer Service contract library
and GraphFlow, in mask-only mode with no symbolic fast-forwarding.

`cumulative_tools` increases all-task wall time despite its cache behavior.
`fixed_append_hint` increases all-task wall time despite its cache behavior.
Among arms tied for the highest observed correct-completed-compliant rate,
`dynamic_mask` has the lowest mean wall time. This is a descriptive effectiveness
and latency tradeoff, not a universal winner. Cache savings, generation work,
unsuccessful workflows and official outcome accuracy are separated below.

## Domain selection and official provenance

Customer Service was selected after inspecting both it and Dangerous Goods.
Its 156 labeled development tasks span authentication, session/ticket creation,
account eligibility, suspension, service outages, diagnostics, troubleshooting,
and escalation. Tools require booleans, session tokens, ticket IDs, service
parameters and arrays of root causes. Returned evidence changes native
admissibility across several steps and can terminate different branches.
Dangerous Goods has four severity tools and a format/classification gate, a
simpler exposure pattern. KYB was avoided as requested.

The source is the [official SOP-Bench repository](https://github.com/amazon-science/SOP-Bench),
commit `f6d43858b94cf439854038101bce0eecd3e16eae`. The available official checkout was
copied locally. Customer Service's data, tool functions, schemas, SOP and metadata
were verified byte-for-byte against that Git commit, not merely against a local
manifest. `official_source_verification.json` retains their hashes. No benchmark
task, label, replacement result or customer issue was generated.

The official loader supplies exactly the four metadata input fields; the official
agent's `key: value` formatting is reused and the SOP becomes the common system
instruction. The official metadata grades **only `final_resolution_status`**.
Its published `OutputParser.parse_decision()` and `compare_decisions()` are used,
matching the official evaluator's scalar-output path. The adapter's additional
ten-field strict check is recorded separately and never substituted for official
success.

## Prespecified sample and fair controls

Before pilot inference, all 156 official row indices were ranked by SHA-256 of
`20261110|customer_service|<row_index>|<account_id>`; the lowest 30 were selected.
No labels, successful trajectories, costs or tool errors filtered the primary
set. Its branches are {'resolved': 6, 'authentication_failed': 4, 'invalid_id': 2, 'outage': 6, 'ineligible': 6, 'escalated': 6}. Official row IDs, account IDs and complete
selection rules are saved in `results/selection.json`.

The three distinct pilot tasks are outside primary and were chosen by the lowest
account ID for each of RESOLVED, PENDING_ACTION and ESCALATED. This label
stratification is confined to integration checks. Every strategy completed at
least one officially correct, completed and compliant pilot workflow; each had
1
such pilot outcome(s). Failures in the remaining pilot branches were preserved.

Primary task order is shuffled per repetition with a fixed seed. All six strategy
permutations occur ten times over 60 matched blocks; each strategy appears in
each position 20 times. The control uses the first ten hash-ranked primary tasks,
with one repetition and position counts 4/3/3. Every selected unsuccessful or
difficult task remains in the main results. Two repetitions were prioritized over
an optional third to finish the full matched study and cache-disabled control.

## Reused implementation and native verification

The previous experiment's exposure class is copied, with only an instance
parameter replacing its refund-specific procedure constant. Its implementations
of dynamic masking, cumulative full schemas and fixed schemas with append-only
permission messages are retained. The copied inference instrumentation preserves
exact JSON serialization, HTTP timings, slot erasure, server cache counters,
template rendering, tokenization and common-prefix diagnostics. Saved original
sources and minimal diffs make this reuse reviewable.

The complete Customer Service library, predicates, 16-step limit, submit schema
and GraphFlow are copied unchanged from ACORN. All ten domain tools execute the
published `ServiceAccountManager` functions with the exact generated arguments.
The original adapter's eleventh tool, `submit_result`, merely captures the model's
answer; no deterministic answer binder executes. The original adapter's column
lookup tools are replaced by actual official functions, not used as substitutes.

Official tool results contain keys such as `account status`; existing native
contract extractors expect `account_status`. A common, explicit projection maps
returned keys and nested-object representations only for contract callbacks.
The model receives original official outputs, unchanged, inside the native
result envelope. The projection uses returned values and validated call arguments,
never gold outputs or row labels. Both views are logged. This is interface glue
needed to use the existing library with real official functions; no contract is
removed, weakened or replaced.

Native workflow-stage checks and native concrete-call contract validation precede
execution in every arm. Schemas are validated without argument coercion, and
official functions apply semantic argument checks. Malformed tool-call JSON is
rejected before the inherited native adapter can substitute an empty object.
Failures do not trigger hidden retries, argument repairs or contract changes.
Original at-most-once behavior includes failed committed invocations. Completion
nudges, error feedback, history handling and termination are common to all arms.
Historical exposure never authorizes an action.

`fixed_append_hint` appends trusted system-role statuses only when the currently
admissible set changes, including initialization. Only the latest is authoritative.
The native flow's persistent history receives them; none is rewritten. The pinned
Qwen template renders these as explicit system turns, verified in the audit.
Native GraphFlow still limits candidate actions, and the controller still verifies
every actual call. Admissible-set-change counts refer to consecutive model-visible
sets; contract fact transitions are separately preserved after each commit.

## Inference/cache validation and timing

The pinned llama.cpp commit is `19ff817fb25e9a1b838b1d7f9f4325f7bf9779c4`; GGUF SHA-256 is
`3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`. Model bytes were rehashed before measurement. Sampling:
temperature 0, seed 20261027, top-p 1, top-k 0, min-p 0, maximum output 768 tokens,
context 16384, six inference/batch threads, full GPU offload and one slot.
The larger common context/output budget accommodates actual SOPs, schemas and
argument-rich responses. No paid API or AWS model client is used.

All inference is sequential in slot 0. The slot is erased before every episode,
outside its timer, while exact-prefix KV is retained between its requests.
`--cache-reuse 0`, `n_cache_reuse=0`, `--cache-ram 0` and
`--no-cache-idle-slots` disable non-prefix shifting and additional cache paths.
Cold, repeated, extended-prefix and reset probes validate both cache modes.
Every first request is cold; every cache-disabled request has zero reuse.
The server was warmed by probes, all nine pilot episodes and an excluded warmup
before primary measurement. The cache-off control has its own excluded warmup.

The full audit validates 1342 primary requests, 180 resets,
fixed-schema identity, monotonic cumulative arrays, append-only history, current
statuses, token-accounting identities, independent stage reconstruction and
native/Python trace compliance. Automated tests: **11 passed in 0.45s**. Native library
verification reports OK with joint satisfiability marked unknown; this is not a
proof that every attempted trajectory can complete. Preservation checks found
914 prior files unchanged.

Wall time includes session/controller/registry creation, official tool-manager
setup, routing, HTTP inference, actual tools and native finalization. It excludes
slot erasure, independent audit, diagnostic calls and disk writes. `prompt_ms`
and `predicted_ms` come from llama.cpp; remaining wall time is a residual, not a
direct profile. Full request/response JSON and tokenized rendered prompts are
stored. `schema_tokens` counts the exact compact native tool-array JSON, excluding
template wrappers. Logical input equals `prompt_n + cache_n` on every request;
it must not be confused with fresh prefill.

## Estimation and outcomes

Two repetitions are averaged within each task before paired differences and
10,000 task-bootstrap resamples produce descriptive 95% percentile intervals.
Repeated measurements are not independent tasks. These 30 fixed tasks do not
constitute a random sample of all production workflows. No p-values or claims
of broad superiority are based on these intervals.

Official label correctness, successful submission, trace compliance and their
intersection are separate. Trace compliance uses an independent Python oracle
over raw official results and committed call counts, independent stage replay,
and a separate native observe-mode replay of the complete library. It can pass
an incomplete workflow because the library largely imposes conditional safety
and at-most-once constraints rather than unconditional completion. The main
effectiveness measure beyond official scoring is **correct + completed + compliant**.

## All-task primary measurements

Means per episode, 60 episodes per strategy (30 tasks × two repetitions):

| Strategy | Wall s | Logical input | Fresh prefill | Reused KV | Reuse | Calls | Official success | Correct, completed, compliant | Trace compliance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `dynamic_mask` | 5.085 | 13322 | 5275 | 8047 | 60.4% | 6.27 | 26/60 | 26/60 | 60/60 |
| `cumulative_tools` | 8.127 | 25190 | 5368 | 19822 | 78.7% | 8.53 | 24/60 | 22/60 | 60/60 |
| `fixed_append_hint` | 6.971 | 31978 | 4285 | 27693 | 86.6% | 7.57 | 30/60 | 22/60 | 60/60 |

## Outcome-selected comparisons

The common completed-success subset contains 6 tasks successful,
submitted and compliant in every strategy and repetition:
`101`, `14`, `3`, `69`, `82`, `85`.
The common official-success subset contains 10 tasks:
`101`, `14`, `141`, `143`, `150`, `3`, `65`, `69`, `82`, `85`.

Common correct-completed-compliant tasks:

| Strategy | Wall s | Logical input | Fresh prefill | Reused KV | Reuse | Calls | Official success | Correct, completed, compliant | Trace compliance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `dynamic_mask` | 6.157 | 14375 | 5756 | 8620 | 60.0% | 6.67 | 12/12 | 12/12 | 12/12 |
| `cumulative_tools` | 8.897 | 26532 | 6074 | 20458 | 77.1% | 8.50 | 12/12 | 12/12 | 12/12 |
| `fixed_append_hint` | 5.534 | 27789 | 4311 | 23478 | 84.5% | 6.67 | 12/12 | 12/12 | 12/12 |

Common official-success tasks (may include incomplete workflows):

| Strategy | Wall s | Logical input | Fresh prefill | Reused KV | Reuse | Calls | Official success | Correct, completed, compliant | Trace compliance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `dynamic_mask` | 4.900 | 10883 | 4387 | 6495 | 59.7% | 5.20 | 20/20 | 20/20 | 20/20 |
| `cumulative_tools` | 8.715 | 22970 | 4644 | 18326 | 79.8% | 8.00 | 20/20 | 18/20 | 20/20 |
| `fixed_append_hint` | 7.888 | 30283 | 4206 | 26077 | 86.1% | 7.20 | 20/20 | 12/20 | 20/20 |

Both are **outcome-selected**. Conditioning on success excludes difficult tasks
where methods differ, may favor particular trajectories, and cannot estimate
unconditional deployment efficiency or establish equal effectiveness. The
all-task table remains the main comparison.

## Paired differences and mechanism

Left minus right; negative latency/prefill differences favor the left. Brackets
are descriptive 95% paired task-bootstrap intervals.

| Comparison | Wall s | Fresh tokens | Prefill ms | Generation ms | LLM calls |
|---|---:|---:|---:|---:|---:|
| `cumulative_tools` − `dynamic_mask` | +3.041 [+1.981, +4.214] | +93.6 [-102.0, +257.8] | +71.5 [+41.3, +98.8] | +2932.7 [+1894.6, +4088.0] | +2.27 [+1.67, +2.93] |
| `fixed_append_hint` − `dynamic_mask` | +1.886 [+0.455, +3.566] | -989.6 [-1520.4, -428.1] | -66.3 [-131.4, +4.3] | +1902.9 [+514.3, +3538.8] | +1.30 [+0.50, +2.23] |
| `fixed_append_hint` − `cumulative_tools` | -1.155 [-2.753, +0.419] | -1083.2 [-1683.1, -479.9] | -137.7 [-218.6, -56.2] | -1029.7 [-2593.3, +515.8] | -0.97 [-1.50, -0.43] |

Common-completed paired wall differences (seconds; still outcome-selected):

- `cumulative_tools` − `dynamic_mask`: +2.740 [+0.541, +5.135] s.
- `fixed_append_hint` − `dynamic_mask`: -0.623 [-0.908, -0.274] s.
- `fixed_append_hint` − `cumulative_tools`: -3.363 [-5.793, -1.065] s.


Timing and context means per episode:

| Strategy | Prefill ms | Generation ms | Other ms | Output tokens | Hint logical overhead | Final-context hint overhead |
|---|---:|---:|---:|---:|---:|---:|
| `dynamic_mask` | 664.3 | 4356.3 | 64.7 | 531.2 | 0.0 | 0.0 |
| `cumulative_tools` | 735.7 | 7289.0 | 101.9 | 850.0 | 0.0 | 0.0 |
| `fixed_append_hint` | 598.0 | 6259.3 | 114.2 | 703.3 | 1281.1 | 236.8 |

Hint overhead uses identical generated history and fixed schemas with statuses
and their constant system explanation removed. Larger logical context can coexist
with less fresh prefill. Component differences are an additive measurement
decomposition, not a counterfactual that holds model generations fixed.

| Strategy | Prohibited proposals | Blocked | Executed prohibited | Execution argument errors | All-proposal schema errors | Incomplete |
|---|---:|---:|---:|---:|---:|---:|
| `dynamic_mask` | 0 | 0 | 0 | 12 | 0 | 12 |
| `cumulative_tools` | 86 | 86 | 0 | 10 | 0 | 16 |
| `fixed_append_hint` | 54 | 54 | 0 | 10 | 0 | 24 |

Prohibited shares of generated tool proposals: `dynamic_mask`: 0.0% (0/372), `cumulative_tools`: 19.0% (86/452), `fixed_append_hint`: 13.1% (54/412).

Cross-account argument proposals (not automatically blocked by the unchanged
entity-agnostic library): `dynamic_mask`: 4, `cumulative_tools`: 6, `fixed_append_hint`: 8.

Argument schema errors are audited on all proposals, including blocked calls,
using the complete published schemas. Execution-time errors also include the
official functions’ semantic checks (wrong tokens, root causes or boolean values).
Malformed JSON and cross-account IDs are separately retained. Previously exposed
but currently inadmissible counts quantify the opportunity for invalid proposals;
the actual native gate decides each concrete call at execution time.

Cost charging failures to completed successes:

| Strategy | Total wall / correct-completed-compliant episode | Total fresh / correct-completed-compliant episode |
|---|---:|---:|
| `dynamic_mask` | 11.74 s | 12173 |
| `cumulative_tools` | 22.16 s | 14641 |
| `fixed_append_hint` | 19.01 s | 11687 |

This ratio charges unsuccessful work rather than treating fast failure as
productive completion. It is descriptive and unstable with few successful tasks.

Completion sensitivity to the adapter’s capture requirement:

| Strategy | Official correct with terminal tool evidence and clean trace | Native correct + captured + compliant |
|---|---:|---:|
| `dynamic_mask` | 26/60 | 26/60 |
| `cumulative_tools` | 24/60 | 22/60 |
| `fixed_append_hint` | 30/60 | 22/60 |

The first column requires official correctness and a terminal SOP branch
determined by actual raw official tool evidence, without requiring the adapter’s
`submit_result` capture action. The second is stricter native-flow completion.
An officially correct final text may satisfy the first while omitting capture.
That must not be interpreted as wrong official output or proof that all official
tool work was unfinished. Terminal-evidence scoring still does not validate every
final RSD field or task-entity argument. The additional common terminal-evidence
subset and paired estimates are exported.

## Branching and tool exposure

| Branch | Tasks | Strategy | Wall s | Fresh | Set changes | Exposed / admissible | Correct + completed + compliant |
|---|---:|---|---:|---:|---:|---:|---:|
| authentication_failed | 4 | `dynamic_mask` | 2.482 | 2535 | 2.0 | 1.0 / 1.0 | 8/8 |
| authentication_failed | 4 | `cumulative_tools` | 8.278 | 2740 | 2.0 | 2.5 / 1.0 | 6/8 |
| authentication_failed | 4 | `fixed_append_hint` | 11.514 | 4116 | 2.0 | 11.0 / 1.0 | 2/8 |
| escalated | 6 | `dynamic_mask` | 4.792 | 7025 | 7.0 | 1.2 / 1.2 | 0/12 |
| escalated | 6 | `cumulative_tools` | 7.889 | 7463 | 7.0 | 6.2 / 1.2 | 0/12 |
| escalated | 6 | `fixed_append_hint` | 7.640 | 4537 | 7.0 | 11.0 / 1.2 | 0/12 |
| ineligible | 6 | `dynamic_mask` | 5.231 | 5141 | 5.3 | 1.4 / 1.4 | 2/12 |
| ineligible | 6 | `cumulative_tools` | 7.141 | 4357 | 5.3 | 4.8 / 1.4 | 2/12 |
| ineligible | 6 | `fixed_append_hint` | 5.278 | 4172 | 5.3 | 11.0 / 1.4 | 2/12 |
| invalid_id | 2 | `dynamic_mask` | 3.562 | 2135 | 1.0 | 1.0 / 1.0 | 4/4 |
| invalid_id | 2 | `cumulative_tools` | 6.723 | 2199 | 1.0 | 1.8 / 1.0 | 4/4 |
| invalid_id | 2 | `fixed_append_hint` | 6.964 | 3914 | 1.0 | 11.0 / 1.0 | 0/4 |
| outage | 6 | `dynamic_mask` | 5.453 | 4812 | 5.0 | 1.3 / 1.3 | 0/12 |
| outage | 6 | `cumulative_tools` | 6.792 | 5025 | 5.0 | 5.1 / 1.3 | 0/12 |
| outage | 6 | `fixed_append_hint` | 5.155 | 4189 | 5.0 | 11.0 / 1.3 | 8/12 |
| resolved | 6 | `dynamic_mask` | 7.108 | 6995 | 7.0 | 1.2 / 1.2 | 12/12 |
| resolved | 6 | `cumulative_tools` | 11.051 | 7438 | 7.0 | 6.4 / 1.2 | 10/12 |
| resolved | 6 | `fixed_append_hint` | 6.787 | 4480 | 7.0 | 11.0 / 1.2 | 10/12 |

`task_paired_features.csv` links each task’s dynamic-mask set changes, schema
volume, call count and branch to matched latency/token/correctness differences.
Branches have different workflow lengths, making separate descriptive summaries
useful. Schema size and set changes are endogenous to the executed trajectory;
this domain has one complete registry (ten official tools plus capture), so the
study does not independently randomize registry size or identify its causal effect.

## Concrete prompt/cache trace

The example is official task `85` / `PQR-01234`,
chosen after measurement for multiple set changes among common completed successes
(or all tasks if that subset is empty). It is illustrative and outcome-selected.
Every exact schema, message, rendered prompt, token ID, native verdict, model
proposal and tool result is in `results/prompt_comparison.json`.

| Strategy | Request | Exposed tools | Currently admissible | Logical | Fresh | Reused | Input LCP | Behavior |
|---|---:|---|---|---:|---:|---:|---:|---|
| `dynamic_mask` | 1 | validateAccount | validateAccount | 1766 | 1766 | 0 | 0 | validateAccount |
| `dynamic_mask` | 2 | getAuthenticationDetails | getAuthenticationDetails | 1841 | 320 | 1521 | 1521 | getAuthenticationDetails |
| `dynamic_mask` | 3 | createSessionAndOpenTicket | createSessionAndOpenTicket | 1976 | 455 | 1521 | 1521 | createSessionAndOpenTicket |
| `dynamic_mask` | 4 | checkAccountStatus, checkPaymentStatus, checkAccountSuspensionStatus | checkAccountStatus, checkPaymentStatus, checkAccountSuspensionStatus | 2364 | 843 | 1521 | 1521 | checkAccountStatus |
| `dynamic_mask` | 5 | checkServiceAreaOutage | checkServiceAreaOutage | 2151 | 629 | 1522 | 1522 | checkServiceAreaOutage |
| `dynamic_mask` | 6 | performTechnicalDiagnostics | performTechnicalDiagnostics | 2347 | 826 | 1521 | 1521 | performTechnicalDiagnostics |
| `dynamic_mask` | 7 | executeTroubleshooting | executeTroubleshooting | 2517 | 996 | 1521 | 1521 | executeTroubleshooting |
| `dynamic_mask` | 8 | submit_result | submit_result | 2682 | 1161 | 1521 | 1521 | submit_result |
| `cumulative_tools` | 1 | validateAccount | validateAccount | 1766 | 1766 | 0 | 0 | validateAccount |
| `cumulative_tools` | 2 | validateAccount, getAuthenticationDetails | getAuthenticationDetails | 2008 | 333 | 1675 | 1675 | getAuthenticationDetails |
| `cumulative_tools` | 3 | validateAccount, getAuthenticationDetails, createSessionAndOpenTicket | createSessionAndOpenTicket | 2314 | 468 | 1846 | 1846 | createSessionAndOpenTicket |
| `cumulative_tools` | 4 | validateAccount, getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, checkPaymentStatus, checkAccountSuspensionStatus | checkAccountStatus, checkPaymentStatus, checkAccountSuspensionStatus | 2905 | 856 | 2049 | 2049 | checkAccountStatus |
| `cumulative_tools` | 5 | validateAccount, getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, checkPaymentStatus, checkAccountSuspensionStatus, checkServiceAreaOutage | checkServiceAreaOutage | 3171 | 643 | 2528 | 2528 | checkAccountSuspensionStatus (includes blocked proposal) |
| `cumulative_tools` | 6 | validateAccount, getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, checkPaymentStatus, checkAccountSuspensionStatus, checkServiceAreaOutage | checkServiceAreaOutage | 3262 | 34 | 3228 | 3171 | checkServiceAreaOutage |
| `cumulative_tools` | 7 | validateAccount, getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, checkPaymentStatus, checkAccountSuspensionStatus, checkServiceAreaOutage, performTechnicalDiagnostics | performTechnicalDiagnostics | 3636 | 930 | 2706 | 2706 | performTechnicalDiagnostics |
| `cumulative_tools` | 8 | validateAccount, getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, checkPaymentStatus, checkAccountSuspensionStatus, checkServiceAreaOutage, performTechnicalDiagnostics, executeTroubleshooting | executeTroubleshooting | 4055 | 1100 | 2955 | 2955 | executeTroubleshooting |
| `cumulative_tools` | 9 | validateAccount, getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, checkPaymentStatus, checkAccountSuspensionStatus, checkServiceAreaOutage, performTechnicalDiagnostics, executeTroubleshooting, submit_result | submit_result | 4445 | 1265 | 3180 | 3180 | text response |
| `cumulative_tools` | 10 | validateAccount, getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, checkPaymentStatus, checkAccountSuspensionStatus, checkServiceAreaOutage, performTechnicalDiagnostics, executeTroubleshooting, submit_result | submit_result | 4770 | 34 | 4736 | 4445 | text response |
| `cumulative_tools` | 11 | validateAccount, getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, checkPaymentStatus, checkAccountSuspensionStatus, checkServiceAreaOutage, performTechnicalDiagnostics, executeTroubleshooting, submit_result | submit_result | 5138 | 34 | 5104 | 4770 | submit_result |
| `fixed_append_hint` | 1 | getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, performTechnicalDiagnostics, validateAccount, checkServiceAreaOutage, executeTroubleshooting, checkPaymentStatus, createEscalation, checkAccountSuspensionStatus, submit_result | validateAccount | 3747 | 3747 | 0 | 0 | validateAccount |
| `fixed_append_hint` | 2 | getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, performTechnicalDiagnostics, validateAccount, checkServiceAreaOutage, executeTroubleshooting, checkPaymentStatus, createEscalation, checkAccountSuspensionStatus, submit_result | getAuthenticationDetails | 3846 | 72 | 3774 | 3747 | getAuthenticationDetails |
| `fixed_append_hint` | 3 | getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, performTechnicalDiagnostics, validateAccount, checkServiceAreaOutage, executeTroubleshooting, checkPaymentStatus, createEscalation, checkAccountSuspensionStatus, submit_result | createSessionAndOpenTicket | 3979 | 97 | 3882 | 3846 | createSessionAndOpenTicket |
| `fixed_append_hint` | 4 | getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, performTechnicalDiagnostics, validateAccount, checkServiceAreaOutage, executeTroubleshooting, checkPaymentStatus, createEscalation, checkAccountSuspensionStatus, submit_result | checkAccountStatus, checkPaymentStatus, checkAccountSuspensionStatus | 4129 | 106 | 4023 | 3979 | checkAccountStatus |
| `fixed_append_hint` | 5 | getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, performTechnicalDiagnostics, validateAccount, checkServiceAreaOutage, executeTroubleshooting, checkPaymentStatus, createEscalation, checkAccountSuspensionStatus, submit_result | checkServiceAreaOutage | 4247 | 63 | 4184 | 4129 | checkServiceAreaOutage |
| `fixed_append_hint` | 6 | getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, performTechnicalDiagnostics, validateAccount, checkServiceAreaOutage, executeTroubleshooting, checkPaymentStatus, createEscalation, checkAccountSuspensionStatus, submit_result | performTechnicalDiagnostics | 4401 | 83 | 4318 | 4247 | performTechnicalDiagnostics |
| `fixed_append_hint` | 7 | getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, performTechnicalDiagnostics, validateAccount, checkServiceAreaOutage, executeTroubleshooting, checkPaymentStatus, createEscalation, checkAccountSuspensionStatus, submit_result | executeTroubleshooting | 4624 | 148 | 4476 | 4401 | executeTroubleshooting |
| `fixed_append_hint` | 8 | getAuthenticationDetails, createSessionAndOpenTicket, checkAccountStatus, performTechnicalDiagnostics, validateAccount, checkServiceAreaOutage, executeTroubleshooting, checkPaymentStatus, createEscalation, checkAccountSuspensionStatus, submit_result | submit_result | 4839 | 148 | 4691 | 4624 | submit_result |

The pinned Qwen template serializes native schemas in a `<tools>` block in the
initial system turn, before task/conversation history. Appending a cumulative
schema therefore preserves part of that block but inserts tokens before the
history and invalidates its following suffix. A growing tool array is not a
fully append-only serialized prompt. Once cumulative exposure stops changing,
history-prefix reuse can resume.

Fixed append hints keep that entire native block unchanged. They append an
explicit system turn after existing history/tool results, allowing the earlier
input prefix to survive while adding permission/context tokens. Input LCP counts
the common prefix of adjacent request inputs; `cache_n` can extend into cached
generated tokens and is always the server’s actual measurement, not an estimate
from prompt size. Exposed historical tools remain blocked when native current
admissibility or the workflow stage prohibits them.

## Cache-disabled control

The same ten prespecified primary tasks run once per strategy without caching.
The cached comparison below averages their two primary repetitions. This uses
matched tasks rather than comparing all 30 cached tasks to ten uncached tasks.
The control runs later as a separate phase; it is not a randomized factorial
cache intervention and cannot eliminate run-period drift or cache-dependent
model-output changes.

| Cache | Strategy | Tasks | Wall s | Fresh | Calls | Official correct | Correct + completed + compliant |
|---|---|---:|---:|---:|---:|---:|---:|
| on | `dynamic_mask` | 10 | 5.627 | 5660 | 6.70 | 10/20 | 10/20 |
| on | `cumulative_tools` | 10 | 9.520 | 5769 | 8.80 | 10/20 | 10/20 |
| on | `fixed_append_hint` | 10 | 5.972 | 4306 | 7.30 | 10/20 | 8/20 |
| off | `dynamic_mask` | 10 | 6.658 | 14628 | 6.80 | 5/10 | 5/10 |
| off | `cumulative_tools` | 10 | 11.279 | 27504 | 8.90 | 5/10 | 4/10 |
| off | `fixed_append_hint` | 10 | 9.133 | 30223 | 7.20 | 4/10 | 3/10 |

Exposure-contrast interaction: `(strategy − dynamic)_cached − (strategy − dynamic)_uncached`,
paired by task. Negative means caching makes the strategy’s relative wall advantage
larger; brackets are descriptive task intervals.

- `cumulative_tools`: -0.729 [-2.377, +1.382] s.
- `fixed_append_hint`: -2.131 [-3.096, -1.437] s.

All uncached requests report zero reused KV. Output/trace signatures differ in
48/60 matched cache on/off pairs,
and 0/90 primary task/strategy
cells differ across repetitions. Signatures ignore random call/response IDs,
retaining arguments, actual results, model answers, outcomes and generation volume.
Therefore cache controls must be read with behavior and success, not as a pure
prefill-time intervention. Full differences and component interactions are saved.

## Answers and interpretation

1. **cumulative_tools:** fresh-prefill difference versus native dynamic masking is +93.6 [-102.0, +257.8] tokens; reuse is 78.7% versus 60.4%. It increases all-task wall time despite its cache behavior.
2. **fixed_append_hint:** fresh-prefill difference versus native dynamic masking is -989.6 [-1520.4, -428.1] tokens; reuse is 86.6% versus 60.4%. It increases all-task wall time despite its cache behavior.
3. **Actual time:** use the paired prefill/generation/call decomposition above. Cumulative prefill changes by +71.5 [+41.3, +98.8] ms and append hints by -66.3 [-131.4, +4.3] ms. End-to-end gains are supported only to the extent their wall intervals and workflow outcomes agree.
4. **Historical tools and invalid proposals:** cumulative exposure has 86 prohibited proposals versus dynamic masking’s 0. No prohibited tool executes. Historical-inadmissibility counts and all native blocked feedback are exported per request.
5. **Permission guidance:** append hints have 54 prohibited proposals versus cumulative exposure’s 86; the observed difference is descriptive and task-dependent.
6. **Arguments:** execution-time errors are 12, 10, and 10 for dynamic, cumulative and append respectively. All-proposal schema audits distinguish structural errors from official semantic checks and malformed JSON. No arguments are repaired.
7. **Early failures:** read unconditional latency beside official and correct-completed-compliant outcomes, the common-completed subset (6 tasks; outcome-selected), branch strata, and failure-charged completion cost. Fast refusal or a dead end is not a completed-workflow speedup.
8. **Branch/schema dependence:** the branch and task-paired feature tables show heterogeneous exposure trajectories. Native tool-list serialization explains prefix losses, but fixed registry size and endogenous trajectories limit causal claims about size or branching.

## Limitations and conclusion

This is one official domain, 30 fixed development tasks, one small quantized model,
one backend/template, two primary repetitions and a ten-task cache-off control.
It demonstrates generalization to an official task/tool/evaluation stack, not to
every SOP-Bench domain or production agents. The full benchmark uses deterministic
mock tools backed by its official dataset; these are actual benchmark tool
implementations, not live customer-service systems.

Published schemas and data conflict on invalid account IDs. The selected invalid
rows are retained and counted as failures when the required call cannot validate.
Official functions can reject semantically wrong booleans, root causes or tokens;
the unchanged at-most-once library can then leave a dead end. These are measured
behaviors, not reasons to rewrite inputs or relax contracts. The projection between
official result keys and existing native fact extractors is a necessary adapter
boundary and is fully logged. Additional semantic rules or terminal-duty repairs
would constitute a different experiment.

The published functions look up the identifier supplied by the model rather than
binding every call to the task’s entity. Cross-account proposals are therefore
audited as argument correctness errors without adding an experimental runtime
restriction. The benchmark's single-label score and existing native library do
not prove semantic correctness of every argument or task-entity binding. The
correct-completed-compliant intersection is scoped to that official scoring and
library; cross-account diagnostics must be read alongside it.

ACORN's existing terminal GraphFlow requires the adapter-specific capture action,
whereas the official benchmark accepts a final textual decision. This common
completion policy can create extra nudges after an otherwise correct terminal
answer, changing call counts differently across exposures. It is preserved across
all arms, but the native completed-workflow metric is intentionally stricter than
official scoring. The terminal-tool-evidence sensitivity analysis separates the
two definitions; a future experiment could use a shared text-terminal interface.

Trace compliance alone says conditional safety was respected. It does not imply
correct reasoning, official outcome accuracy or complete execution. The official
single-label score can also pass an incomplete text response, motivating the
separate correct-completed-compliant measure. Outcome-selected comparisons and
small branch strata cannot establish equal effectiveness. Two repeated runs do
not enlarge the number of distinct tasks. A fixed seed does not guarantee equal
outputs across different cached computation paths.

**Conclusion:** The evidence supports a capstone contribution about the cache/behavior tradeoff and its limits. Append-only hints reduce actual fresh prefill, while cumulative exposure's higher reuse fraction does not reduce episode-level fresh prefill. Neither strategy improves all-task latency here: additional generation and model calls outweigh the cache benefit. Append-only hints improve latency on the six common completed-success tasks, but that comparison is outcome-selected. The defensible contribution is faithful measurement and an explanation of conditional gains and failures to generalize; these results do not support an unconditional acceleration claim.

The best observed effectiveness/latency tradeoff under the stated selection rule
is `dynamic_mask`. Full all-task results, uncertainty and selected-workflow
comparisons should accompany that preference. Exact reproduction commands are
in `README.md`; all requested traces, CSVs, prompt comparisons and four figures
are saved in this directory.
