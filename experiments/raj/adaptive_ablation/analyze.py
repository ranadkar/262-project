"""Task-paired analysis of actual ablation measurements; no model calls."""
from __future__ import annotations
import csv
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from policies import STRATEGIES

ROOT=Path(__file__).resolve().parent
LABELS={'fixed_name_masked':'Fixed name approximation','turn_schedule':'Turn schedule','contract_adaptive':'Contract adaptive'}
COLORS=['#506680','#b46a32','#138e86']
SEED=20261103
METRICS=['wall_s','llm_calls','input_tokens','output_tokens','prefill_tokens','cache_tokens','prompt_ms','generation_ms','argument_validation_failures','official_success','workflow_success','procedural_compliance']


def save(name,data):
    (ROOT/'results'/name).write_text(json.dumps(data,indent=2,default=str)+'\n')


def read(name):
    p=ROOT/'results'/name
    return [json.loads(line) for line in p.open()] if p.exists() else []


def table(headers,rows):
    return '\n'.join(['| '+' | '.join(map(str,headers))+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(map(str,row))+' |' for row in rows])


def normalized(e):
    # Only actual random server tool-call IDs are canonicalized. Business IDs,
    # UBO IDs and tool arguments remain actual generated values.
    ids={}
    for r in e['requests']:
        for c in r['response']['choices'][0]['message'].get('tool_calls') or []:
            if c.get('id') not in ids:ids[c['id']]=f'CALL_{len(ids)}'
    def norm(x,key=None):
        if isinstance(x,dict):return {k:norm(v,k) for k,v in x.items()}
        if isinstance(x,list):return [norm(v) for v in x]
        if isinstance(x,str):
            if x in ids:return ids[x]
        return x
    return {'requests':[norm(r['request']) for r in e['requests']],
            'messages':[norm(r['response']['choices'][0]['message']) for r in e['requests']],
            'schemas':[r['exposed_schemas'] for r in e['requests']],
            'modes':[r['exposure_mode'] for r in e['requests']],
            'trace':norm(e['actual_trace'])}


def fingerprint(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def equivalence(episodes):
    grouped={}
    for e in episodes:grouped.setdefault((e['task_id'],e['repetition']),{})[e['strategy']]=e
    comparisons=[]
    for (task,rep),cells in grouped.items():
        for a,b in [('contract_adaptive','turn_schedule'),('turn_schedule','fixed_name_masked'),('contract_adaptive','fixed_name_masked')]:
            if a not in cells or b not in cells:continue
            x,y=cells[a],cells[b];nx,ny=normalized(x),normalized(y)
            comparisons.append({'task_id':task,'repetition':rep,'strategy_a':a,'strategy_b':b,
                **{f'{k}_equal':nx[k]==ny[k] for k in nx},
                **{f'{k}_equal':x[k]==y[k] for k in ['official_success','workflow_success','procedural_compliance','llm_calls','input_tokens','output_tokens','prefill_tokens','cache_tokens','argument_validation_failures']},
                'request_fingerprint_a':fingerprint(nx['requests']),'request_fingerprint_b':fingerprint(ny['requests'])})
    return comparisons


def summarize(es,subset):
    out=[]
    for s in STRATEGIES:
        cells=[e for e in es if e['strategy']==s]
        if not cells:continue
        n=len(cells);success=sum(e['workflow_success'] for e in cells)
        row={'subset':subset,'strategy':s,'tasks':len({e['task_id'] for e in cells}),'episodes':n,
             'official_successes':sum(e['official_success'] for e in cells),'correct_compliant_completions':success,
             'workflow_completions':sum(e['workflow_complete'] for e in cells),
             'safety_clean':sum(e['procedural_compliance'] for e in cells),
             'executed_policy_violations':sum(e['executed_policy_violations'] for e in cells),
             'attempted_policy_violations':sum(e['attempted_policy_violations'] for e in cells),
             'blocked_policy_violations':sum(e['blocked_policy_violations'] for e in cells),
             'argument_validation_failures':sum(e['argument_validation_failures'] for e in cells),
             'schema_argument_errors':sum('OfficialToolArgumentError' not in a['errors'] for e in cells for a in e['argument_failures']),
             'official_argument_errors':sum('OfficialToolArgumentError' in a['errors'] for e in cells for a in e['argument_failures']),
             'premature_terminations':sum(e['premature_termination'] for e in cells),
             'wall_s_median':float(np.median([e['wall_s'] for e in cells]))}
        for m in METRICS:row[m+'_mean']=float(np.mean([e[m] for e in cells]))
        for m in ['wall_s','llm_calls','input_tokens','output_tokens','prefill_tokens','cache_tokens']:
            row[m+'_per_correct_compliant_completion']=sum(e[m] for e in cells)/success if success else None
        row['cache_reuse_fraction']=sum(e['cache_tokens'] for e in cells)/sum(e['input_tokens'] for e in cells)
        row['argument_error_rate_per_invocation']=row['argument_validation_failures']/sum(len(e['actual_trace']) for e in cells)
        row['exposure_switches_mean']=float(np.mean([e['exposure_switches'] for e in cells]))
        out.append(row)
    return out


def paired(es,subset):
    if not es:return []
    d=pd.DataFrame([{k:e[k] for k in ['task_id','strategy',*METRICS]} for e in es])
    means=d.groupby(['task_id','strategy'])[METRICS].mean()
    out=[]
    for base,other in [('fixed_name_masked','turn_schedule'),('fixed_name_masked','contract_adaptive'),('turn_schedule','contract_adaptive')]:
        for metric in METRICS:
            p=means[metric].unstack('strategy')[[base,other]].dropna()
            a,b=p[base].to_numpy(),p[other].to_numpy();rng=np.random.default_rng(SEED)
            indexes=rng.integers(0,len(a),(5000,len(a)));diff=b-a
            ci=np.quantile(diff[indexes].mean(axis=1),[.025,.975]) if len(a)>1 else [None,None]
            rel=(1-b.mean()/a.mean())*100 if a.mean()!=0 else None
            if a.mean()!=0:
                base_boot=a[indexes].mean(axis=1)
                rel_boot=(1-np.divide(b[indexes].mean(axis=1),base_boot,out=np.full(5000,np.nan),where=base_boot!=0))*100
            else:rel_boot=None
            out.append({'subset':subset,'baseline':base,'other':other,'metric':metric,'tasks':len(a),
                'difference_other_minus_baseline':float(diff.mean()),'ci_low':float(ci[0]) if ci[0] is not None else None,'ci_high':float(ci[1]) if ci[1] is not None else None,
                'relative_reduction_percent':rel,'relative_ci_low':float(np.nanquantile(rel_boot,.025)) if rel_boot is not None and len(a)>1 else None,
                'relative_ci_high':float(np.nanquantile(rel_boot,.975)) if rel_boot is not None and len(a)>1 else None})
    return out


def cost_intervals(es,subset):
    d=pd.DataFrame([{k:e[k] for k in ['task_id','strategy','workflow_success','wall_s','prefill_tokens','output_tokens','llm_calls']} for e in es])
    out=[]
    for s in STRATEGIES:
        tasks=d[d.strategy==s].groupby('task_id').mean(numeric_only=True)
        rng=np.random.default_rng(SEED);idx=rng.integers(0,len(tasks),(5000,len(tasks)))
        successes=tasks.workflow_success.to_numpy();den=successes[idx].mean(axis=1)
        for m in ['wall_s','prefill_tokens','output_tokens','llm_calls']:
            v=tasks[m].to_numpy();boot=np.divide(v[idx].mean(axis=1),den,out=np.full(5000,np.nan),where=den>0)
            out.append({'subset':subset,'strategy':s,'metric':m,'cost_per_correct_compliant_completion':v.mean()/successes.mean() if successes.mean() else None,
                        'ci_low':float(np.nanquantile(boot,.025)) if np.any(den>0) and len(tasks)>1 else None,'ci_high':float(np.nanquantile(boot,.975)) if np.any(den>0) and len(tasks)>1 else None,
                        'undefined_bootstrap_draws':int(sum(den==0))})
    return out


def plots(primary,matched):
    plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':140})
    fig,axs=plt.subplots(1,2,figsize=(11,4.6),sharey=True)
    for ax,es,title in zip(axs,[primary,matched],['All 40 official tasks','Common correct completed tasks (selected)']):
        for i,s in enumerate(STRATEGIES):
            vals=pd.DataFrame([{'task':e['task_id'],'wall':e['wall_s']} for e in es if e['strategy']==s]).groupby('task').wall.mean().to_numpy()
            rng=np.random.default_rng(SEED);boot=vals[rng.integers(0,len(vals),(5000,len(vals)))].mean(axis=1);lo,hi=np.quantile(boot,[.025,.975]);mean=vals.mean()
            ax.bar(i,mean,color=COLORS[i],width=.65);ax.errorbar(i,mean,yerr=[[mean-lo],[hi-mean]],color='black',capsize=4)
        ax.set_xticks(range(3),['Fixed name\napproximation','Turn\nschedule','Contract\nadaptive']);ax.set_title(title);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
    axs[0].set_ylabel('Mean end-to-end episode wall time (s)');fig.suptitle('Task means; descriptive 95% task bootstrap intervals')
    fig.tight_layout();fig.savefig(ROOT/'plots/latency.png');plt.close(fig)
    sums=summarize(primary,'all');fig,axs=plt.subplots(1,2,figsize=(11,4.6));x=np.arange(3)
    fresh=[s['prefill_tokens_mean'] for s in sums];reuse=[s['cache_tokens_mean'] for s in sums]
    axs[0].bar(x,fresh,color='#c9773c',label='Fresh prefill (prompt_n)');axs[0].bar(x,reuse,bottom=fresh,color='#138e86',label='Reused KV (cache_n)');axs[0].set_ylabel('Mean tokens per episode');axs[0].set_title('Actual prefill versus reuse');axs[0].legend(fontsize=9)
    bottom=np.zeros(3)
    for metric,color,label in [('prompt_ms_mean','#c9773c','Prompt processing'),('generation_ms_mean','#506680','Generation')]:
        vals=np.array([s[metric]/1000 for s in sums]);axs[1].bar(x,vals,bottom=bottom,color=color,label=label);bottom+=vals
    other=np.array([s['wall_s_mean'] for s in sums])-bottom
    axs[1].bar(x,other,bottom=bottom,color='#a5a5a5',label='Other overhead');axs[1].set_title('Wall-time accounting');axs[1].set_ylabel('Mean seconds per episode');axs[1].legend(fontsize=9)
    for ax in axs:ax.set_xticks(x,['Fixed name\napproximation','Turn\nschedule','Contract\nadaptive'])
    fig.tight_layout();fig.savefig(ROOT/'plots/cache_behavior.png');plt.close(fig)
    tasks=json.loads((ROOT/'results/selection.json').read_text())['primary_task_ids'];max_calls=max(e['llm_calls'] for e in primary)
    fig,axs=plt.subplots(1,3,figsize=(12,8),sharey=True)
    from matplotlib.colors import ListedColormap
    for ax,s in zip(axs,STRATEGIES):
        data=np.full((40,max_calls),np.nan)
        for e in primary:
            if e['strategy']==s and e['repetition']==0:
                for r in e['requests']:data[tasks.index(e['task_id']),r['logical_request_index']]=int(r['exposure_mode']=='full')
        ax.set_facecolor('#dedede');ax.imshow(data,aspect='auto',cmap=ListedColormap(['#506680','#138e86']),vmin=0,vmax=1,interpolation='nearest')
        ax.set_title(LABELS[s]);ax.set_xticks(range(max_calls));ax.set_xlabel('Model request index (zero based)')
    axs[0].set_yticks(range(0,40,3),tasks[::3]);axs[0].set_ylabel('Official task (repetition 1)')
    fig.suptitle('Exposure decisions: blue = signatures; teal = full; gray = episode ended')
    fig.tight_layout();fig.savefig(ROOT/'plots/exposure_decisions.png');plt.close(fig)


def main():
    primary=read('episodes.jsonl');screen=read('variation_screen.jsonl');followup=read('variation_episodes.jsonl')+read('variation_balance.jsonl')
    assert len(primary)==360 and len(screen)==47,(len(primary),len(screen))
    assert len({(e['task_id'],e['strategy'],e['repetition']) for e in primary})==360
    assert len({e['task_id'] for e in primary})==40
    assert all(sum(e['task_id']==t for e in primary)==9 for t in {e['task_id'] for e in primary})
    assert all(e['phase']=='primary' and e['cache']=='cache_on' and e['symbolic_actions']==0 and e['error'] is None for e in primary)
    if followup:assert len(followup)==18 and all(e['error'] is None for e in followup),'Wait for all planned and order-balancing case runs'
    for e in primary+screen+followup:
        assert e['requests'][0]['cache_n']==0
        for r in e['requests']:assert r['input_tokens']==r['prompt_n']+r['cache_n']
    if os.environ.get("CS262A_ARCHIVE_ANALYSIS") != "1":
        originals=json.loads((ROOT/'results/previous_hashes.json').read_text())
        assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in originals.items())
        frozen=json.loads((ROOT/'results/environment.json').read_text())['source_sha256']
        assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in frozen.items())
    prior_environment=json.loads((ROOT/'results/environment.json').read_text())['prior_environment']
    assert all(hashlib.sha256((ROOT.parent/'adaptive_tool_exposure'/p).read_bytes()).hexdigest()==h for p,h in prior_environment['data_sha256'].items())
    grouped={}
    for e in primary:grouped.setdefault(e['task_id'],[]).append(e)
    matched_ids=[t for t,es in grouped.items() if len(es)==9 and all(e['workflow_success'] for e in es)]
    transition_plan=json.loads((ROOT/'results/transition_subset_plan.json').read_text());transition_ids=transition_plan['task_ids']
    first_primary=datetime.fromtimestamp(primary[0]['requests'][0]['response']['created'],tz=timezone.utc)
    assert datetime.fromisoformat(transition_plan['frozen_at'])<first_primary,'Subset must precede new primary measurements'
    matched=[e for e in primary if e['task_id'] in matched_ids];transition=[e for e in primary if e['task_id'] in transition_ids]
    subsets={'all':primary,'matched_success':matched,'historical_transition_variation':transition}
    if followup:subsets['screen_divergence_followup']=followup
    save('matched_tasks.json',{'task_ids':matched_ids,'rule':'All three strategies and all three repetitions correct, completed and compliant; outcome-selected.'})
    summary=[];comparisons=[];costs=[]
    for subset,es in subsets.items():
        if not es:continue
        summary+=summarize(es,subset);comparisons+=paired(es,subset);costs+=cost_intervals(es,subset)
    pd.DataFrame(summary).to_csv(ROOT/'results/summary.csv',index=False)
    pd.DataFrame(comparisons).to_csv(ROOT/'results/paired_comparisons.csv',index=False)
    pd.DataFrame(costs).to_csv(ROOT/'results/cost_per_success.csv',index=False)
    scalar_rows=[];request_rows=[];transitions=[]
    for e in primary+screen+followup:
        scalar_rows.append({k:v for k,v in e.items() if isinstance(v,(str,int,float,bool)) or v is None})
        for r in e['requests']:
            request_rows.append({**{k:e[k] for k in ['episode_id','phase','task_id','strategy','repetition']},
                **{k:r.get(k) for k in ['logical_request_index','tool_call_index_before_request','successful_tool_calls_before_request','input_tokens','output_tokens','prompt_n','cache_n','prompt_ms','predicted_ms','http_wall_s','exposure_mode','exposure_switched','admissible_count','exposed_schema_count','schema_token_count','contract_state_changed','recent_state_changes','required_argument_count','nested_structures','schema_complexity_sum','argument_validation_failures','state_transitions']},
                'decision_reasons':json.dumps(r['decision_reasons']),'admissible_names':json.dumps(r['admissible_names']),
                'contract_state_key':r['contract_state_key'],'contract_state':json.dumps(r['contract_state'],sort_keys=True)})
        for t in e['actual_trace']:
            transitions.append({'episode_id':e['episode_id'],'phase':e['phase'],'task_id':e['task_id'],'strategy':e['strategy'],'repetition':e['repetition'],
                                'tool':t['tool'],'tool_call_index':t['index'],'request_index':t['request_index'],'ok':t['ok']})
    pd.DataFrame(scalar_rows).to_csv(ROOT/'results/episode_metrics.csv',index=False)
    pd.DataFrame(request_rows).to_csv(ROOT/'results/request_metrics.csv',index=False)
    pd.DataFrame(transitions).to_csv(ROOT/'results/transition_indices.csv',index=False)
    eq=equivalence(primary);pd.DataFrame(eq).to_csv(ROOT/'results/behavioral_equivalence.csv',index=False)
    if followup:pd.DataFrame(equivalence(followup)).to_csv(ROOT/'results/variation_equivalence.csv',index=False)
    focus=[v for v in eq if v['strategy_a']=='contract_adaptive' and v['strategy_b']=='turn_schedule']
    flags=['requests_equal','messages_equal','schemas_equal','modes_equal','trace_equal','official_success_equal','workflow_success_equal','prefill_tokens_equal','cache_tokens_equal','output_tokens_equal']
    eqs={'matched_episode_pairs':len(focus),**{k:sum(v[k] for v in focus) for k in flags}}
    eq_transition=[v for v in focus if v['task_id'] in transition_ids]
    eqs['transition_stratum_pairs']=len(eq_transition);eqs['transition_stratum_different_schemas']=sum(not v['schemas_equal'] for v in eq_transition)
    eqs['transition_stratum_different_requests']=sum(not v['requests_equal'] for v in eq_transition)
    save('equivalence_summary.json',eqs)
    switch_counts=[]
    for st in STRATEGIES:
        counts=Counter((r['logical_request_index'],r['tool_call_index_before_request'],r['successful_tool_calls_before_request']) for e in primary if e['strategy']==st for r in e['requests'] if r['exposure_switched'])
        switch_counts.extend({'strategy':st,'model_request_index':i,'preceding_tool_invocations':t,'preceding_successful_tools':ok,'episodes':n} for (i,t,ok),n in counts.items())
    save('switch_timing_summary.json',switch_counts)
    screen_divergent=[e['task_id'] for e in screen if [r['exposure_mode'] for r in e['requests']]!=['names']+['full']*(e['llm_calls']-1)]
    screen_switches=Counter((r['logical_request_index'],r['tool_call_index_before_request']) for e in screen for r in e['requests'] if r['exposure_switched'])
    variation={'screened_official_tasks':len(screen),'different_exposure_task_ids':screen_divergent,
        'switch_indices':[{'model_request_index':i,'preceding_tool_invocations':t,'episodes':n} for (i,t),n in screen_switches.items()],
        'historical_transition_stratum':transition_ids,'followup_episodes':len(followup)}
    save('variation_analysis.json',variation)
    repeats=[]
    for task in grouped:
        for s in STRATEGIES:
            es=[e for e in grouped[task] if e['strategy']==s]
            repeats.append({'task_id':task,'strategy':s,'distinct_request_sequences':len({fingerprint(normalized(e)['requests']) for e in es}),
                'distinct_assistant_sequences':len({fingerprint(normalized(e)['messages']) for e in es}),
                'distinct_success_values':len({e['workflow_success'] for e in es})})
    pd.DataFrame(repeats).to_csv(ROOT/'results/repetition_variation.csv',index=False)
    behavior_equal=all(v[k] for v in focus for k in ['requests_equal','messages_equal','schemas_equal','modes_equal','trace_equal'])
    wall=next(c for c in comparisons if c['subset']=='all' and c['baseline']=='turn_schedule' and c['other']=='contract_adaptive' and c['metric']=='wall_s')
    completed_followup_advantage=bool(followup) and sum(e['workflow_success'] for e in followup if e['strategy']=='contract_adaptive')>sum(e['workflow_success'] for e in followup if e['strategy']=='turn_schedule')
    if behavior_equal and not completed_followup_advantage:
        verdict='A';conclusion='Turn-based scheduling fully explains the adaptive improvement on the original 40-task experiment. The supplemental divergent case does not establish a completed-task advantage from contract state.'
    elif not behavior_equal and wall['ci_high']<0 and sum(e['workflow_success'] for e in primary if e['strategy']=='contract_adaptive')>=sum(e['workflow_success'] for e in primary if e['strategy']=='turn_schedule'):
        verdict='B';conclusion='Contract state provides additional measurable value in this evaluated setting; inspect trajectory differences and the selected subset before generalizing.'
    else:
        verdict='C';conclusion='This evaluation cannot distinguish the two hypotheses with evidence of additional contract-state value.'
    save('conclusion.json',{'choice':verdict,'conclusion':conclusion,'behaviorally_equal_primary':behavior_equal})
    validation={'primary_episodes':len(primary),'variation_screen_episodes':len(screen),'variation_followup_episodes':len(followup),
        'primary_model_requests':sum(e['llm_calls'] for e in primary),'all_first_requests_cold':True,
        'executed_policy_violations':sum(e['executed_policy_violations'] for e in primary+screen+followup),
        'transition_subset_frozen_before_primary':True,'matched_success_tasks':len(matched_ids)}
    if os.environ.get("CS262A_ARCHIVE_ANALYSIS") != "1":
        validation.update(previous_files_unchanged=len(originals),measurement_source_hashes_match=True)
        save('final_validation.json',validation)
    plots(primary,matched)
    if followup:variation_plot(followup)
    report(primary,screen,summary,comparisons,costs,eqs,variation,conclusion,verdict,len(matched_ids),repeats)
    print(json.dumps({'validation':validation,'equivalence':eqs,'conclusion':conclusion},indent=2))


def report(primary,screen,summary,comparisons,costs,eqs,variation,conclusion,verdict,nmatched,repeats):
    lookup={(r['subset'],r['strategy']):r for r in summary}
    def s(st,subset='all'):return lookup[subset,st]
    def cmp(metric,base='turn_schedule',other='contract_adaptive',subset='all'):
        return next(c for c in comparisons if c['metric']==metric and c['baseline']==base and c['other']==other and c['subset']==subset)
    def effect(c):return f"{c['difference_other_minus_baseline']:.4f} [{c['ci_low']:.4f}, {c['ci_high']:.4f}]" if c['ci_low'] is not None else f"{c['difference_other_minus_baseline']:.4f} (one task; no task-level interval)"
    def results(subset):
        return table(['Strategy','N','Official correct','Correct complete + compliant','Safety clean','Wall mean / median s','Calls','Fresh / reused tokens','Generated tokens','Arg. errors'],[[st,s(st,subset)['episodes'],s(st,subset)['official_successes'],s(st,subset)['correct_compliant_completions'],s(st,subset)['safety_clean'],f"{s(st,subset)['wall_s_mean']:.3f} / {s(st,subset)['wall_s_median']:.3f}",f"{s(st,subset)['llm_calls_mean']:.3f}",f"{s(st,subset)['prefill_tokens_mean']:.1f} / {s(st,subset)['cache_tokens_mean']:.1f}",f"{s(st,subset)['output_tokens_mean']:.1f}",s(st,subset)['argument_validation_failures']] for st in STRATEGIES])
    ins=json.loads((ROOT/'results/prior_decision_inspection.json').read_text())
    md='# Contract state versus a fixed exposure schedule\n\n'
    md+=f'**Conclusion {verdict}: {conclusion}**\n\n'
    md+=f"All 360 requested primary episodes were newly executed: the same 40 official SOP-Bench Know Your Business tasks, three policies, three repeated measurements. Another {len(screen)} official tasks were screened for exposure divergence. The name-masked baseline remains the prior explicitly labeled approximation, not the unavailable teammate implementation.\n\n"
    md+='## What the original policy actually reads\n\n'
    md+='The exact original source is in snapshots/original_exposure.py. Its state_key is an opaque serialization/hash: the policy compares successive keys but never interprets identity/risk/completion facts. It separately reads the native admissible schema set, required-argument count, nested structure, tool-name similarity, new validation failures and the number of recent changed request states. Thus schema availability is indirectly contract-derived; the explicit state signal is a transition count.\n\n'
    md+='All 120 previous adaptive episodes first switched at **model-request index 1**, before the second LLM call, after exactly **three successful tool invocations** (before tool index 3, the fourth invocation). Every first switch had both four-required-argument and nested/array triggers. At that point the recent-change count was only one, below its threshold of two. Schema complexity caused the first switch; fact-change history did not.\n\n'
    md+=f"Replaying the complete previous admissible-schema sequences reproduced every original exposure decision. A state-blind schedule produced different schemas in {ins['turn_schedule_different_schema_episodes']}/120 episodes. Holding state keys constant while retaining the observed schema set changed later decisions in {ins['constant_state_replay_changed_episodes']}/120 episodes; setting previous failures to zero changed {ins['zero_failures_replay_changed_episodes']}/120. State history therefore affects later hysteresis, even though its realized outputs are reproducible by request index here. These are offline counterfactual decision replays, not measured benchmark episodes.\n\n"
    md+='## Controlled ablation\n\n'
    md+='`fixed_name_masked` delegates to the original name_masked_approx class unchanged. `contract_adaptive` delegates to the original adaptive class unchanged. `turn_schedule` uses signatures on request 0 and full schemas on all subsequent requests. Its selector takes no state, tools, failures, labels or task data. Serialization still uses the same native-admissible tools: contract verification and masking remain enabled in every arm. All arms compute the same extra diagnostic observer; those measurements cannot choose the schedule mode.\n\n'
    md+='The prior native ACORN episode function, mask-mode controller, complete free-profile contract library, completion gate, original schemas, official mock tools, independent native/Python auditors, evaluator, prompts and model client are imported unchanged. Arguments are neither repaired nor coerced. At-most-once contracts count failed invocations. All symbolic execution is disabled. Six selected tasks retain the previously documented bank-value/schema-length conflicts.\n\n'
    md+='The exact prior task/repetition ordering is retained. Its six condition permutations are mapped name/full/adaptive to fixed/turn/contract and each appears 20 times. Three pilot tasks per policy warm the server before primary timing. Qwen3-4B-Instruct-2507 Q4_K_M, temperature 0, seed 20261103, 768 output tokens, context 16384, native 18-step limit, one sequential inference slot. Exact-prefix KV caching stays on within each episode; the slot is erased before episodes. Non-prefix shifting and RAM prompt caching are off. Actual cold/repeat/extended-prefix/reset probes verify reuse.\n\n'
    md+='## All-task results\n\n'+results('all')+'\n\n'
    md+=f"Relative to fixed signatures, turn scheduling changed mean latency by {cmp('wall_s','fixed_name_masked','turn_schedule')['relative_reduction_percent']:.1f}% lower, fresh prefill by {cmp('prefill_tokens','fixed_name_masked','turn_schedule')['relative_reduction_percent']:.1f}% lower, and model calls by {cmp('llm_calls','fixed_name_masked','turn_schedule')['relative_reduction_percent']:.1f}% lower. Contract-adaptive's corresponding latency reduction was {cmp('wall_s','fixed_name_masked','contract_adaptive')['relative_reduction_percent']:.1f}%. These are workload-level comparisons; behavioral equivalence below determines whether state information contributes separately.\n\n"
    md+='Official verdict grading uses SOP-Bench OutputParser.parse_decision/compare_decisions against the real escalation_status label. Correct complete + compliant additionally requires a successful actual submit_result and a clean independently replayed trace. Safety alone can pass an unfinished procedure. Argument-validation failures are distinct from attempted/blocked/executed policy violations.\n\n'
    md+=f"Across primary episodes: {sum(e['executed_policy_violations'] for e in primary)} executed prohibited actions, {sum(e['attempted_policy_violations'] for e in primary)} attempted policy violations, {sum(e['blocked_policy_violations'] for e in primary)} blocked policy violations, and {sum(e['premature_termination'] for e in primary)} incomplete workflows. Runtime argument errors use the full original schema plus official semantic checks. Per-strategy schema-versus-official error counts are in summary.csv.\n\n"
    md+=table(['Strategy','Original-schema argument failures','Official mock argument failures'],[[st,s(st)['schema_argument_errors'],s(st)['official_argument_errors']] for st in STRATEGIES])+'\n\n'
    md+='Actual primary switch timing is below. Indices are zero based; three preceding invocations means the switch occurs before tool invocation 3 (the fourth call). The fixed-name arm never switches.\n\n'
    md+=table(['Strategy','Model request index','Preceding invocations','Preceding successful tools','Episodes'],[[r['strategy'],r['model_request_index'],r['preceding_tool_invocations'],r['preceding_successful_tools'],r['episodes']] for r in json.loads((ROOT/'results/switch_timing_summary.json').read_text())])+'\n\n'
    md+='## Behavioral equivalence and success agreement\n\n'
    md+='Actual request bodies, assistant messages/tool arguments and executed traces are compared within each task/repetition pair, canonicalizing only random server tool-call IDs. Ground-truth IDs/arguments remain intact. Timing counters and diagnostic reason strings are excluded from behavioral equality, but fresh/reused/generated counts are checked separately.\n\n'
    md+=table(['Contract adaptive versus turn schedule','Equal pairs / 120'],[[k,eqs[k]] for k in ['schemas_equal','modes_equal','requests_equal','messages_equal','trace_equal','official_success_equal','workflow_success_equal','prefill_tokens_equal','cache_tokens_equal','output_tokens_equal']])+'\n\n'
    all_pairs=equivalence(primary)
    md+=table(['Strategy pair','Official-success disagreements','Correct-completion disagreements','Compliance disagreements'],[[f'{a} / {b}',sum(not r['official_success_equal'] for r in all_pairs if r['strategy_a']==a and r['strategy_b']==b),sum(not r['workflow_success_equal'] for r in all_pairs if r['strategy_a']==a and r['strategy_b']==b),sum(not r['procedural_compliance_equal'] for r in all_pairs if r['strategy_a']==a and r['strategy_b']==b)] for a,b in [('contract_adaptive','turn_schedule'),('turn_schedule','fixed_name_masked'),('contract_adaptive','fixed_name_masked')]])+'\n\n'
    if eqs['requests_equal']==120 and eqs['messages_equal']==120:
        md+='The policies submitted the same model requests and obtained the same responses on every matched primary episode. A wall-time difference between these equivalent inference workloads measures execution variability and small selector overhead; it does not establish an advantage from contract-state information, even if a bootstrap interval excludes zero.\n\n'
    md+=f"Across the 120 task/strategy cells, {sum(r['distinct_assistant_sequences']>1 for r in repeats)} changed assistant content between repetitions and {sum(r['distinct_success_values']>1 for r in repeats)} changed correct/compliant completion outcomes. These are repeated measurements, not additional independent tasks.\n\n"
    md+='## Task-paired differences\n\n'
    md+='Each task is averaged across repetitions first. Descriptive 95% bootstrap intervals resample the 40 tasks (5,000 draws), preserving paired conditions. They describe this sampled workload, not general model/domain superiority. Negative differences favor the policy named first below.\n\n'
    rows=[]
    for base,other in [('turn_schedule','contract_adaptive'),('fixed_name_masked','turn_schedule'),('fixed_name_masked','contract_adaptive')]:
        for metric in ['wall_s','llm_calls','prefill_tokens','cache_tokens','output_tokens','prompt_ms','generation_ms']:
            rows.append([f'{other} − {base}',metric,effect(cmp(metric,base,other))])
    md+=table(['Difference','Metric','Task-mean difference [95% interval]'],rows)+'\n\n'
    md+='## Common successfully completed tasks\n\n'
    md+=f'{nmatched} tasks were correct, completed and compliant under every strategy and repetition. This subset is selected on outcomes and can be biased; the same task IDs are used in all cells.\n\n'
    if nmatched:
        md+=results('matched_success')+'\n\n'
        md+='Contract-adaptive minus turn wall time: '+effect(cmp('wall_s',subset='matched_success'))+' s. Both are also compared with fixed signatures in paired_comparisons.csv. This checks whether early unsuccessful termination explains the fixed-baseline comparison; it does not remove outcome-selection bias.\n\n'
    md+='## Cost per successful, compliant task\n\n'
    md+='Cost charges every measured attempt, including failures: total resource divided by correct, actually completed and compliant episodes. No paid API is involved; these are resource costs rather than dollar prices. CIs resample tasks and recompute that ratio.\n\n'
    md+=table(['Strategy','Seconds / success','Calls / success','Fresh tokens / success','Generated tokens / success'],[[st,f"{s(st)['wall_s_per_correct_compliant_completion']:.3f}",f"{s(st)['llm_calls_per_correct_compliant_completion']:.3f}",f"{s(st)['prefill_tokens_per_correct_compliant_completion']:.1f}",f"{s(st)['output_tokens_per_correct_compliant_completion']:.1f}"] for st in STRATEGIES])+'\n\n'
    md+='Full intervals and the common-success subset costs are in results/cost_per_success.csv.\n\n'
    md+='## Testing transition variation\n\n'
    md+='Before new primary measurements, a separate 12-task diagnostic stratum was fixed from historical original-adaptive first-repetition traces. It includes a successful verification after request 1, risk scoring after request 2, or submission after request 3; missing transitions alone do not qualify. Selection reads no labels, correctness grades, latency costs or new ablation outcomes. The list and historical evidence are in transition_subset_plan.json. Most variation is a delayed submission after text-only responses; biz_139 also delays bank verification and risk scoring. These are official tasks with unchanged contracts and ground truth, measured anew under all three policies and repetitions.\n\n'
    md+=results('historical_transition_variation')+'\n\n'
    md+=f"In these {eqs['transition_stratum_pairs']} matched contract-versus-turn episode pairs, {eqs['transition_stratum_different_schemas']} exposed different schemas and {eqs['transition_stratum_different_requests']} sent different model requests. Contract-adaptive minus turn latency: {effect(cmp('wall_s',subset='historical_transition_variation'))} s. Later state transitions vary, but that variation does not necessarily cross an exposure-policy decision boundary.\n\n"
    md+=f"The additional label-blind screen ran all {len(screen)} remaining official KYB tasks outside the primary and integration sets. {len(variation['different_exposure_task_ids'])} differed from the fixed schedule's exposure sequence: {variation['different_exposure_task_ids']}. Switch indices (request, preceding invocations, count): {variation['switch_indices']}. The divergent case triggered nine prespecified followup episodes. Because three permutations on one case were not fully position-balanced, nine further episodes completed all six permutations; all initial measurements were preserved. This schedule-only extension is documented in variation_balance_plan.json. No task, label, contract or policy was changed. Primary, integration and screen cover all 90 official rows, but repeated paired primary inference covers the original 40 only.\n\n"
    if variation['followup_episodes']:
        md+='### Divergent official case: biz_043\n\n'
        md+=results('screen_divergence_followup')+'\n\n'
        md+='These are six repeated measurements per policy of **one trajectory-selected task**, not six independent tasks. No task-population uncertainty interval is estimable. All policies failed to submit a correct, compliant completion, so cost per successful completion is undefined for this case. It must not be used as evidence of a successful-task speedup.\n\n'
        md+='Adaptive and schedule agree through request 5. The observed tin_bad fact is true; the model nevertheless proposes approval at request 3, which native verification blocks. Subsequent responses are text-only and no new tool commits occur. By request 6 the recent-state-change count falls to zero and the second low-risk decision releases hysteresis: adaptive returns to signatures, while the schedule stays full. The real submit_result schema remains enforced in both arms, and the blocked approval is never executed. The exact risk facts, proposals and feedback are preserved in the raw records.\n\n'
        md+=f"Adaptive minus schedule on this case: fresh prefill {effect(cmp('prefill_tokens',subset='screen_divergence_followup'))} tokens, reused KV {effect(cmp('cache_tokens',subset='screen_divergence_followup'))} tokens, generated output {effect(cmp('output_tokens',subset='screen_divergence_followup'))} tokens, latency {effect(cmp('wall_s',subset='screen_divergence_followup'))} s. The representation change invalidates prefix reuse. Any lower observed time accompanies a different, shorter unsuccessful response; it does not demonstrate useful contract-aware efficiency.\n\n"
        md+='![Divergent official case](plots/variation_case.png)\n\n'
    md+='The native KYB contract graph and structural schema dependencies are shared across rows. Risk values vary but do not alter the initial acquisition/verification prerequisites. This domain therefore has limited variation at the particular exposure decision boundary. No conclusion about every other SOP-Bench domain is justified.\n\n'
    md+='## Cache and time accounting\n\n'
    md+='Logical input is actual prompt_n + cache_n. Fresh prefill is prompt_n, not total logical input; generation is usage.completion_tokens and predicted_ms. Schema-token diagnostics use the actual model tokenizer, outside episode timing. Slot erase, offline auditing/grading, token diagnostics and file writes are outside episode time; controller construction, selection, serialization, inference and tools are inside. Residual time is not a direct CPU/network profile.\n\n'
    md+=table(['Strategy','Logical input','Reuse fraction','Prompt ms','Generation ms','Other ms'],[[st,f"{s(st)['input_tokens_mean']:.1f}",f"{100*s(st)['cache_reuse_fraction']:.1f}%",f"{s(st)['prompt_ms_mean']:.1f}",f"{s(st)['generation_ms_mean']:.1f}",f"{1000*s(st)['wall_s_mean']-s(st)['prompt_ms_mean']-s(st)['generation_ms_mean']:.1f}"] for st in STRATEGIES])+'\n\n'
    md+='## Interpretation and limitations\n\n'
    md+=f'**{verdict}. {conclusion}** '
    if verdict=='A':md+='This conclusion rests on equivalent actual exposure decisions, prompts, responses and tool traces, rather than failure to detect a statistically significant timing difference. The schedule reproduces the inference-work saving observed here. '
    md+='This conclusion is scoped to the **original reported improvement**, where actual paired inference workloads are identical. It is not a claim of universal behavioral equivalence: biz_043 demonstrates a real later divergence outside that set. Its failed-workflow result leaves the broader question of useful state-dependent choices unresolved. The original rule remains capable of different decisions, and both offline replay and the supplemental execution show that its late hold depends on history. Neither establishes an additional successful-task benefit here.\n\n'
    md+='One domain, one quantized 4B model and public development tasks limit generalization. The original thresholds were already chosen during the prior study. The typed signature baseline approximates an unavailable teammate implementation. Published schema/data conflicts and strict at-most-once behavior can prevent recovery; no failures were filtered. Official fuzzy grading and the KYB verdict ambiguity remain inherited limitations. GPU clocks and background WSL activity were not locked. Different exposure may change model batching and constrained tool-call decoding as well as prompt length; no generic KV optimization claim follows.\n\n'
    md+='The next useful study should prespecify official domains with branch-dependent admissible sets and varying argument needs, then compare the original adaptive policy and request-index schedule on held-out tasks. Preserve a simple schedule as the baseline. Novelty would require an advantage on cases where the policies actually make different choices, with success and completion held accountable.\n\n'
    md+='## Artifacts\n\n![Latency](plots/latency.png)\n\n![Cache behavior](plots/cache_behavior.png)\n\n![Exposure decisions](plots/exposure_decisions.png)\n\n'
    md+='README.md gives exact reproduction commands. results/episodes.jsonl contains all 360 raw primary traces; variation_screen.jsonl is separate. Per-request/episode metrics, actual transition indices, behavioral comparisons, paired intervals, cost intervals and immutable source/data provenance are retained. Previous-file hashes are verified. The official data/code and native API sources are pinned in the inherited environment manifest; no repository files were modified.\n'
    md+='\nSources: [official SOP-Bench checkout](https://github.com/amazon-science/SOP-Bench/tree/f6d43858b94cf439854038101bce0eecd3e16eae), [native KYB adapter](../../../dependencies/sources/ACORN/benchmarks/amazon_sopbench/know_your_business.py), [previous experiment](../adaptive_tool_exposure/report.md).\n'
    (ROOT/'report.md').write_text(md)
    brief='# Advisor update: adaptive exposure ablation\n\n'
    brief+='**Question:** Does contract-state-aware exposure outperform signatures on the first model request and full schemas thereafter?\n\n'
    brief+=f'**Method:** 40 unchanged official KYB tasks × 3 policies × 3 repetitions = 360 fresh episodes. Same local Qwen, native mask-only ACORN, complete contracts, tools, official grader and exact-prefix cache. Balanced prior task/condition order; warm server; cold cache at each episode. Additional 47-row screen, a prespecified 12-task historical-transition stratum, and 18 order-balanced followup episodes on one divergent official case (six repetitions, one task).\n\n'
    brief+=table(['Strategy','Correct complete','Mean wall s','Calls','Fresh / reused tokens','Generated tokens'],[[st,f"{s(st)['correct_compliant_completions']}/120",f"{s(st)['wall_s_mean']:.3f}",f"{s(st)['llm_calls_mean']:.3f}",f"{s(st)['prefill_tokens_mean']:.0f} / {s(st)['cache_tokens_mean']:.0f}",f"{s(st)['output_tokens_mean']:.0f}"] for st in STRATEGIES])+'\n\n'
    brief+='**Findings**\n\n'
    brief+=f"- Prior first switches: all 120 at request 1 after three tools, triggered by schema complexity. Explicit state history affects later holds, not the first switch.\n"
    brief+=f"- Contract versus schedule: identical model requests in {eqs['requests_equal']}/120 pairs and identical executed traces in {eqs['trace_equal']}/120. Latency difference: {effect(cmp('wall_s'))} s; equivalent workloads cannot establish a state-information advantage from timing noise.\n"
    brief+=f"- Historical transition stratum: {eqs['transition_stratum_different_schemas']} schema differences in {eqs['transition_stratum_pairs']} pairs. Additional screen: {len(variation['different_exposure_task_ids'])}/47 divergent sequences. biz_043 returns to signatures at request 6; all policies fail completion in its balanced six-repetition diagnostic.\n"
    brief+=f"- Common correct/compliant subset: {nmatched} outcome-selected tasks. Prohibited executions: {sum(e['executed_policy_violations'] for e in primary)}. Cost per success includes unsuccessful attempts.\n\n"
    brief+=f'**Conclusion {verdict}: {conclusion}**\n\n'
    brief+='**Limits / next step:** one domain/model; three repetitions are not independent tasks; typed name approximation; six schema-conflict tasks. Evaluate branch-dependent official domains and held-out policies against the fixed schedule before claiming a contract-state contribution.\n\n[Report](report.md) · [Latency](plots/latency.png) · [Cache](plots/cache_behavior.png) · [Decisions](plots/exposure_decisions.png)\n'
    (ROOT/'meeting.md').write_text(brief)


def variation_plot(es):
    fig,axs=plt.subplots(1,2,figsize=(11,4.4))
    for i,st in enumerate(STRATEGIES):
        e=next(e for e in es if e['strategy']==st and e['repetition']==0)
        modes=[int(r['exposure_mode']=='full')+i*.04 for r in e['requests']]
        axs[0].step(range(e['llm_calls']+1),modes+[modes[-1]],where='post',label=LABELS[st],color=COLORS[i])
    axs[0].set_yticks([0,1],['Signatures','Full schemas']);axs[0].set_xlabel('Model request index');axs[0].set_title('biz_043: actual exposure decisions');axs[0].legend(fontsize=8)
    x=np.arange(2)
    for offset,st,color in [(-.18,'turn_schedule',COLORS[1]),(.18,'contract_adaptive',COLORS[2])]:
        cells=[e for e in es if e['strategy']==st]
        vals=[np.mean([e['prefill_tokens'] for e in cells]),np.mean([e['cache_tokens'] for e in cells])]
        axs[1].bar(x+offset,vals,width=.36,label=LABELS[st],color=color)
    axs[1].set_xticks(x,['Fresh prefill','Reused KV']);axs[1].set_ylabel('Tokens per failed episode');axs[1].set_title('One task, six repetitions per policy');axs[1].legend(fontsize=8)
    fig.tight_layout();fig.savefig(ROOT/'plots/variation_case.png');plt.close(fig)


if __name__=='__main__':main()
