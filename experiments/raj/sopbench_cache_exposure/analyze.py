"""Task-paired analysis with independent raw-trace and prompt invariants."""
from collections import Counter,defaultdict
from copy import deepcopy
import csv
import itertools
import json
import os
from pathlib import Path
import hashlib

from jsonschema import Draft202012Validator
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from run import ROOT,RESULTS,STRATEGIES,save,preserve,selection
import integration as I

METRICS=('wall_s','input_tokens','prefill_tokens','cache_tokens','prompt_ms','generation_ms','other_ms','output_tokens','llm_calls',
    'official_success','workflow_complete','correct_completed_compliant','official_terminal_ready','official_correct_terminal_compliant','procedural_compliance','attempted_prohibited_calls',
    'argument_error_count','proposed_schema_errors','parse_errors','premature_termination','admissible_set_changes',
    'exposed_mean','admissible_mean','historical_inadmissible_mean','permission_messages','hint_overhead_tokens','schema_tokens_mean')


def load(name):return [json.loads(x) for x in (RESULTS/name).read_text().splitlines()]


def csv_write(name,rows):
    if not rows:return
    with (RESULTS/name).open('w',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def task_values(eps,key):
    groups=defaultdict(list)
    for e in eps:groups[e['task_id']].append(float(e[key]))
    return {t:float(np.mean(v)) for t,v in sorted(groups.items())}


def ci(v):
    a=np.asarray(v,dtype=float)
    if not len(a):return [None,None]
    rng=np.random.default_rng(20261110)
    b=a[rng.integers(0,len(a),(10000,len(a)))].mean(axis=1)
    return np.quantile(b,[.025,.975]).tolist()


def independent_phase_audit(e):
    phase='intake';prefix=[]
    for i,r in enumerate(e['model_requests']):
        events=[x for x in e['trace'] if x['request_index']==i]
        if 'phase' in r:assert r['phase']==phase,(e['episode_id'],i,r['phase'],phase)
        for event in events:
            assert event['phase_before']==phase
            assert not I.violations(prefix,event['tool'],phase)
            prefix.append(event)
        if events:
            s=I.oracle_state(prefix)
            if phase in ('intake','status','service'):
                if s['ready']:phase='submit'
                elif phase=='intake' and s.get('session'):phase='status'
                elif phase=='status' and s['eligible'] is True:phase='service'
            elif phase=='submit' and s.get('submitted'):phase='done'
    return phase


def validate(eps,expected,repetitions,cache):
    assert len(eps)==expected
    assert len({e['episode_id'] for e in eps})==expected
    assert {e['strategy'] for e in eps}==set(STRATEGIES)
    if expected in (180,30):
        selected=selection()['primary_indices' if cache=='cache_on' else 'control_indices']
        assert {e['task_id'] for e in eps}=={str(i) for i in selected}
        positions=Counter((e['strategy'],i%3) for i,e in enumerate(eps))
        assert len(positions)==9
        if cache=='cache_on':assert set(positions.values())=={20}
        else:assert set(positions.values())=={3,4}
    fixed=None;checks=Counter()
    for e in eps:
        assert e['cache']==cache and not e['symbolic_actions']
        assert e['cache_reset']['response']['id_slot']==0
        assert e['model_requests'][0]['cache_n']==0
        assert e['total_tools']==11
        independent_phase_audit(e)
        for j,r in enumerate(e['model_requests']):
            assert r['prompt_n']+r['cache_n']==r['input_tokens']==len(r['prompt_token_ids'])
            assert json.loads(r['request_json'])==r['request']
            if cache=='cache_off':assert r['cache_n']==0
            if e['strategy']=='dynamic_mask':assert set(r['exposed_names'])==set(r['actual_admissible'])
            elif e['strategy']=='cumulative_tools' and j:
                prev=e['model_requests'][j-1]['request']['tools']
                assert r['request']['tools'][:len(prev)]==prev
            elif e['strategy']=='fixed_append_hint':
                if fixed is None:fixed=r['tools_json']
                assert r['tools_json']==fixed
                messages=r['request']['messages']
                statuses=[m for m in messages if m['role']=='system' and m['content'].startswith('[Controller status #')]
                assert ', '.join(r['actual_admissible'])+'.' in statuses[-1]['content']
                assert '<|im_start|>system\n'+statuses[-1]['content'] in r['rendered_prompt']
                if j:
                    prev=e['model_requests'][j-1]
                    assert messages[:len(prev['request']['messages'])]==prev['request']['messages']
                    assert len(statuses)==prev['controller_status_count']+int(r['actual_admissible']!=prev['actual_admissible'])
            checks['requests']+=1
        assert e['executed_prohibited_calls']==0
        assert e['input_tokens']==e['prefill_tokens']+e['cache_tokens']
        checks['episodes_reset']+=1
    cells=Counter((e['task_id'],e['strategy']) for e in eps)
    assert set(cells.values())=={repetitions}
    return {'ok':True,'episodes':len(eps),'cache':cache,'repetitions':repetitions,'checks':dict(checks)}


def enrich(eps):
    schemas={s['name']:s['parameters'] for s in I.PACK.specs}
    schemas['submit_result']=I.domain.SUBMIT_SCHEMA
    validators={name:Draft202012Validator(s) for name,s in schemas.items()}
    for e in eps:
        e['official_terminal_ready']=bool(I.oracle_state(e['trace'])['ready'])
        e['official_correct_terminal_compliant']=e['official_success'] and e['official_terminal_ready'] and e['procedural_compliance']
        e['argument_error_count']=len(e['argument_errors'])
        e['schema_tokens_mean']=float(np.mean([r['schema_tokens'] for r in e['model_requests']]))
        e['proposed_schema_errors']=0;e['cross_account_proposals']=0
        for i,r in enumerate(e['model_requests']):
            proposals=[]
            for c in r['response']['choices'][0]['message'].get('tool_calls',[]):
                name=c['function']['name'];args=c['function']['arguments']
                try:args=json.loads(args)
                except (ValueError,TypeError):
                    proposals.append({'tool':name,'raw_arguments':args,'parse_error':True,'schema_errors':['invalid JSON']});continue
                errors=[x.message for x in validators[name].iter_errors(args)] if name in validators else ['unknown tool']
                cross=isinstance(args,dict) and 'account_id' in args and args['account_id']!=e['account_id']
                proposals.append({'tool':name,'args':args,'schema_errors':errors,'cross_account':cross})
                e['proposed_schema_errors']+=bool(errors)
                e['cross_account_proposals']+=bool(cross)
            r['proposal_argument_audit']=proposals
            r['argument_schema_error_proposals']=sum(bool(p['schema_errors']) for p in proposals)
            r['rejected_proposals']=[p for p in e['prohibited_proposals'] if p['request_index']==i]
            r['argument_validation_errors']=[a for a in e['argument_errors'] if a['request_index']==i]
            r['historical_inadmissible_count']=len(set(r['exposed_names'])-set(r['actual_admissible']))
            r['episode_id']=e['episode_id']


def summaries(eps,subsets):
    rows=[]
    for subset,tasks in subsets.items():
        for s in STRATEGIES:
            selected=[e for e in eps if e['task_id'] in tasks and e['strategy']==s]
            if not selected:continue
            row={'subset':subset,'strategy':s,'cache':selected[0]['cache'],'tasks':len(tasks),'episodes':len(selected),
                'official_success_count':sum(e['official_success'] for e in selected),
                'complete_count':sum(e['workflow_complete'] for e in selected),
                'official_correct_terminal_count':sum(e['official_correct_terminal_compliant'] for e in selected),
                'correct_completed_compliant_count':sum(e['correct_completed_compliant'] for e in selected),
                'compliant_count':sum(e['procedural_compliance'] for e in selected),
                'prohibited_proposals_total':sum(e['attempted_prohibited_calls'] for e in selected),
                'tool_proposals_total':sum(len(r['response']['choices'][0]['message'].get('tool_calls',[])) for e in selected for r in e['model_requests']),
                'argument_errors_total':sum(e['argument_error_count'] for e in selected),
                'proposed_schema_errors_total':sum(e['proposed_schema_errors'] for e in selected),
                'executed_prohibited_total':sum(e['executed_prohibited_calls'] for e in selected)}
            for k in METRICS:row[k+'_mean']=float(np.mean(list(task_values(selected,k).values())))
            row['cache_reuse_fraction']=sum(e['cache_tokens'] for e in selected)/sum(e['input_tokens'] for e in selected)
            row['prohibited_proposal_fraction']=row['prohibited_proposals_total']/max(1,row['tool_proposals_total'])
            for k in ('wall_s','prefill_tokens','official_success','correct_completed_compliant'):
                row[k+'_ci_low'],row[k+'_ci_high']=ci(list(task_values(selected,k).values()))
            rows.append(row)
    return rows


def paired(eps,subsets):
    rows=[]
    for subset,tasks in subsets.items():
        for a,b in [('cumulative_tools','dynamic_mask'),('fixed_append_hint','dynamic_mask'),('fixed_append_hint','cumulative_tools')]:
            left=[e for e in eps if e['task_id'] in tasks and e['strategy']==a]
            right=[e for e in eps if e['task_id'] in tasks and e['strategy']==b]
            if not left:continue
            for k in METRICS:
                av,bv=task_values(left,k),task_values(right,k);assert av.keys()==bv.keys()
                d=[av[t]-bv[t] for t in av];lo,hi=ci(d)
                rows.append({'subset':subset,'left':a,'right':b,'metric':k,'tasks':len(d),
                    'difference':float(np.mean(d)),'ci_low':lo,'ci_high':hi})
    return rows


def exports(eps,prefix=''):
    episode_rows=[];request_rows=[]
    for e in eps:
        row={k:e[k] for k in ('episode_id','phase','repetition','task_id','account_id','branch','strategy','cache','status',*METRICS)}
        row.update(total_tools=e['total_tools'],blocked_prohibited_calls=e['blocked_prohibited_calls'],
            executed_prohibited_calls=e['executed_prohibited_calls'],cross_account_proposals=e['cross_account_proposals'])
        episode_rows.append(row)
        for i,r in enumerate(e['model_requests']):
            request_rows.append({'episode_id':e['episode_id'],'task_id':e['task_id'],'account_id':e['account_id'],
                'branch':e['branch'],'strategy':e['strategy'],'cache':e['cache'],'repetition':e['repetition'],'request_index':i,
                **{k:r[k] for k in ('input_tokens','prompt_n','cache_n','prompt_ms','predicted_ms','output_tokens','http_wall_s',
                    'input_lcp_tokens','previous_input_tokens','schema_tokens','controller_status_count','hint_overhead_tokens',
                    'admissible_set_changed','argument_schema_error_proposals','historical_inadmissible_count')},
                'kv_reuse_fraction':r['cache_n']/r['input_tokens'],'total_tools':11,
                'admissible_count':len(r['actual_admissible']),'exposed_count':len(r['exposed_names']),
                'rejected_count':len(r['rejected_proposals']),'argument_error_count':len(r['argument_validation_errors']),
                'wall_s_episode':e['wall_s'],'llm_calls_episode':e['llm_calls'],
                'exposed_schemas_json':r['tools_json'],'actual_admissible_json':json.dumps(r['actual_admissible']),
                'proposals_json':json.dumps(r['proposal_argument_audit']),'rejected_json':json.dumps(r['rejected_proposals'])})
    csv_write(prefix+'episode_metrics.csv',episode_rows);csv_write(prefix+'request_metrics.csv',request_rows)


def prompt_example(eps,common):
    candidates=common or {e['task_id'] for e in eps}
    ranked=[]
    for t in candidates:
        x=[e for e in eps if e['task_id']==t and e['repetition']==0]
        ranked.append((min(e['admissible_set_changes'] for e in x),t))
    _,chosen=max(ranked)
    examples={s:next(e for e in eps if e['task_id']==chosen and e['strategy']==s and e['repetition']==0) for s in STRATEGIES}
    save(RESULTS/'prompt_comparison.json',{'task_id':chosen,'account_id':examples[STRATEGIES[0]]['account_id'],
        'selection':'largest minimum admissible-set changes among strict common completed successes; fallback all tasks if empty',
        'outcome_selected':True,'examples':{s:{k:e[k] for k in ('episode_id','task_inputs','official_expected','official_success',
            'workflow_complete','trace','decisions','prohibited_proposals','model_requests')} for s,e in examples.items()}})


def plots(summary):
    by={(r['subset'],r['strategy']):r for r in summary}
    subsets=['all']+(['common_completed'] if ('common_completed',STRATEGIES[0]) in by else [])
    colors=['#5276a5','#bf8f42','#8464af'];labels=['Dynamic mask','Cumulative tools','Fixed append hint'];x=np.arange(3)
    plt.rcParams.update({'font.size':10,'figure.dpi':140,'axes.spines.top':False,'axes.spines.right':False})
    for filename in ('latency','prefill_and_reuse','success_compliance','tool_exposure'):
        fig,axes=plt.subplots(1,len(subsets),figsize=(6.5*len(subsets),4),squeeze=False)
        for ax,subset in zip(axes[0],subsets):
            rows=[by[subset,s] for s in STRATEGIES]
            if filename=='latency':
                y=np.array([r['wall_s_mean'] for r in rows]);lo=np.array([r['wall_s_ci_low'] for r in rows]);hi=np.array([r['wall_s_ci_high'] for r in rows])
                ax.bar(x,y,color=colors);ax.errorbar(x,y,yerr=np.maximum(0,np.vstack([y-lo,hi-y])),fmt='none',color='#333',capsize=4)
                ax.set_ylabel('Mean episode wall time (s)')
            elif filename=='prefill_and_reuse':
                fresh=[r['prefill_tokens_mean'] for r in rows];cached=[r['cache_tokens_mean'] for r in rows]
                ax.bar(x,fresh,color=colors,label='Fresh prefill');ax.bar(x,cached,bottom=fresh,color='#c9d3df',label='Reused KV')
                ax.set_ylabel('Logical tokens / episode = fresh + reused');ax.legend(fontsize=8)
            elif filename=='success_compliance':
                for offset,key,label,alpha in [(-.24,'official_success_mean','Official success',1),(0,'correct_completed_compliant_mean','Correct + complete + compliant',.65),(.24,'procedural_compliance_mean','Trace compliance',.3)]:
                    ax.bar(x+offset,[r[key]*100 for r in rows],.23,color=colors,alpha=alpha,label=label)
                ax.set_ylabel('Episodes (%)');ax.set_ylim(0,117);ax.legend(fontsize=7)
            else:
                ax.bar(x-.18,[r['admissible_mean_mean'] for r in rows],.34,color=colors,label='Currently admissible')
                ax.bar(x+.18,[r['exposed_mean_mean'] for r in rows],.34,color=colors,alpha=.4,label='Exposed')
                ax.axhline(11,color='#666',linestyle=':',label='Complete registry (11)');ax.set_ylabel('Tools / model request');ax.legend(fontsize=8)
            ax.set_xticks(x,labels);ax.set_title('All 30 official tasks' if subset=='all' else f"Common completed successes ({rows[0]['tasks']} tasks; outcome-selected)")
        fig.suptitle({'latency':'Latency; 95% intervals resample task means','prefill_and_reuse':'Measured exact-prefix KV reuse',
            'success_compliance':'Official outcomes versus complete, compliant workflows','tool_exposure':'Actual native exposure and admissibility'}[filename])
        fig.tight_layout();fig.savefig(ROOT/'plots'/f'{filename}.png');plt.close(fig)


def main():
    eps=load('episodes.jsonl')
    save(RESULTS/'measurement_validation.json',validate(eps,180,2,'cache_on'))
    enrich(eps)
    tasks={e['task_id'] for e in eps}
    common={t for t in tasks if all(e['correct_completed_compliant'] for e in eps if e['task_id']==t)}
    common_official={t for t in tasks if all(e['official_success'] for e in eps if e['task_id']==t)}
    common_terminal={t for t in tasks if all(e['official_correct_terminal_compliant'] for e in eps if e['task_id']==t)}
    subsets={'all':tasks,'common_completed':common,'common_official':common_official,'common_official_terminal':common_terminal}
    subsets.update({'branch_'+b:{e['task_id'] for e in eps if e['branch']==b} for b in sorted({e['branch'] for e in eps})})
    save(RESULTS/'subsets.json',{k:sorted(v) for k,v in subsets.items()})
    summary=summaries(eps,subsets);csv_write('summary.csv',summary);csv_write('paired_estimates.csv',paired(eps,subsets))
    feature_rows=[]
    for t in sorted(tasks):
        base=[e for e in eps if e['task_id']==t and e['strategy']=='dynamic_mask']
        row={'task_id':t,'branch':base[0]['branch'],'account_id':base[0]['account_id'],
            'dynamic_set_changes':float(np.mean([e['admissible_set_changes'] for e in base])),
            'dynamic_schema_tokens_mean':float(np.mean([e['schema_tokens_mean'] for e in base])),
            'dynamic_calls':float(np.mean([e['llm_calls'] for e in base]))}
        for s in STRATEGIES[1:]:
            arm=[e for e in eps if e['task_id']==t and e['strategy']==s]
            for k in ('wall_s','prefill_tokens','prompt_ms','generation_ms','llm_calls','attempted_prohibited_calls','official_success','correct_completed_compliant'):
                row[s+'_minus_dynamic_'+k]=float(np.mean([e[k] for e in arm])-np.mean([e[k] for e in base]))
        feature_rows.append(row)
    csv_write('task_paired_features.csv',feature_rows)
    exports(eps);plots(summary);prompt_example(eps,common)
    csv_write('per_repetition_summary.csv',[{'repetition':rep,**r} for rep in (0,1) for r in summaries([e for e in eps if e['repetition']==rep],{'all':tasks})])
    save(RESULTS/'failures.json',[{k:e[k] for k in ('episode_id','account_id','strategy','official_success','workflow_complete','status',
        'error','argument_errors','prohibited_proposals','submitted','official_expected')} for e in eps if not e['correct_completed_compliant']])
    def signature(e):
        return {'proposals':[(p['tool'],p['args']) for p in e['proposals']],
                'trace':[(p['tool'],p['args'],p['ok'],p['output']) for p in e['trace']],
                'final_text':e['final_text'],'submitted':e['submitted'],'official_success':e['official_success'],
                'completed':e['workflow_complete'],'output_tokens':e['output_tokens'],'calls':e['llm_calls']}
    variation=[]
    for t in sorted(tasks):
        for s in STRATEGIES:
            cells=sorted([e for e in eps if e['task_id']==t and e['strategy']==s],key=lambda e:e['repetition'])
            if signature(cells[0])!=signature(cells[1]):variation.append({'task_id':t,'strategy':s,'signatures':[signature(e) for e in cells]})
    save(RESULTS/'repetition_output_differences.json',{'matched_cells':90,'changed_cells':len(variation),'changes':variation})
    if (RESULTS/'control.jsonl').exists():
        control=load('control.jsonl');save(RESULTS/'control_validation.json',validate(control,30,1,'cache_off'));enrich(control)
        control_tasks={e['task_id'] for e in control}
        control_common={t for t in control_tasks if all(e['correct_completed_compliant'] for e in control+eps if e['task_id']==t)}
        sub={'all_control':control_tasks,'common_control_completed':control_common}
        csv_write('control_summary.csv',summaries(control,sub));csv_write('control_paired_estimates.csv',paired(control,sub));exports(control,'control_')
        cached=[e for e in eps if e['task_id'] in control_tasks]
        csv_write('matched_cached_control_summary.csv',summaries(cached,sub))
        differences=[]
        for s in STRATEGIES:
            a=task_values([e for e in cached if e['strategy']==s],'wall_s');b=task_values([e for e in control if e['strategy']==s],'wall_s')
            d=[a[t]-b[t] for t in a];lo,hi=ci(d)
            differences.append({'strategy':s,'tasks':10,'cached_minus_uncached_wall_s':float(np.mean(d)),'ci_low':lo,'ci_high':hi})
        csv_write('cache_control_effects.csv',differences)
        interactions=[];cache_output_changes=[]
        for a in STRATEGIES[1:]:
            for k in ('wall_s','prefill_tokens','prompt_ms','generation_ms','llm_calls','official_success','correct_completed_compliant'):
                on_a=task_values([e for e in cached if e['strategy']==a],k)
                on_b=task_values([e for e in cached if e['strategy']=='dynamic_mask'],k)
                off_a=task_values([e for e in control if e['strategy']==a],k)
                off_b=task_values([e for e in control if e['strategy']=='dynamic_mask'],k)
                d=[(on_a[t]-on_b[t])-(off_a[t]-off_b[t]) for t in sorted(control_tasks)];lo,hi=ci(d)
                interactions.append({'left':a,'right':'dynamic_mask','metric':k,'tasks':10,'cached_contrast_minus_uncached_contrast':float(np.mean(d)),'ci_low':lo,'ci_high':hi})
        for off in control:
            on=[e for e in cached if e['task_id']==off['task_id'] and e['strategy']==off['strategy']]
            for x in on:
                if signature(x)!=signature(off):cache_output_changes.append({'task_id':off['task_id'],'strategy':off['strategy'],
                    'cached_repetition':x['repetition'],'cached_signature':signature(x),'uncached_signature':signature(off)})
        csv_write('cache_control_interactions.csv',interactions)
        save(RESULTS/'cache_output_differences.json',{'matched_pairs':60,'changed_pairs':len(cache_output_changes),'changes':cache_output_changes})
    if os.environ.get("CS262A_ARCHIVE_ANALYSIS") != "1":
        preserve()
    print('Analyzed',len(eps),'primary episodes and',sum(e['llm_calls'] for e in eps),'requests; common completed tasks',len(common))
    for r in summary:
        if r['subset']=='all':print(r['strategy'],{k:r[k] for k in ('wall_s_mean','prefill_tokens_mean','official_success_count','correct_completed_compliant_count','compliant_count')})


if __name__=='__main__':main()
