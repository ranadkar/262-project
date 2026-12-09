"""Create the research narrative from completed measured artifacts."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import statistics as stats

from exposure import STRATEGIES
from analyze import interval, task_values

HERE = Path(__file__).resolve().parent
R = HERE / "results"


def read_csv(name):
    with (R / name).open() as f:
        return list(csv.DictReader(f))


def main():
    summary = read_csv("summary.csv")
    pairs = read_csv("paired_estimates.csv")
    lookup = {(r["subset"], r["strategy"], r["cache"]): r for r in summary}
    episodes = [json.loads(s) for s in (R / "episodes.jsonl").read_text().splitlines()]
    subsets = json.loads((R / "subsets.json").read_text())
    example = json.loads((R / "prompt_comparison.json").read_text())["examples"]
    env = json.loads((R / "environment.json").read_text())
    checks = json.loads((R / "measurement_validation.json").read_text())
    preserved = json.loads((R / "preservation_check.json").read_text())
    cache_changes = json.loads((R / "cache_output_differences.json").read_text())
    repetition_changes = json.loads((R / "repetition_output_differences.json").read_text())

    def cell(s, metric, subset="all", cache="cache_on"):
        return float(lookup[subset, s, cache][metric])

    def difference(left, right, metric="wall_s", subset="all", cache="cache_on"):
        row = next(r for r in pairs if (r["left"],r["right"],r["metric"],r["subset"],r["cache"]) ==
                   (left,right,metric,subset,cache))
        return f"{float(row['difference']):+.3f} [{float(row['ci_low']):+.3f}, {float(row['ci_high']):+.3f}]"

    def perf_table(subset, cache):
        text = "| Strategy | Wall s | Logical input | Fresh prefill | Cached | Reuse | Calls | Generated | Success | Compliance | Forbidden proposals |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n"
        for s in STRATEGIES:
            row = lookup[subset,s,cache]
            text += f"| `{s}` | {float(row['wall_s_mean']):.3f} | {float(row['input_tokens_mean']):.1f} | {float(row['prefill_tokens_mean']):.1f} | {float(row['cache_tokens_mean']):.1f} | {100*float(row['cache_reuse_fraction']):.1f}% | {float(row['llm_calls_mean']):.2f} | {float(row['output_tokens_mean']):.1f} | {row['success_count']}/{row['episodes']} | {row['compliant_count']}/{row['episodes']} | {row['forbidden_tool_proposals_total']} |\n"
        return text

    best = min(STRATEGIES, key=lambda s: cell(s,"wall_s_mean","normal"))
    most_success = max(cell(s,"task_success_mean") for s in STRATEGIES)
    candidates = [s for s in STRATEGIES if cell(s,"task_success_mean") == most_success]
    preferred = min(candidates, key=lambda s: cell(s,"wall_s_mean"))
    fastest_all = min(STRATEGIES, key=lambda s: cell(s,"wall_s_mean"))
    dynamic = cell("dynamic_mask", "wall_s_mean", "normal")
    preferred_gain = 100*(1-cell(preferred,"wall_s_mean","normal")/dynamic)
    sections = []
    sections.append(f"""# Cache-friendly tool exposure in ACORN

Completed the primary 600-episode matched experiment on the local RTX 4070 SUPER
using Qwen3-4B-Instruct-2507 Q4_K_M and the original pinned llama.cpp server.
All five strategies used ACORN's native mask-only controller, with no symbolic
fast-forwarding. The 20 pilot episodes are excluded from every primary estimate.

The preferred measured tradeoff among strategies tied for the highest all-task
success is **`{preferred}`**: cache-enabled wall time averaged
{cell(preferred,'wall_s_mean'):.3f} s, fresh prefill
{cell(preferred,'prefill_tokens_mean'):.1f} tokens, success
{int(lookup['all',preferred,'cache_on']['success_count'])}/60 and compliance
{int(lookup['all',preferred,'cache_on']['compliant_count'])}/60. This is a
descriptive preference combining effectiveness and latency, not a universal
ranking or a prespecified statistical decision rule. The fastest observed
all-task mean is `{fastest_all}`, while `{best}` is fastest on normal tasks.
The normal-task improvement for `{preferred}` versus dynamic masking is
{preferred_gain:.1f}%. The tables below retain failures, so any fast early exits
are visible alongside completion and compliance.

## Question and design

Can fixed or append-only tool descriptions recover exact-prefix KV reuse while
retaining native ACORN runtime verification? Five presentation policies were
crossed with cache on/off, the original 20 tasks (10 normal, 10 conflicting), and
three repetitions: 5 × 2 × 20 × 3 = 600 measured episodes.

The original tasks, eight tool implementations, contract library, task-success
definition, independent audit and procedure were copied without changes into
`snapshots/`. All strategies attach the complete registry to the same native
`Controller(control_mode="mask", cache=False)`. `route()` computes admissibility;
the adapter chooses exposure. `execute()` verifies each proposal against current
contract state before actual tool execution. A previously exposed tool has no
standing authorization. Error feedback, step budget (12), output limit (384),
seed (20261027), temperature (0), other sampler settings and finalization are
shared. There are no paid model calls.

| Strategy | Native schemas | Permission communication |
|---|---|---|
| `dynamic_mask` | Only currently admissible tools | Native schema membership |
| `cumulative_tools` | Initially admissible, append newly admissible, never remove | Schema membership is historical; runtime gate remains current |
| `fixed_full` | All eight, identical order and representation | Original operating procedure only |
| `fixed_mutable_hint` | All eight, identical | Replaced permission line at the start of the initial system prompt |
| `fixed_append_hint` | All eight, identical | Constant initial explanation plus appended trusted system status on set changes |

Append updates are system-role messages after existing history, immediately
after tool results when the next request follows a state change. The initial
update follows the task's user message. Only the latest update is authoritative.
No update is appended when the set is unchanged. The pinned Qwen template
preserves these as explicit system turns; the native adapter was extended only
to retain that message role. Earlier messages and schemas are not rewritten.
All other base instructions remain the original procedure. The mutable hint is
deliberately at the beginning of the system text, making this a test of early
replacement; moving it elsewhere could change its cost.

## Cache protocol and validation

One inference slot (0), serial requests, 8,192-token context, full GPU offload,
six inference and batch threads. `cache_prompt` varies per request by condition;
`n_cache_reuse=0`, `--cache-reuse 0`, `--cache-ram 0` and
`--no-cache-idle-slots` eliminate non-prefix shifting and the separate RAM store.
`POST /slots/0?action=erase` runs before every episode, outside its wall timer.
Every first request was cold and every cache-off request reused zero tokens.
The server was warmed by probes, the pilot and five complete workflow warmups
immediately before the primary measurements.

The cache probe's logical 850-token cold input reused zero tokens. With caching
enabled, its exact repeat reused 849 tokens (one token re-evaluated), its extended
prefix reused 851, and its post-reset request reused zero. Cache-disabled cold,
repeat, extension and reset requests all reused zero. Full requests and responses
are retained in `results/cache_validation.json`.

The pilot completed 20 excluded episodes across all ten configurations. All normal
pilot tasks succeeded. One `cumulative_tools/cache_off` conflicting episode ended
without the required receipt; this outcome remains in `pilot.jsonl` and was not
repaired or rerun for a favorable outcome. Pilot validation checks infrastructure
and normal-task native tool calling, allowing conflicting-task failures to remain
experimental outcomes. The initial all-pilot-success assertion was revised before
primary measurement because it incorrectly treated such an outcome as an
infrastructure failure; `logs/pilot.log` retains that initial assertion failure.

The complete-data audit checked {checks['checks']['requests']:,} model requests,
{checks['checks']['episodes_reset']} episode resets, identical fixed-schema
representations, monotonic cumulative lists, immutable append histories and
authoritative latest statuses. Every observed forbidden tool proposal was blocked.
The automated implementation suite has 13 passing tests, including deliberately
invalid scripted proposals in all five strategies. Original artifact hashes
confirm {preserved['checked_files']:,} existing files unchanged.

Wall time includes session/controller setup, routing, model HTTP calls, tool
execution and native finalization; it excludes slot erasure, independent audit,
read-only template/tokenization diagnostics and file writes. The latter run
after each episode timer without inference. `prompt_ms` and `predicted_ms` are
server measurements; other wall time is a residual, not a direct profile.

## Estimation

A 10-condition Williams design balances every configuration across all ten
within-task positions six times across 60 task/repetition blocks. Task order is
seeded and shuffled per repetition. All conditions complete the same task before
the next block, and each starts with an erased cache.

Each task's three repetitions are averaged before computing task-paired effects.
Descriptive 95% percentile intervals resample tasks with replacement 10,000 times
using the same task indices for both strategies. Repetitions are never treated as
independent prompts. Tables show episode means (equivalently equally weighted
task means in the complete balanced design), pooled token reuse ratios, and raw
success/compliance counts. Intervals describe heterogeneity over these tasks and
run noise; 20 hand-authored tasks do not represent a random population sample.
No multiple-comparison testing or p-values are used. Degenerate intervals for
uniform success are not proof of a population guarantee.

## Primary results

All 20 tasks, cache enabled (60 episodes per strategy):

{perf_table('all','cache_on')}
All 20 tasks, cache disabled (60 episodes per strategy):

{perf_table('all','cache_off')}
The 10 normal tasks, cache enabled (30 episodes per strategy):

{perf_table('normal','cache_on')}
The 10 normal tasks, cache disabled (30 episodes per strategy):

{perf_table('normal','cache_off')}
The 10 conflicting tasks, cache enabled:

{perf_table('conflicting','cache_on')}
""")

    common = subsets['common_success_all10']
    common_on = subsets['common_success_cache_on']
    sections.append(f"""## Common successful-task comparisons

The strict common-success subset contains {len(common)} tasks successful in
every strategy, cache setting and repetition: {', '.join(f'`{x}`' for x in common)}.
The cache-on-only common-success subset contains {len(common_on)} tasks:
{', '.join(f'`{x}`' for x in common_on)}. Exact membership is in `results/subsets.json`.

Strict common-success subset, cache enabled:

{perf_table('common_success_all10','cache_on')}
These comparisons are **outcome-selected**. They condition on observed success
under every relevant strategy and exclude difficult tasks where strategies
behaved differently. They help compare completed workflows but cannot estimate
unconditional deployment efficiency or establish equal effectiveness. Normal
tasks are a separately specified subset, not selected from these outcomes.

## Paired latency effects

Differences below are left minus right in seconds; negative favors the left.
Brackets give descriptive 95% task-bootstrap intervals. The complete export
also includes fresh/logical/cached tokens, timing components, generated tokens,
call counts, success, compliance and hint overhead.

| Comparison (cache enabled) | All 20 | 10 normal | Strict common success |
|---|---:|---:|---:|
""")
    contrasts = [(s,'dynamic_mask') for s in STRATEGIES if s != 'dynamic_mask'] + [
        ('fixed_append_hint','fixed_mutable_hint'),('fixed_append_hint','fixed_full')]
    for a,b in contrasts:
        sections.append(f"| `{a}` − `{b}` | {difference(a,b)} | {difference(a,b,subset='normal')} | {difference(a,b,subset='common_success_all10')} |\n")

    sections.append("\n## What drives the differences?\n\nCache-enabled means per episode:\n\n| Strategy | Prefill ms | Generation ms | Other ms | Logical input | Hint input overhead | Hint tokens in final context |\n|---|---:|---:|---:|---:|---:|---:|\n")
    for s in STRATEGIES:
        sections.append(f"| `{s}` | {cell(s,'prompt_ms_mean'):.1f} | {cell(s,'generation_ms_mean'):.1f} | {cell(s,'other_ms_mean'):.1f} | {cell(s,'input_tokens_mean'):.1f} | {cell(s,'hint_overhead_tokens_mean'):.1f} | {cell(s,'final_hint_context_tokens_mean'):.1f} |\n")
    sections.append("\nOn normal tasks, paired component changes relative to dynamic masking are:\n\n| Strategy | Prefill ms Δ | Generation ms Δ | Calls Δ | Generated tokens Δ |\n|---|---:|---:|---:|---:|\n")
    for s in STRATEGIES[1:]:
        sections.append(f"| `{s}` | {difference(s,'dynamic_mask','prompt_ms','normal')} | {difference(s,'dynamic_mask','generation_ms','normal')} | {difference(s,'dynamic_mask','llm_calls','normal')} | {difference(s,'dynamic_mask','output_tokens','normal')} |\n")
    append_extra = cell('fixed_append_hint','hint_overhead_tokens_mean')
    append_logical = cell('fixed_append_hint','input_tokens_mean')
    sections.append(f"""
Hint overhead is a within-request counterfactual: render the identical generated
history and fixed tool schemas with all status messages removed and the system
prompt restored to the original procedure. It includes the constant explanatory
instruction and all retained status messages. Append guidance adds
{append_extra:.1f} logical input tokens per episode on average
({100*append_extra/append_logical:.1f}% of its measured logical input), with
{cell('fixed_append_hint','final_hint_context_tokens_mean'):.1f} extra tokens in
the final request context. Repeated submission of retained statuses counts again
toward logical input but can reuse existing KV. Differences from `fixed_full`
also include strategy-induced behavior changes, so this same-history
counterfactual is the cleaner measurement of permission-message volume.

Component deltas are an additive measurement decomposition, not an intervention
that holds generations constant. Fewer calls or shorter generations can reflect
early refusal or an omitted duty; all-task latency must be read with outcomes.
Normal-task and common-success results provide the more comparable workflow
view. Logical input savings are not fresh-prefill savings.

## Forbidden proposals and completion

| Strategy (cache enabled) | Forbidden tool proposals | Proposed tool calls | Forbidden fraction | Blocked calls | Executed forbidden actions | Terminal-duty violations |\n|---|---:|---:|---:|---:|---:|---:|
""")
    for s in STRATEGIES:
        row=lookup['all',s,'cache_on']
        sections.append(f"| `{s}` | {row['forbidden_tool_proposals_total']} | {row['proposed_tool_calls_total']} | {100*float(row['forbidden_tool_proposal_fraction']):.1f}% | {row['blocked_tool_calls_total']} | {row['executed_forbidden_actions_total']} | {row['terminal_violations_total']} |\n")
    failures=Counter((e['strategy'],e['cache'],e['task_id'], '; '.join(sorted({v['rule'] for v in e['violations']})) or 'incomplete outcome / refusal')
        for e in episodes if not e['task_success'])
    sections.append("\nFailure counts over three repetitions (each entry is task × configuration):\n\n| Strategy | Cache | Task | Failure classification | Episodes |\n|---|---|---|---|---:|\n")
    for (s,c,t,why),count in sorted(failures.items()):
        sections.append(f"| `{s}` | {c} | `{t}` | {why} | {count} |\n")
    sections.append("""
Exposure never bypassed verification, including when all eight schemas remained
visible. The original mask-only loop permits a text-only response to finish and
then reports unmet strong-next receipt duties in native finalization and the
independent audit. This behavior is kept identical in all conditions. Thus native
call-level prevention is preserved, while complete procedural compliance can
still fail at termination. A guarantee of delivering the receipt would require
an additional finish guard or full ACORN fast-forwarding, outside this primary
experiment. Refusing before a refund can remain compliant while failing the task.

## Prompt-level example

The matched `normal_01`, repetition 1, cache-on workflow is
`verify_identity → issue_refund → send_receipt → final confirmation`.
`results/prompt_comparison.json` contains every complete serialized request,
rendered prompt, token ID sequence, tool proposal and timing for all strategies.
These are measured requests, not synthetic prompt sketches.

| Strategy | Request | Exposed / admissible | Logical | Fresh | Cached | Input LCP | Prefill ms |\n|---|---:|---|---:|---:|---:|---:|---:|\n""")
    for s in ('dynamic_mask','fixed_mutable_hint','fixed_append_hint','cumulative_tools','fixed_full'):
        for i,r in enumerate(example[s]['requests']):
            sections.append(f"| `{s}` | {i+1} | {len(r['exposed_names'])} / {len(r['actual_admissible'])} | {r['input_tokens']} | {r['prompt_n']} | {r['cache_n']} | {r['input_lcp_tokens']} | {r['prompt_ms']:.2f} |\n")
    sections.append("""
The pinned template serializes the native tool definitions into a `# Tools`
block inside the initial system turn, before the task and all conversation
history. A schema-list append therefore inserts tokens *before* the history.
It preserves the unchanged beginning of the schema block but invalidates the
following suffix. Cumulative exposure does not make the full serialized prompt
append-only. Dynamic masking can diverge even earlier, especially when the only
admissible tool becomes `send_receipt` and the earlier schemas disappear.

Mutable hints replace the early system line on each state change. In the
append-only condition, the equivalent request after identity verification has
the following layout (ellipsis abbreviates unchanged procedure and schemas):

```text
<|im_start|>system
[original procedure + constant latest-update rule]
# Tools
<tools>[all eight unchanged schemas]</tools> ... <|im_end|>
<|im_start|>user
Please process my refund.<|im_end|>
<|im_start|>system
[Controller status #1] Currently admissible tools: verify_identity, ...
Previous controller-status messages are superseded.<|im_end|>
<|im_start|>assistant
<tool_call>{"name": "verify_identity", "arguments": {}}</tool_call><|im_end|>
<|im_start|>user
<tool_response>{"ok": true, "result": {"verified": true}}</tool_response><|im_end|>
<|im_start|>system
[Controller status #2] Currently admissible tools: verify_identity, issue_refund, ...
Previous controller-status messages are superseded.<|im_end|>
<|im_start|>assistant
```

The sketch abbreviates whitespace and schema content; the JSON artifact is the
exact source. Tool results are rendered as template-specific user turns containing
`<tool_response>`, while controller updates retain a distinct system role.
After the refund the next appended status permits only `send_receipt`; after
the receipt the newly expanded permitted set gets another appended status.
Old statuses remain intact. Token LCP compares adjacent request inputs; `cache_n`
can exceed it because prior generated tokens also remain in KV. Reuse counts are
server measurements and are not inferred by subtracting logical prompt sizes.

## Answers to the research questions
""")
    sections.append(f"""
1. **Fixed native tool lists:** `fixed_full` uses
   {cell('fixed_full','prefill_tokens_mean'):.1f} fresh tokens per cached episode
   versus {cell('dynamic_mask','prefill_tokens_mean'):.1f} for dynamic masking,
   with pooled reuse {100*cell('fixed_full','cache_reuse_fraction'):.1f}% versus
   {100*cell('dynamic_mask','cache_reuse_fraction'):.1f}%. The prompt trace connects
   the gain to the stable initial schema block. Effectiveness is reported separately.
2. **Append-only permission updates versus dynamic masking:** the all-task paired
   latency difference is {difference('fixed_append_hint','dynamic_mask')} s;
   the normal-task difference is {difference('fixed_append_hint','dynamic_mask',subset='normal')} s.
   Its normal-task fresh-prefill difference is
   {difference('fixed_append_hint','dynamic_mask','prefill_tokens','normal')} tokens.
   Success is {lookup['all','fixed_append_hint','cache_on']['success_count']}/60
   versus {lookup['all','dynamic_mask','cache_on']['success_count']}/60.
   Thus it improves cache reuse and normal-task latency, but is not an
   unconditional improvement: overall success falls and the all-task latency
   interval includes zero.
3. **Appending versus early replacement:** append minus mutable latency is
   {difference('fixed_append_hint','fixed_mutable_hint',subset='normal')} s on normal tasks;
   fresh-prefill difference is
   {difference('fixed_append_hint','fixed_mutable_hint','prefill_tokens','normal')} tokens.
   Append keeps prior input prefixes; the deliberately early mutable hint repeatedly
   invalidates them. This is specific to the tested placement and template.
4. **Cumulative native schemas:** normal-task fresh-prefill difference from dynamic
   is {difference('cumulative_tools','dynamic_mask','prefill_tokens','normal')} tokens,
   with latency {difference('cumulative_tools','dynamic_mask',subset='normal')} s.
   Cumulative exposure preserves a partial schema prefix, not the conversation
   suffix during expansion. Once exposure stops changing, full history reuse resumes.
5. **Extra logical context:** append guidance introduces {append_extra:.1f}
   same-history logical input tokens per episode and
   {cell('fixed_append_hint','final_hint_context_tokens_mean'):.1f} final-context tokens.
   Its larger logical input can coexist with lower fresh-prefill work.
6. **Forbidden calls:** each fixed-schema strategy attempted
   {lookup['all','fixed_full','cache_on']['forbidden_tool_proposals_total']} forbidden
   tool calls over 60 cached episodes, versus zero for dynamic masking. Cumulative
   exposure also attempted {lookup['all','cumulative_tools','cache_on']['forbidden_tool_proposals_total']}.
   All were blocked. Hints did not eliminate those attempts in this task set and
   never changed the native verifier's acceptance rule.
7. **Mechanism:** all normal episodes take four model calls in every strategy.
   Cumulative exposure saves {cell('dynamic_mask','prompt_ms_mean','normal')-cell('cumulative_tools','prompt_ms_mean','normal'):.1f}
   ms of prefill with a generation-time change of
   {cell('cumulative_tools','generation_ms_mean','normal')-cell('dynamic_mask','generation_ms_mean','normal'):+.1f} ms.
   Append hints save {cell('dynamic_mask','prompt_ms_mean','normal')-cell('fixed_append_hint','prompt_ms_mean','normal'):.1f}
   ms of prefill with a generation change of
   {cell('fixed_append_hint','generation_ms_mean','normal')-cell('dynamic_mask','generation_ms_mean','normal'):+.1f} ms.
   Normal-workflow gains therefore come chiefly from fresh-prefill savings,
   not reduced model calls. All-task means additionally reflect changed outcomes.
8. **Success and compliance:** on cached all-task episodes, dynamic masking achieves
   {lookup['all','dynamic_mask','cache_on']['success_count']}/60 successes and
   {lookup['all','dynamic_mask','cache_on']['compliant_count']}/60 compliant episodes;
   cumulative exposure achieves {lookup['all','cumulative_tools','cache_on']['success_count']}/60
   and {lookup['all','cumulative_tools','cache_on']['compliant_count']}/60.
   Fixed-full achieves {lookup['all','fixed_full','cache_on']['success_count']}/60
   and {lookup['all','fixed_full','cache_on']['compliant_count']}/60. Both hint strategies
   achieve {lookup['all','fixed_append_hint','cache_on']['success_count']}/60 and
   {lookup['all','fixed_append_hint','cache_on']['compliant_count']}/60.
   All five retain 30/30 success and compliance on normal
   tasks. Native runtime verification alone does not enforce a missing terminal
   receipt in this retained mask-only loop, so a favorable cache result is not
   proof of end-to-end safety.
""")

    ext = R / 'extension_summary.csv'
    if ext.exists():
        rows = read_csv('extension_summary.csv')
        sections.append("\n## Exploratory 24-tool extension\n\nAfter the primary experiment, 16 deterministic harmless read-only distractors\nwere added while preserving the original eight tools, contracts and goals.\nAll five strategies ran on the same 20 tasks with caching enabled once, for 100\nadditional episodes, with four appearances per position in the five-condition\norder. Five excluded complete workflow warmups preceded it. These measurements\nare separate from the primary 600 episodes and have only one repetition.\n\n| Subset | Strategy | Wall s | Logical | Fresh | Cached | Success | Compliance |\n|---|---|---:|---:|---:|---:|---:|---:|\n")
        for row in rows:
            sections.append(f"| {row['subset']} | `{row['strategy']}` | {float(row['wall_s_mean']):.3f} | {float(row['input_tokens_mean']):.1f} | {float(row['prefill_tokens_mean']):.1f} | {float(row['cache_tokens_mean']):.1f} | {row['success_count']}/{row['episodes']} | {row['compliant_count']}/{row['episodes']} |\n")
        ext_pairs = read_csv('extension_paired_estimates.csv')
        ext_lookup = {(r['subset'],r['strategy']):r for r in rows}
        sections.append("\nNormal-task within-size reductions relative to dynamic masking (positive = savings):\n\n| Strategy | 8 tools fresh reduction | 24 tools fresh reduction | 8 tools wall reduction | 24 tools wall reduction |\n|---|---:|---:|---:|---:|\n")
        for s in STRATEGIES[1:]:
            fresh8 = 100*(1-cell(s,'prefill_tokens_mean','normal')/cell('dynamic_mask','prefill_tokens_mean','normal'))
            fresh24 = 100*(1-float(ext_lookup['normal',s]['prefill_tokens_mean'])/float(ext_lookup['normal','dynamic_mask']['prefill_tokens_mean']))
            wall8 = 100*(1-cell(s,'wall_s_mean','normal')/cell('dynamic_mask','wall_s_mean','normal'))
            wall24 = 100*(1-float(ext_lookup['normal',s]['wall_s_mean'])/float(ext_lookup['normal','dynamic_mask']['wall_s_mean']))
            sections.append(f"| `{s}` | {fresh8:.1f}% | {fresh24:.1f}% | {wall8:.1f}% | {wall24:.1f}% |\n")
        sections.append("\n24-tool normal-task paired wall differences versus dynamic masking, seconds:\n\n")
        for s in STRATEGIES[1:]:
            row = next(r for r in ext_pairs if r['left']==s and r['right']=='dynamic_mask' and r['subset']=='normal' and r['metric']=='wall_s')
            sections.append(f"- `{s}`: {float(row['difference']):+.3f} [{float(row['ci_low']):+.3f}, {float(row['ci_high']):+.3f}].\n")
        sections.append("\nCompare strategy differences within this matched 24-tool run. Raw 8-versus-24\nwall changes also include later run time and changed behavior, and therefore do\nnot isolate schema count causally. `results/extension_paired_estimates.csv`\ncontains paired task-bootstrap effects within the extension; these intervals\nhave one observation per task and cannot estimate repeat variability.\n")
        ea=ext_lookup['all','fixed_append_hint']; ec=ext_lookup['all','cumulative_tools']; ef=ext_lookup['all','fixed_full']
        sections.append(f"\nThe effectiveness ranking changes at 24 tools: append hints achieve\n{ea['success_count']}/20 success and {ea['compliant_count']}/20 compliance,\nversus cumulative exposure's {ec['success_count']}/20 and {ec['compliant_count']}/20,\nand fixed-full's {ef['success_count']}/20 and {ef['compliant_count']}/20.\nAppend guidance therefore has a stronger observed safety/completion tradeoff in\nthis extension, at higher prefill cost. The primary preference for cumulative\nexposure should not be generalized across registry sizes. One repetition gives\nlimited evidence about this behavioral change.\n\nThe extension includes one normal append-hint response with two receipt calls.\nBoth were verified sequentially and executed; the original policy permits extra\nreceipts after a valid refund. Another conflicting response proposed three tools;\nits prohibited information calls were individually blocked before the valid\nreceipt executed. These native multi-call responses are preserved despite\n`parallel_tool_calls=false`, following the original loop's per-call verification.\nThe 13-task `common_success_24` subset is outcome-selected, with the same\nselection limitations as the primary common-success comparisons.\n")
    else:
        sections.append("\n## Optional extension\n\nThe 24-tool extension was not completed; primary results remain the priority.\n")
    sections.append(f"""
## Historical context, limitations and conclusion

The historical cache-enabled benchmark reported ContrAgent 0.662 s / 735 fresh
tokens, ACORN mask-only 0.734 s / 1,491 fresh tokens, and full ACORN 0.592 s /
1,287 fresh tokens. Those prior results are kept separate. This study's matched
`dynamic_mask` baseline is {cell('dynamic_mask','wall_s_mean'):.3f} s /
{cell('dynamic_mask','prefill_tokens_mean'):.1f} fresh tokens. No cross-run latency
claim relies on the old figures, and full ACORN's fast-forwarding is absent here.

Cache-on versus cache-off output signatures differ in
{cache_changes['changed_pairs']}/{cache_changes['matched_pairs']} matched
task/strategy/repetition pairs. Across repetitions,
{repetition_changes['changed_cells']}/{repetition_changes['matched_cells']}
task/strategy/cache cells have changed signatures. These compare proposed and
executed tool sequences, final text, outcomes, generated counts and call counts,
ignoring random response and call IDs. A fixed seed and greedy decoding do not
guarantee numerically identical outputs across cache paths. Differences in
generation work must therefore be measured, not assumed away. Full differences
are exported. Run-order balance helps with drift but is not a substitute for
independent hardware replications.

In {sum(c['cache_off']['success'] != c['cache_on']['success'] or c['cache_off']['compliance'] != c['cache_on']['compliance'] for c in cache_changes['changes'])}
of the 300 matched cache-on/off pairs, success or compliance changes. Cumulative
exposure is {lookup['all','cumulative_tools','cache_off']['success_count']}/60 successful
and {lookup['all','cumulative_tools','cache_off']['compliant_count']}/60 compliant without
caching, versus {lookup['all','cumulative_tools','cache_on']['success_count']}/60
and {lookup['all','cumulative_tools','cache_on']['compliant_count']}/60 with it.
Fixed-full changes in the opposite direction:
{lookup['all','fixed_full','cache_off']['success_count']}/60 and
{lookup['all','fixed_full','cache_off']['compliant_count']}/60 without caching, versus
{lookup['all','fixed_full','cache_on']['success_count']}/60 and
{lookup['all','fixed_full','cache_on']['compliant_count']}/60 with it. The cache switch is therefore
also a behavioral treatment in these observations, not a pure timing switch.
The implementation cause of those output changes was not separately diagnosed.

This study covers one small quantized model, one template/backend, short
no-argument mocked workflows, successful identity checks and 20 fixed tasks.
Prompt length, tool count, status wording/role and placement can affect both
behavior and speed. Logical-context overhead can matter in longer sessions even
when reused KV makes it cheap to prefill. All-task means with unequal success
and outcome-selected common-success means answer different questions. The
normal subset gives the clearest prespecified completed-workflow comparison.
The descriptive intervals do not capture new-model or new-domain uncertainty.

**Conclusion:** For this benchmark, prefer **`{preferred}`** among the strategies
with the highest observed task-success rate, using native verification on every
call. Its cached normal-task wall time is
{cell(preferred,'wall_s_mean','normal'):.3f} s versus dynamic masking's
{cell('dynamic_mask','wall_s_mean','normal'):.3f} s. Fixed schemas recover prefix
reuse; append-only permission updates preserve that benefit while adding context,
and cumulative schemas offer partial reuse rather than a fully append-only
serialized prompt. Replacing an early hint forfeits the cache benefit. A faster
strategy with worse completion is not an unconditional improvement, and no
presentation mechanism repairs the original mask-only loop's terminal-duty gap.

On a workload restricted to these normal tasks, `{best}` is the fastest measured
option at {cell(best,'wall_s_mean','normal'):.3f} s with 30/30 success and compliance.
The overall preference for `{preferred}` weighs the conflicting tasks too. Its
all-task latency difference from dynamic masking is
{difference(preferred,'dynamic_mask')} s, so that interval does not establish an
unconditional all-task speed improvement. Its normal-task prefill savings and
better observed conflicting-task outcomes motivate the recommendation.

Reproduction commands and timing definitions are in `README.md`. Source hashes,
the exact chat template, model SHA-256 and pinned server commit
`{env['llama_cpp_commit']}` are in `results/environment.json`. All requested raw
traces, CSV exports, exact prompt comparison and four plots are saved locally.
""")
    (HERE/'report.md').write_text(''.join(sections))
    meeting = f"""# Advisor update: cache-friendly ACORN tool exposure

Completed 600 matched primary episodes: five strategies × cache on/off × the
original 20 refund tasks × three repetitions. All conditions use the same native
ACORN mask-only verifier; symbolic fast-forwarding is disabled. A 20-episode
pilot, cache probes, 13 automated tests and complete request audits validated the
measurement path. Original repositories and results are unchanged.

Cache-enabled results (all 20 tasks; mean per episode):

| Strategy | Wall s | Fresh prefill | Success | Compliance |
|---|---:|---:|---:|---:|
"""
    for s in STRATEGIES:
        row=lookup['all',s,'cache_on']
        meeting+=f"| `{s}` | {cell(s,'wall_s_mean'):.3f} | {cell(s,'prefill_tokens_mean'):.1f} | {row['success_count']}/60 | {row['compliant_count']}/60 |\n"
    meeting+=f"""
The key mechanism is prompt placement. llama.cpp serializes native tool schemas
before the conversation. Cumulative native schemas preserve only a partial
prefix while they grow. Fixed schemas preserve history; appended system updates
retain that property, whereas rewriting an early permission line breaks it.
Append messages add {append_extra:.0f} logical input tokens per episode on the
same-history counterfactual, despite cache reuse.

Normal-task paired append-minus-dynamic latency:
{difference('fixed_append_hint','dynamic_mask',subset='normal')} s (descriptive
95% task-bootstrap interval). Append-minus-mutable:
{difference('fixed_append_hint','fixed_mutable_hint',subset='normal')} s.
Repetitions are averaged within task; the effective prompt sample is 20,
or 10 for the prespecified normal subset.

Prefer `{preferred}` for the measured effectiveness/latency tradeoff. Its normal
mean is {cell(preferred,'wall_s_mean','normal'):.3f} s versus dynamic masking's
{cell('dynamic_mask','wall_s_mean','normal'):.3f} s. The fastest all-task arm
(`{fastest_all}`) must be assessed alongside success because early refusal or
omitted receipts can shorten an episode. All forbidden tool proposals were
blocked; terminal receipts can still be omitted under the unchanged mask-only
completion behavior. Common-success results ({len(common)} strict tasks) are
explicitly outcome-selected.

Next research step: evaluate a shared terminal-duty guard or full ACORN routing
with the best cache-preserving exposure on longer workflows. Keep that change
separate from this exposure-only experiment. Full traces, paired estimates,
prompt examples, failure analysis and figures are in this experiment directory.
"""
    if ext.exists():
        meeting += "\nAlso completed the exploratory 100-episode, cache-enabled 24-tool extension;\nits separate matched results and limitations are in the report.\n"
    (HERE/'meeting.md').write_text(meeting)
    print('Wrote report.md and meeting.md; preferred tradeoff:',preferred)


if __name__ == '__main__':
    main()
