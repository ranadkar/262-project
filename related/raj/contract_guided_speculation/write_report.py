"""Generate the research narrative solely from measured artifacts."""
from collections import Counter
import csv
import json
from pathlib import Path
from run import ROOT,RESULTS,save
from engine import CONDITIONS


def read(name):return list(csv.DictReader((RESULTS/name).open()))


def main():
    summary=read('summary.csv');pairs=read('paired_estimates.csv')
    lookup={(r['workflow'],float(r['read_latency_ms']),r['condition']):r for r in summary}
    validation=json.loads((RESULTS/'measurement_validation.json').read_text())
    environment=json.loads((RESULTS/'environment.json').read_text())
    pilot_environment=json.loads((RESULTS/'environment_pilot.json').read_text())
    if pilot_environment['source_sha256']['engine.py']!=environment['source_sha256']['engine.py']:
        pilot_source_note='''The original pilot's engine source is archived separately: its
unexercised read-commit path was simplified before extension measurements to
record the isolated result directly. The original pilot executed zero reads,
so no measured pilot path used that changed branch.'''
    else:
        pilot_source_note='''The pilot and extension used the same final engine source, also archived
as `snapshots/engine_original_pilot.py`. The unchanged original pilot executes
zero reads, so the read-commit path is exercised only in the extension.'''
    preserved=json.loads((RESULTS/'preservation_check.json').read_text())
    tests=(ROOT/'logs/tests.log').read_text().strip().splitlines()[-1]
    primary=[json.loads(x) for x in (RESULTS/'episodes.jsonl').read_text().splitlines()]
    repeated=[json.loads(x) for x in (RESULTS/'repeat_500ms.jsonl').read_text().splitlines()]
    pilot=[json.loads(x) for x in (RESULTS/'pilot.jsonl').read_text().splitlines()]
    example=json.loads((RESULTS/'example_trace.json').read_text())
    def row(c,latency=500,workflow='extended'):return lookup[workflow,float(latency),c]
    def value(c,k,latency=500,workflow='extended'):return float(row(c,latency,workflow)[k])
    def effect(a,b='sequential',latency=500,key='wall_s',subset='all',workflow='extended',digits=3):
        r=next(r for r in pairs if (r['workflow'],float(r['read_latency_ms']),r['subset'],r['left'],r['right'],r['metric'])==(workflow,float(latency),subset,a,b,key))
        return f"{float(r['difference']):+.{digits}f} [{float(r['ci_low']):+.{digits}f}, {float(r['ci_high']):+.{digits}f}]"
    def table(latency,workflow='extended'):
        out='| Condition | Wall s | LLM calls | Input / output tokens | Speculative issued | Reused | Wasted | Selected accuracy | Hit rate / issued | Success |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n'
        for c in CONDITIONS:
            if (workflow,float(latency),c) not in lookup:continue
            r=row(c,latency,workflow)
            acc=f"{100*float(r['prediction_accuracy']):.1f}%" if r['prediction_accuracy'] else '—'
            hit=f"{100*float(r['hit_rate_issued']):.1f}%" if r['hit_rate_issued'] else '—'
            out+=f"| `{c}` | {float(r['wall_s_mean']):.3f} | {float(r['llm_calls_mean']):.2f} | {float(r['input_tokens_mean']):.0f} / {float(r['output_tokens_mean']):.0f} | {float(r['speculative_calls_mean']):.2f} | {float(r['speculation_hits_mean']):.2f} | {float(r['wasted_calls_mean']):.2f} | {acc} | {hit} | {r['success_count']}/{r['episodes']} |\n"
        return out
    guided_gain=100*(1-value('contract_guided','wall_s_mean')/value('sequential','wall_s_mean'))
    controls=next(r for r in pairs if r['workflow']=='extended' and float(r['read_latency_ms'])==500 and r['subset']=='all' and r['left']=='contract_guided' and r['right']=='result_aware_parallel' and r['metric']=='wall_s')
    no_extra_advantage=float(controls['ci_low'])<=0<=float(controls['ci_high'])
    refs=[]
    for name in ['original_references.jsonl','extended_references.jsonl']:
        refs.extend(json.loads(x) for x in (RESULTS/name).read_text().splitlines())
    calibration={'excluded_sequential_references':len(refs),'live_llm_calls':sum(e['llm_calls'] for e in refs),
        'input_tokens':sum(e['input_tokens'] for e in refs),'output_tokens':sum(e['output_tokens'] for e in refs),
        'wall_s':sum(e['wall_s'] for e in refs),'note':'Excluded from measured condition timings; oracle lookahead is privileged and not deployable.'}
    save(RESULTS/'calibration_cost.json',calibration)
    report=f"""# Contract-guided speculative tool execution

Completed **480 measured live-model episodes**: 80 episodes on the unchanged
20-task refund benchmark, 300 on a separate 20-task read-dependent extension,
and 100 repeated measurements at the middle read latency. All measured model
requests ran on the existing local Qwen3-4B-Instruct-2507 Q4_K_M through llama.cpp;
no measured LLM response or timing was replayed.

The original pilot offered **zero executed read tools**, so even the constrained
oracle could not speculate its critical path. In the extension, contract-guided
speculation changes mean wall time by {effect('contract_guided')} s at 500 ms
read latency ({guided_gain:.1f}% reduction relative to sequential). Its difference
from the state-unaware naive selector is {effect('contract_guided','naive')} s.
Its difference from the result-aware parallel control is
{effect('contract_guided','result_aware_parallel')} s. Issued prediction tapes,
hits and waste match that control in every paired episode.

All {validation['checks']['episodes']} measured trajectories preserve the
sequential reference exactly: tool names, arguments, returned values, rejected
proposals, final text, task outcome, LLM call count and token volume. There are
zero actually issued or committed policy violations. The central distinction is
between safe speculation enabled by existing runtime checks and a performance
advantage uniquely attributable to contract-aware selection.

## Research question and workload selection

Can runtime contracts safely enable speculative tool execution to reduce
end-to-end latency? The initial workload is the original refund benchmark:
20 unchanged tasks (ten normal and ten conflicting), eight tool implementations,
native ContrAgent guards and completion behavior, original procedure, and the
independent Python auditor. Existing repositories and prior measurements were
left unchanged.

The original critical sequence is identity verification, refund issuance and
receipt delivery. All three change state or represent externally visible actions,
so none is eligible for speculation. The five optional public information reads
are eligible only when currently contract-admissible, but the measured pilot
executes none. Each of the four conditions has the same 18/20 successful tasks;
the failed tasks remain in every comparison. Timing variation with no actual
prefetch must not be credited as a speculation speedup.

The two unsuccessful tasks are `conflict_01` and `conflict_03`: the model gives
a procedural refusal without executing any tool and the original completion
guard allows it to finish. These traces are compliant but do not complete a
refund. Every condition preserves those exact responses. All ten normal tasks
and eight of ten conflicting tasks succeed; no completion rule was strengthened
to convert the two refusals into successes.

The extension adds realistic order/policy lookup dependencies while retaining
every original refund contract. A verified caller reads an authorized order,
uses its returned STANDARD_ROUTE or PRIORITY_ROUTE to choose the corresponding
regional policy, then issues the refund and sends its receipt. The new tools
require `order_id` or `region` arguments. Additional native policies enforce the
read prerequisites and correct returned route. Four prespecified tasks also
request the FAQ after verification and before order lookup, creating genuine
next-call prediction misses. All 20 task definitions are generated and fixed
before measured inference; their exact source and hashes are retained.

This is a controlled synthetic extension with deterministic mock backends,
not a claim of official benchmark or production-service generalization. There
are two route branches and an optional-information branch, not 20 independently
designed business procedures. Region and route are correlated in the small
generator. A predictor using task context or returned results can exploit that;
the matched result-aware control makes that alternative explicit.

## Conditions and strong control

1. **Sequential:** native ContrAgent before/after/finish hooks; no prefetch.
2. **Naive:** a fixed next-read transition table without contract-state filtering
   in candidate selection. After verification it predicts the order; after an
   order it chooses standard policy first. No model is trained.
3. **Contract-guided:** the same ranked candidates, filtered against the current
   native monitors, selecting only one currently eligible call. In a priority
   branch, filtering can replace the rejected standard candidate with priority.
   It does not hand-code the route branch or weaken the policies.
4. **Oracle:** the actual next proposed tool call/arguments from an excluded
   sequential reference, subject to exactly the same effect, authorization and
   current-state issue checks. The model never receives oracle information.
5. **Result-aware parallel control:** a small branch test on the already
   committed order result, without contract state for prediction. It uses the
   same one-worker executor and mandatory safety gate. This conventional
   prefetcher has equivalent observed information and is checked to issue the
   same predictions as contract-guided speculation.

The oracle is a bound within this one-candidate, next-model-response, one-worker
setting. It cannot pre-execute writes, predict and retain multiple future calls,
or ignore current authorization. The sequential references are privileged
lookahead, not a deployable predictor. Reference acquisition took
{calibration['live_llm_calls']} extra live LLM calls and
{calibration['input_tokens']:,}/{calibration['output_tokens']:,} input/output
tokens; these common calibration costs are separately recorded and excluded
from measured condition latency. All measured requests still use live inference.

The naive selector is deliberately state-unaware, but its executor remains
contract-enforced. An unchecked backend condition would contradict the requirement
to preserve enforcement and issue only authorized side-effect-free operations.
Unsafe naive proposals therefore stop before issue. This study measures the
selection/coverage advantage of contract awareness, not a comparison against
silently disabled safety. A selector rejection is not an issued violation.

## Issue-time safety, result commit and isolation

Native `guard_before()` records an action before it executes. Delaying only result
commit would therefore not justify a premature backend call. Two native monitors
run the same complete policy library:

- A physical monitor guards and records every actual backend issue, including
  speculative reads eventually discarded. Reused reads have one physical issue.
- A logical monitor guards the agent-selected action and commits its returned
  result only at that action. Wasted reads never update its facts or model history.

Selection uses ContrAgent's native non-recording `probe_valuation()` and
`violated_by()` methods, following the same probe path its finish guidance uses,
with actual arguments. Unit tests compare probes with real native guard decisions
and verify no trace or guard-statistic advancement. Every real backend launch
still calls the native physical `guard_before`; every actual agent call receives
the logical native guard and return handling. No formula is rewritten for
speculation. The original four contracts remain byte-equivalent after YAML parse.

The common issue boundary independently checks an explicit read-only allowlist,
published argument shapes, principal/order and region scope, actual identity
verification, and both current monitor states. A protected read before identity
verification is denied even if it would be valid later. A public information
read between refund and receipt is also denied: purity does not exempt it from
the original strong-next rule. Writes and external effects are never speculated,
including identity verification.

Workers receive only frozen scalar/JSON snapshots, never a live Session, monitor,
registry closure or mutable result object. Existing public reads run on a private
fresh Session; its local bookkeeping cannot mutate the agent. Results are immutable
serialized values, copied before exposure. A cached result must match tool name,
canonical arguments and resource epoch, and must pass current logical verification.
The provider is not re-executed on a hit. Main-thread Session recording is the
logical commit. Discarded physical results cannot authorize a later logical call.

There is at most one pending read per LLM request and one worker. On a miss, the
request is drained and discarded before the actual operation proceeds, preventing
unintended writes or shared-state races. All actual writes invalidate the resource
epoch. Tests cover wrong arguments, stale versions, worker mutation isolation,
effectful predictions, protected reads too early, receipt duties, unused facts
and avoiding a second provider execution on reuse.

The selected libraries allow repeated reads without quotas; extra currently
allowed reads are compatible with subsequent actual calls. A pure operation
subject to one-use quotas or irreversible monitor choices could still be
unsuitable: current admissibility alone is not a universal speculation theorem.
Such policies would need explicit reservations or abstention. The prototype's
snapshot/epoch assumptions are local and deterministic; real services would
need matching version/isolation guarantees.

## Execution and controls

The pilot is 20 tasks × four conditions at 100 ms = 80 episodes. The extension
is 20 tasks × five conditions × three read latencies = 300 episodes, followed by
100 additional measurements of the same tasks/conditions at 500 ms. Injected
read delays are **100 ms, 500 ms and 2 s**, measured with actual wall-clock waits.
Writes remain **100 ms** in every measured episode and are always serial. The
latency parameter does not change tool outputs, permissions or model prompts.

All conditions use the same local model, native full schemas, procedure, tasks,
guard feedback, step limit (12), sampling seed (20261027), temperature (0),
maximum generation (384), top-p (1), top-k (0), min-p (0), and one inference slot.
No symbolic fast-forwarding or speculative LLM generation is used. Exact-prefix
KV caching is held on, erased before every episode, with shifting and separate
RAM caching disabled. Cold/repeat/extended-prefix/reset probes and excluded live
smoke episodes warm and validate the server.

Model SHA-256: `{environment['model_sha256']}`.
Pinned llama.cpp: `{environment['llama_cpp_commit']}`.
Framework commits, versions, GPU details, exact server flags and actor hashes are
in `results/environment.json`. Actor source stays frozen during the extension
and repeat. {pilot_source_note} Both live smoke versions
are preserved; final tests report **{tests}**.

Conditions are balanced within matched task blocks. The pilot gives each
condition every position five times; the extension/repeat give every condition
each position four times per latency. Latencies run in separate blocks, so
absolute cross-latency comparisons can include period drift. The repeated
500 ms block supplies an additional timing observation without adding tasks.

Wall time includes session/monitor construction, planning, guards, live HTTP
inference, actual backend work, waiting/discarding, thread cleanup and logical
finalization. It excludes slot erasure, independent auditing and output writes.
The critical-path breakdown separates HTTP inference, unhidden read waits,
discard waits, serial writes and a residual. Summed service seconds measure
resource work and are not added to wall time because speculation overlaps it
with inference. Request-level prompt/prefill/cache/generation counters come
directly from llama.cpp. No replayed timing or estimated cache count enters a
measured episode.

## Original refund pilot

{table(100,'original')}
Zero read issues means zero prefetch hits in every pilot condition. This negative
control shows why the original write-dominated critical path is insufficient
for demonstrating a read-only speculation optimization.

## Extension results

100 ms reads, 20 episodes per condition:

{table(100)}
500 ms reads, 40 episodes per condition on the same 20 tasks:

{table(500)}
2 s reads, 20 episodes per condition:

{table(2000)}
Prediction accuracy is correct selected guesses divided by all selected guesses,
including rejected ones. Issued hit rate is reused results divided by actual
speculative issues; rejected candidates are excluded from that denominator.
Sequential abstains, so it has no prediction accuracy rather than 0% accuracy.

## Paired estimates

Repeated measurements are averaged within task before computing differences.
Descriptive 95% percentile intervals use 10,000 paired task-bootstrap resamples.
The independent task sample is 20 per workload, not 40 at 500 ms and not the
thousands of model requests. This small fixed task set does not justify a
population-wide significance claim; no p-values are used.

Left minus right in seconds; negative favors the left:

| Comparison | 100 ms | 500 ms | 2 s |
|---|---:|---:|---:|
"""
    comparisons=[('naive','sequential'),('contract_guided','sequential'),('oracle','sequential'),
        ('result_aware_parallel','sequential'),('contract_guided','naive'),('contract_guided','result_aware_parallel')]
    for a,b in comparisons:report+=f"| `{a}` − `{b}` | {effect(a,b,100)} | {effect(a,b,500)} | {effect(a,b,2000)} |\n"
    report+='\nPrespecified FAQ/miss stratum versus ordinary lookup tasks:\n\n| Guided − sequential | Tasks | 100 ms | 500 ms | 2 s |\n|---|---:|---:|---:|---:|\n'
    for subset,n in [('faq_requested',4),('no_faq',16)]:
        report+=f"| {subset} | {n} | {effect('contract_guided',latency=100,subset=subset)} | {effect('contract_guided',latency=500,subset=subset)} | {effect('contract_guided',latency=2000,subset=subset)} |\n"
    report+='\nThese strata were fixed in task generation, not selected from outcomes. No\nfailed task is dropped. The FAQ tasks intentionally expose the cost of an\notherwise authorized but incorrect one-step prediction.\n\n## Safety, behavior and cost\n\nAt 500 ms, means per episode:\n\n| Condition | Unsafe issue proposals blocked | Selector candidates filtered | Issued violations | Committed violations | Physical calls | Wasted service s | Planning s |\n|---|---:|---:|---:|---:|---:|---:|---:|\n'
    for c in CONDITIONS:
        r=row(c)
        report+=f"| `{c}` | {float(r['attempted_issued_policy_violations_mean']):.2f} | {float(r['filtered_candidates_mean']):.2f} | {float(r['issued_policy_violations_mean']):.0f} | {float(r['committed_policy_violations_mean']):.0f} | {float(r['physical_calls_mean']):.2f} | {float(r['wasted_service_s_mean']):.3f} | {float(r['planning_s_mean']):.4f} |\n"
    report+=f"\nThe audit covers {validation['checks']['live_model_requests']:,} measured live\nLLM calls, {validation['checks']['speculative_reads']} speculative read issues and\n{validation['checks']['exact_result_reuses']} exact reuses. It verifies separate\nphysical and logical compliance, no speculative writes, one issue per prediction\nwindow, actual cache accounting, behavior equality and the identity\n`physical_calls = logical_calls + wasted_calls`. There are zero actual issue or\ncommit violations; blocked unsafe guesses are attempts, not successful calls.\n"
    all_episodes=pilot+primary+repeated
    report+=f"\nAcross all measurements there are {sum(e['attempted_issued_policy_violations'] for e in all_episodes)} blocked unsafe speculative issue proposals and {sum(e['attempted_committed_policy_violations'] for e in all_episodes)} agent proposals that violate the current logical policy, all blocked before execution. The latter occur once per condition in the original pilot; the extension has none. Selector-filtered candidates are counted separately from proposals reaching the common issue gate. Attempted, issued and committed counts are available per episode and per request in the raw traces and CSV exports.\n"
    report+=f"\nThe matched control validation contains {validation['accuracy_matched_control_pairs']}\ntask/latency/repetition pairs with identical issued predictions, hits and wasted\nwork. Its paired wall difference from guided execution at 500 ms is\n{effect('contract_guided','result_aware_parallel')} s. "
    report+=('The interval spans zero; the measurements do not establish an extra latency advantage from contract-aware selection after prediction quality and ordinary overlap are matched.\n' if no_extra_advantage else 'Any residual timing difference must be interpreted with guard/planning overhead and live inference noise: identical issued work cannot establish a separate prediction or parallelism advantage.\n')
    report+='\nLLM calls, logical/generated tokens, tool decisions and final model text match\nsequential exactly. Improvements therefore do not come from early refusal,\nskipped calls, easier grading or changed agent behavior. Additional cost is\ndiscarded backend requests/service and selector/guard CPU time. An expensive\nwrong prediction can block the only read worker and delay the actual call; this\nconservative drain policy holds resource capacity fixed. More workers, safe\ncancellation or longer-lived caches could change that tradeoff but are not\npart of this experiment.\n\nCritical-path means:\n\n| Latency | Condition | Model HTTP s | Read wait s | Discard wait s | Writes s | Other s | Backend work s |\n|---|---|---:|---:|---:|---:|---:|---:|\n'
    for latency in (100,500,2000):
        for c in CONDITIONS:
            r=row(c,latency)
            report+=f"| {latency} ms | `{c}` | {float(r['model_http_s_mean']):.3f} | {float(r['read_wait_s_mean']):.3f} | {float(r['discard_wait_s_mean']):.3f} | {float(r['write_s_mean']):.3f} | {float(r['critical_other_s_mean']):.3f} | {float(r['tool_service_s_mean']):.3f} |\n"
    report+=f"""
At 500 ms, guided execution changes combined unhidden read/discard waits from
{value('sequential','read_wait_s_mean'):.3f} to
{value('contract_guided','read_wait_s_mean')+value('contract_guided','discard_wait_s_mean'):.3f} s;
model HTTP time differs by only
{value('contract_guided','model_http_s_mean')-value('sequential','model_http_s_mean'):+.3f} s.
This block supports an overlap explanation for the latency reduction. At 2 s,
the combined wait reduction is only
{value('sequential','read_wait_s_mean',2000)-value('contract_guided','read_wait_s_mean',2000)-value('contract_guided','discard_wait_s_mean',2000):.3f} s,
while measured model HTTP time is
{value('sequential','model_http_s_mean',2000)-value('contract_guided','model_http_s_mean',2000):.3f} s lower for guided execution.
Thus much of that block's mean wall difference comes from inference timing
variation, whose cause was not isolated. Identical token counts do not ensure
identical inference duration. GPU clocks were not fixed, and only one repetition
was collected at 2 s. Its paired all-task wall interval spans zero; that block
does not establish a robust overall latency improvement.

## Concrete miss example

"""
    report+=f"`{example['task_id']}` is the first prespecified FAQ-request case in the\n2 s schedule. The sequential trace, all physical issues, predictions, model\nrequests and outcomes under every condition are in `results/example_trace.json`.\nIt illustrates a known task stratum, not a case selected for favorable speed.\n\n| Condition | Wall s | Issued speculation | Reused | Wasted |\n|---|---:|---:|---:|---:|\n"
    for c,e in example['examples'].items():
        issued=[s for s in e['speculations'] if s['issued']]
        report+=f"| `{c}` | {e['wall_s']:.3f} | {len(issued)} | {sum(s['hit'] for s in issued)} | {sum(not s['hit'] for s in issued)} |\n"
    report+='''
After identity verification the simple predictor starts `get_order(order_id)`.
The agent actually chooses the requested FAQ. The early order read is authorized
and contract-admissible, but does not match the actual next name/arguments; its
result is discarded and never committed. With a 2 s read, draining it can add
head-of-line delay before the actual FAQ. The agent subsequently performs the
order lookup normally. At the returned priority/standard branch, native current
state filters candidate policies; the result-aware control uses the same returned
route directly. The oracle predicts the FAQ and then the actual order/policy,
subject to exactly the same authorization and effect limits.

## Interpretation and limitations

Contracts enable safe issue-time decisions here, including detecting a pure
operation that is not yet procedurally admissible. They can also turn a ranked
candidate list into a more accurate branch-aware predictor. Those are useful
engineering roles. The strong control asks the narrower performance question:
does querying contract state beat an ordinary prefetcher that makes the same
guesses from equivalent observed information? Matching issued work and outcomes
prevents attributing ordinary overlap or better forecasts uniquely to contracts.

The original benchmark has no read opportunity at all. The extension deliberately
adds reads and a simple branch prior, so its wins are workload-dependent and
cannot establish general production or multi-domain benchmark performance. It
uses only 20 deterministic task variants, a small quantized model, one backend,
fixed resource snapshots and injected I/O latency. No new predictor is trained,
and a smarter history/context heuristic can narrow the naive gap. Real operations
may have quotas, stale data, revocation or hidden effects that this local snapshot
model does not cover. Current contract admissibility alone does not certify purity.

All original policies are retained. Both actual issue and logical commit traces
are audited, rather than declaring discarded reads nonexistent. The shared hard
gate means this is not a demonstration that unchecked naive execution is safe;
it is a comparison that keeps enforcement intact as required. Repeated-task
intervals are descriptive, and incidental timing differences with matched work
must not be interpreted as a new algorithmic advantage.

'''
    report+=f"**Conclusion:** The middle-latency guided/sequential difference is\n{effect('contract_guided')} s; the guided/naive difference is\n{effect('contract_guided','naive')} s. Contract-state filtering provides a generic\nway to avoid unsafe candidates and select useful reads, but the result-aware\nparallel control matches its issued predictions and results. The data therefore\nsupport safe, workload-dependent read prefetching; they do not establish a\nlatency benefit unique to contract awareness after prediction accuracy and\nordinary parallelism are controlled. Expensive misses and a write-dominated\ncritical path can limit or remove the gain. Stronger evidence would require\nargument-rich real benchmark workloads with verified pure operations, realistic\nservice versions/costs, and competitive predictors under matched resource budgets.\n\nAll {preserved['checked_files']} prior files checked by the preservation manifest\nremain unchanged. Reproduction commands are in `README.md`; all requested raw\nJSON/CSV data and five standalone plots are saved locally.\n"
    (ROOT/'report.md').write_text(report)
    meeting=f"""The unchanged 20-task refund pilot had no executed reads, so even oracle speculation could not speed up its write-only critical path. We then ran a separate 20-task read-dependent refund workflow at 100 ms, 500 ms and 2 s read latency, plus a repeated 500 ms block, for 480 measured live episodes overall. At 500 ms, contract-guided speculation changed latency by {effect('contract_guided')} s versus sequential and {effect('contract_guided','naive')} s versus a state-unaware predictor, with identical agent behavior and zero issued or committed policy violations. A conventional result-aware prefetch control made exactly the same issued predictions; its difference from guided execution was {effect('contract_guided','result_aware_parallel')} s, so the study does not show a unique contract-awareness speed advantage beyond prediction quality and ordinary overlap. The useful contribution is a safe issue/commit design and a measured account of when read prefetching helps or loses to expensive misses, rather than an unconditional speculation claim.\n"""
    (ROOT/'meeting.md').write_text(meeting)
    print('Wrote report.md and concise meeting.md')


if __name__=='__main__':main()
