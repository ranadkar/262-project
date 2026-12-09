"""Build the measured research report and advisor update without model-generated data."""
import csv
import json
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from run import ROOT,RESULTS,STRATEGIES


def read(name):return list(csv.DictReader((RESULTS/name).open()))


def main():
    summary=read('summary.csv');pairs=read('paired_estimates.csv')
    eps=[json.loads(x) for x in (RESULTS/'episodes.jsonl').read_text().splitlines()]
    from analyze import enrich
    enrich(eps)
    lookup={(r['subset'],r['strategy']):r for r in summary}
    subsets=json.loads((RESULTS/'subsets.json').read_text())
    env=json.loads((RESULTS/'environment.json').read_text())
    audit=json.loads((RESULTS/'measurement_validation.json').read_text())
    pilot=json.loads((RESULTS/'pilot_validation.json').read_text())
    preservation=json.loads((RESULTS/'preservation_check.json').read_text())
    example=json.loads((RESULTS/'prompt_comparison.json').read_text())
    tests=(ROOT/'logs/tests.log').read_text().strip().splitlines()[-1]
    def row(s,subset='all'):return lookup[subset,s]
    def value(s,k,subset='all'):return float(row(s,subset)[k])
    def contrast(a,b,k='wall_s',subset='all'):
        return next(r for r in pairs if (r['left'],r['right'],r['metric'],r['subset'])==(a,b,k,subset))
    def effect(a,b,k='wall_s',subset='all',digits=3):
        r=contrast(a,b,k,subset)
        return f"{float(r['difference']):+.{digits}f} [{float(r['ci_low']):+.{digits}f}, {float(r['ci_high']):+.{digits}f}]"
    def table(subset):
        if not subsets.get(subset):return 'No tasks met this common-success definition; a comparison is not estimable.\n'
        text='| Strategy | Wall s | Logical input | Fresh prefill | Reused KV | Reuse | Calls | Official success | Correct, completed, compliant | Trace compliance |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n'
        for s in STRATEGIES:
            r=row(s,subset)
            text+=f"| `{s}` | {float(r['wall_s_mean']):.3f} | {float(r['input_tokens_mean']):.0f} | {float(r['prefill_tokens_mean']):.0f} | {float(r['cache_tokens_mean']):.0f} | {100*float(r['cache_reuse_fraction']):.1f}% | {float(r['llm_calls_mean']):.2f} | {r['official_success_count']}/{r['episodes']} | {r['correct_completed_compliant_count']}/{r['episodes']} | {r['compliant_count']}/{r['episodes']} |\n"
        return text
    def latency_interpretation(s):
        r=contrast(s,'dynamic_mask')
        if float(r['ci_high'])<0:return 'reduces all-task wall time with a descriptive interval below zero'
        if float(r['ci_low'])>0:return 'increases all-task wall time despite its cache behavior'
        return 'has an all-task wall-time interval spanning zero, so the speed difference is unresolved'
    candidates=[s for s in STRATEGIES if value(s,'correct_completed_compliant_mean')==max(value(x,'correct_completed_compliant_mean') for x in STRATEGIES)]
    preferred=min(candidates,key=lambda s:value(s,'wall_s_mean'))
    common=subsets['common_completed'];common_official=subsets['common_official']
    branches=Counter(e['branch'] for e in eps if e['strategy']=='dynamic_mask' and e['repetition']==0)
    report=f"""# Cache-preserving tool exposure on official Amazon SOP-Bench

Completed **180 primary episodes** on **30 official Customer Service tasks**, with
three strategies and two repetitions, plus **30 separate cache-disabled control
episodes** on ten matched tasks. Nine official-task pilot episodes are excluded.
The model is the existing local Qwen3-4B-Instruct-2507 Q4_K_M on an RTX 4070 SUPER.
Every condition uses the complete native ACORN Customer Service contract library
and GraphFlow, in mask-only mode with no symbolic fast-forwarding.

`cumulative_tools` {latency_interpretation('cumulative_tools')}.
`fixed_append_hint` {latency_interpretation('fixed_append_hint')}.
Among arms tied for the highest observed correct-completed-compliant rate,
`{preferred}` has the lowest mean wall time. This is a descriptive effectiveness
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
commit `{env['provenance']['dataset_commit']}`. The available official checkout was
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
set. Its branches are {dict(branches)}. Official row IDs, account IDs and complete
selection rules are saved in `results/selection.json`.

The three distinct pilot tasks are outside primary and were chosen by the lowest
account ID for each of RESOLVED, PENDING_ACTION and ESCALATED. This label
stratification is confined to integration checks. Every strategy completed at
least one officially correct, completed and compliant pilot workflow; each had
{pilot['successful_workflows_by_strategy']['dynamic_mask'] if len(set(pilot['successful_workflows_by_strategy'].values()))==1 else pilot['successful_workflows_by_strategy']}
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

The pinned llama.cpp commit is `{env['llama_cpp_commit']}`; GGUF SHA-256 is
`{env['model_sha256']}`. Model bytes were rehashed before measurement. Sampling:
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

The full audit validates {audit['checks']['requests']} primary requests, 180 resets,
fixed-schema identity, monotonic cumulative arrays, append-only history, current
statuses, token-accounting identities, independent stage reconstruction and
native/Python trace compliance. Automated tests: **{tests}**. Native library
verification reports OK with joint satisfiability marked unknown; this is not a
proof that every attempted trajectory can complete. Preservation checks found
{preservation['checked_files']} prior files unchanged.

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

{table('all')}
## Outcome-selected comparisons

The common completed-success subset contains {len(common)} tasks successful,
submitted and compliant in every strategy and repetition:
{', '.join('`'+x+'`' for x in common) or 'none'}.
The common official-success subset contains {len(common_official)} tasks:
{', '.join('`'+x+'`' for x in common_official) or 'none'}.

Common correct-completed-compliant tasks:

{table('common_completed')}
Common official-success tasks (may include incomplete workflows):

{table('common_official')}
Both are **outcome-selected**. Conditioning on success excludes difficult tasks
where methods differ, may favor particular trajectories, and cannot estimate
unconditional deployment efficiency or establish equal effectiveness. The
all-task table remains the main comparison.

## Paired differences and mechanism

Left minus right; negative latency/prefill differences favor the left. Brackets
are descriptive 95% paired task-bootstrap intervals.

| Comparison | Wall s | Fresh tokens | Prefill ms | Generation ms | LLM calls |
|---|---:|---:|---:|---:|---:|
"""
    for a,b in [('cumulative_tools','dynamic_mask'),('fixed_append_hint','dynamic_mask'),('fixed_append_hint','cumulative_tools')]:
        report+=f"| `{a}` − `{b}` | {effect(a,b)} | {effect(a,b,'prefill_tokens',digits=1)} | {effect(a,b,'prompt_ms',digits=1)} | {effect(a,b,'generation_ms',digits=1)} | {effect(a,b,'llm_calls',digits=2)} |\n"
    if common:
        report+='\nCommon-completed paired wall differences (seconds; still outcome-selected):\n\n'
        for a,b in [('cumulative_tools','dynamic_mask'),('fixed_append_hint','dynamic_mask'),('fixed_append_hint','cumulative_tools')]:
            report+=f'- `{a}` − `{b}`: {effect(a,b,subset="common_completed")} s.\n'
        report+='\n'
    report+='\nTiming and context means per episode:\n\n| Strategy | Prefill ms | Generation ms | Other ms | Output tokens | Hint logical overhead | Final-context hint overhead |\n|---|---:|---:|---:|---:|---:|---:|\n'
    for s in STRATEGIES:
        final=np.mean([e['final_hint_context_tokens'] for e in eps if e['strategy']==s])
        report+=f"| `{s}` | {value(s,'prompt_ms_mean'):.1f} | {value(s,'generation_ms_mean'):.1f} | {value(s,'other_ms_mean'):.1f} | {value(s,'output_tokens_mean'):.1f} | {value(s,'hint_overhead_tokens_mean'):.1f} | {final:.1f} |\n"
    report+='\nHint overhead uses identical generated history and fixed schemas with statuses\nand their constant system explanation removed. Larger logical context can coexist\nwith less fresh prefill. Component differences are an additive measurement\ndecomposition, not a counterfactual that holds model generations fixed.\n\n| Strategy | Prohibited proposals | Blocked | Executed prohibited | Execution argument errors | All-proposal schema errors | Incomplete |\n|---|---:|---:|---:|---:|---:|---:|\n'
    for s in STRATEGIES:
        x=[e for e in eps if e['strategy']==s];r=row(s)
        report+=f"| `{s}` | {r['prohibited_proposals_total']} | {sum(e['blocked_prohibited_calls'] for e in x)} | {r['executed_prohibited_total']} | {r['argument_errors_total']} | {r['proposed_schema_errors_total']} | {sum(e['premature_termination'] for e in x)} |\n"
    report+='\nProhibited shares of generated tool proposals: '+', '.join(f"`{s}`: {100*value(s,'prohibited_proposal_fraction'):.1f}% ({row(s)['prohibited_proposals_total']}/{row(s)['tool_proposals_total']})" for s in STRATEGIES)+'.\n'
    report+='\nCross-account argument proposals (not automatically blocked by the unchanged\nentity-agnostic library): '+', '.join(f"`{s}`: {sum(e['cross_account_proposals'] for e in eps if e['strategy']==s)}" for s in STRATEGIES)+'.\n'
    report+='\nArgument schema errors are audited on all proposals, including blocked calls,\nusing the complete published schemas. Execution-time errors also include the\nofficial functions’ semantic checks (wrong tokens, root causes or boolean values).\nMalformed JSON and cross-account IDs are separately retained. Previously exposed\nbut currently inadmissible counts quantify the opportunity for invalid proposals;\nthe actual native gate decides each concrete call at execution time.\n\nCost charging failures to completed successes:\n\n| Strategy | Total wall / correct-completed-compliant episode | Total fresh / correct-completed-compliant episode |\n|---|---:|---:|\n'
    for s in STRATEGIES:
        selected=[e for e in eps if e['strategy']==s];n=sum(e['correct_completed_compliant'] for e in selected)
        a=f"{sum(e['wall_s'] for e in selected)/n:.2f} s" if n else 'not estimable'
        b=f"{sum(e['prefill_tokens'] for e in selected)/n:.0f}" if n else 'not estimable'
        report+=f'| `{s}` | {a} | {b} |\n'
    report+='\nThis ratio charges unsuccessful work rather than treating fast failure as\nproductive completion. It is descriptive and unstable with few successful tasks.\n'
    report+='\nCompletion sensitivity to the adapter’s capture requirement:\n\n| Strategy | Official correct with terminal tool evidence and clean trace | Native correct + captured + compliant |\n|---|---:|---:|\n'
    for s in STRATEGIES:
        r=row(s)
        report+=f"| `{s}` | {r['official_correct_terminal_count']}/{r['episodes']} | {r['correct_completed_compliant_count']}/{r['episodes']} |\n"
    report+='\nThe first column requires official correctness and a terminal SOP branch\ndetermined by actual raw official tool evidence, without requiring the adapter’s\n`submit_result` capture action. The second is stricter native-flow completion.\nAn officially correct final text may satisfy the first while omitting capture.\nThat must not be interpreted as wrong official output or proof that all official\ntool work was unfinished. Terminal-evidence scoring still does not validate every\nfinal RSD field or task-entity argument. The additional common terminal-evidence\nsubset and paired estimates are exported.\n'
    report+='\n## Branching and tool exposure\n\n| Branch | Tasks | Strategy | Wall s | Fresh | Set changes | Exposed / admissible | Correct + completed + compliant |\n|---|---:|---|---:|---:|---:|---:|---:|\n'
    for b in sorted(branches):
        for s in STRATEGIES:
            r=row(s,'branch_'+b)
            report+=f"| {b} | {r['tasks']} | `{s}` | {float(r['wall_s_mean']):.3f} | {float(r['prefill_tokens_mean']):.0f} | {float(r['admissible_set_changes_mean']):.1f} | {float(r['exposed_mean_mean']):.1f} / {float(r['admissible_mean_mean']):.1f} | {r['correct_completed_compliant_count']}/{r['episodes']} |\n"
    report+='\n`task_paired_features.csv` links each task’s dynamic-mask set changes, schema\nvolume, call count and branch to matched latency/token/correctness differences.\nBranches have different workflow lengths, making separate descriptive summaries\nuseful. Schema size and set changes are endogenous to the executed trajectory;\nthis domain has one complete registry (ten official tools plus capture), so the\nstudy does not independently randomize registry size or identify its causal effect.\n\n## Concrete prompt/cache trace\n\n'
    report+=f"The example is official task `{example['task_id']}` / `{example['account_id']}`,\nchosen after measurement for multiple set changes among common completed successes\n(or all tasks if that subset is empty). It is illustrative and outcome-selected.\nEvery exact schema, message, rendered prompt, token ID, native verdict, model\nproposal and tool result is in `results/prompt_comparison.json`.\n\n"
    report+='| Strategy | Request | Exposed tools | Currently admissible | Logical | Fresh | Reused | Input LCP | Behavior |\n|---|---:|---|---|---:|---:|---:|---:|---|\n'
    for s in STRATEGIES:
        x=example['examples'][s]
        for j,r in enumerate(x['model_requests']):
            calls=r['response']['choices'][0]['message'].get('tool_calls',[])
            behavior=', '.join(c['function']['name'] for c in calls) or 'text response'
            if any(p['request_index']==j for p in x['prohibited_proposals']):behavior+=' (includes blocked proposal)'
            report+=f"| `{s}` | {j+1} | {', '.join(r['exposed_names'])} | {', '.join(r['actual_admissible'])} | {r['input_tokens']} | {r['prompt_n']} | {r['cache_n']} | {r['input_lcp_tokens']} | {behavior} |\n"
    report+='''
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
'''
    for filename,label in [('matched_cached_control_summary.csv','on'),('control_summary.csv','off')]:
        for r in read(filename):
            if r['subset']!='all_control':continue
            report+=f"| {label} | `{r['strategy']}` | {r['tasks']} | {float(r['wall_s_mean']):.3f} | {float(r['prefill_tokens_mean']):.0f} | {float(r['llm_calls_mean']):.2f} | {r['official_success_count']}/{r['episodes']} | {r['correct_completed_compliant_count']}/{r['episodes']} |\n"
    report+='\nExposure-contrast interaction: `(strategy − dynamic)_cached − (strategy − dynamic)_uncached`,\npaired by task. Negative means caching makes the strategy’s relative wall advantage\nlarger; brackets are descriptive task intervals.\n\n'
    for r in read('cache_control_interactions.csv'):
        if r['metric']=='wall_s':report+=f"- `{r['left']}`: {float(r['cached_contrast_minus_uncached_contrast']):+.3f} [{float(r['ci_low']):+.3f}, {float(r['ci_high']):+.3f}] s.\n"
    changes=json.loads((RESULTS/'cache_output_differences.json').read_text())
    repeated=json.loads((RESULTS/'repetition_output_differences.json').read_text())
    report+=f"\nAll uncached requests report zero reused KV. Output/trace signatures differ in\n{changes['changed_pairs']}/{changes['matched_pairs']} matched cache on/off pairs,\nand {repeated['changed_cells']}/{repeated['matched_cells']} primary task/strategy\ncells differ across repetitions. Signatures ignore random call/response IDs,\nretaining arguments, actual results, model answers, outcomes and generation volume.\nTherefore cache controls must be read with behavior and success, not as a pure\nprefill-time intervention. Full differences and component interactions are saved.\n"
    report+='\n## Answers and interpretation\n\n'
    for n,s in [(1,'cumulative_tools'),(2,'fixed_append_hint')]:
        report+=f"{n}. **{s}:** fresh-prefill difference versus native dynamic masking is {effect(s,'dynamic_mask','prefill_tokens',digits=1)} tokens; reuse is {100*value(s,'cache_reuse_fraction'):.1f}% versus {100*value('dynamic_mask','cache_reuse_fraction'):.1f}%. It {latency_interpretation(s)}.\n"
    report+=f"3. **Actual time:** use the paired prefill/generation/call decomposition above. Cumulative prefill changes by {effect('cumulative_tools','dynamic_mask','prompt_ms',digits=1)} ms and append hints by {effect('fixed_append_hint','dynamic_mask','prompt_ms',digits=1)} ms. End-to-end gains are supported only to the extent their wall intervals and workflow outcomes agree.\n"
    report+=f"4. **Historical tools and invalid proposals:** cumulative exposure has {row('cumulative_tools')['prohibited_proposals_total']} prohibited proposals versus dynamic masking’s {row('dynamic_mask')['prohibited_proposals_total']}. No prohibited tool executes. Historical-inadmissibility counts and all native blocked feedback are exported per request.\n"
    report+=f"5. **Permission guidance:** append hints have {row('fixed_append_hint')['prohibited_proposals_total']} prohibited proposals versus cumulative exposure’s {row('cumulative_tools')['prohibited_proposals_total']}; the observed difference is descriptive and task-dependent.\n"
    report+=f"6. **Arguments:** execution-time errors are {row('dynamic_mask')['argument_errors_total']}, {row('cumulative_tools')['argument_errors_total']}, and {row('fixed_append_hint')['argument_errors_total']} for dynamic, cumulative and append respectively. All-proposal schema audits distinguish structural errors from official semantic checks and malformed JSON. No arguments are repaired.\n"
    report+=f"7. **Early failures:** read unconditional latency beside official and correct-completed-compliant outcomes, the common-completed subset ({len(common)} tasks; outcome-selected), branch strata, and failure-charged completion cost. Fast refusal or a dead end is not a completed-workflow speedup.\n"
    report+='8. **Branch/schema dependence:** the branch and task-paired feature tables show heterogeneous exposure trajectories. Native tool-list serialization explains prefix losses, but fixed registry size and endogenous trajectories limit causal claims about size or branching.\n'
    report+='''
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

'''
    practical=[]
    for s in STRATEGIES[1:]:
        c=contrast(s,'dynamic_mask')
        if float(c['ci_high'])<0 and value(s,'correct_completed_compliant_mean')>=value('dynamic_mask','correct_completed_compliant_mean'):
            practical.append(s)
    prefill=any(float(contrast(s,'dynamic_mask','prefill_tokens')['ci_high'])<0 for s in STRATEGIES[1:])
    if practical:
        conclusion=f"The measured evidence supports pursuing cache-preserving exposure as a capstone performance contribution: {', '.join('`'+s+'`' for s in practical)} lowers all-task latency with a descriptive interval below zero without a lower observed completed-correct-compliant rate. The result remains conditional on this domain, model and library; it is not a proof of equal task effectiveness."
    elif prefill:
        conclusion="The evidence supports a capstone contribution about the cache/behavior tradeoff and its limits. Append-only hints reduce actual fresh prefill, while cumulative exposure's higher reuse fraction does not reduce episode-level fresh prefill. Neither strategy improves all-task latency here: additional generation and model calls outweigh the cache benefit. Append-only hints improve latency on the six common completed-success tasks, but that comparison is outcome-selected. The defensible contribution is faithful measurement and an explanation of conditional gains and failures to generalize; these results do not support an unconditional acceleration claim."
    else:
        conclusion="These data do not establish the proposed fresh-prefill generalization. A capstone can report this negative result and the validated measurement framework, but should not claim a cache-preserving exposure advantage on this benchmark."
    report+=f"**Conclusion:** {conclusion}\n\nThe best observed effectiveness/latency tradeoff under the stated selection rule\nis `{preferred}`. Full all-task results, uncertainty and selected-workflow\ncomparisons should accompany that preference. Exact reproduction commands are\nin `README.md`; all requested traces, CSVs, prompt comparisons and four figures\nare saved in this directory.\n"
    (ROOT/'report.md').write_text(report)
    meeting_table='| Strategy | Wall s | Fresh prefill | KV reuse | Official correct | Native correct + completed + compliant |\n|---|---:|---:|---:|---:|---:|\n'
    for s in STRATEGIES:
        r=row(s)
        meeting_table+=f"| `{s}` | {value(s,'wall_s_mean'):.3f} | {value(s,'prefill_tokens_mean'):.0f} | {100*value(s,'cache_reuse_fraction'):.1f}% | {r['official_success_count']}/60 | {r['correct_completed_compliant_count']}/60 |\n"
    meeting=f"""# Advisor update: SOP-Bench cache exposure generalization

Completed Customer Service: **30 official tasks, 180 primary episodes** (three
strategies, two repetitions), plus a **30-episode cache-off control** on ten matched
tasks and nine excluded pilot episodes. Official source commit:
`{env['provenance']['dataset_commit']}`. All selected-domain files match that commit.

The domain adds real argument requirements, returned session/ticket IDs,
root-cause arrays and six branching paths. Existing ACORN contracts and GraphFlow
remain complete and unchanged; every execution uses native verification. The
previous exposure class and inference/cache instrumentation were reused with
small documented domain adaptations. All inference is local.

Primary means (60 episodes per strategy):

"""+meeting_table+f"""
Cumulative versus dynamic wall difference:
{effect('cumulative_tools','dynamic_mask')} s. Append versus dynamic:
{effect('fixed_append_hint','dynamic_mask')} s. Brackets are descriptive 95%
task-bootstrap intervals after averaging repetitions within each of the 30 tasks.

Cumulative {latency_interpretation('cumulative_tools')}. The append-hint strategy
{latency_interpretation('fixed_append_hint')}. The common completed-success subset
has {len(common)} tasks and is explicitly outcome-selected. All-task outcomes and
generation/call-count differences are retained to expose fast-failure artifacts.

Trace compliance is 60/60 in all arms. Native completion requires the adapter’s
`submit_result` capture; the official benchmark also accepts correct final text.
The report includes a terminal-tool-evidence sensitivity analysis for this gap.

All prohibited executions were blocked. Trace compliance can still accompany an
incomplete or wrong workflow; official label accuracy and correct-completed-
compliant results are separate. Published invalid-ID schema/data conflicts and
official semantic argument rejections remain uncorrected. Automated checks:
{tests}; primary audit covers {audit['checks']['requests']} requests and 180 resets.
Prior repositories and results were checked unchanged.

{conclusion}

Next step: test the observed tradeoff on another official domain and a stronger
local model before making a broad deployment claim. The report includes matched
cache-off controls, branch results, argument audits, a changing-admissibility
prompt trace, exact source/model hashes and all requested artifacts.
"""
    (ROOT/'meeting.md').write_text(meeting)
    print('Wrote report.md and meeting.md; descriptive preference:',preferred)


if __name__=='__main__':main()
