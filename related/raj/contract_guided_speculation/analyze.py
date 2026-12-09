"""Audit live equivalence, issue safety and prediction controls, then paired estimates."""
from collections import Counter,defaultdict
from copy import deepcopy
import csv
import json
import os
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from run import ROOT,RESULTS,save,preserve,signature
from engine import CONDITIONS,canonical
import domain

METRICS=('wall_s','task_success','procedural_compliance','speculative_calls','speculation_hits','wasted_calls',
    'prediction_count','correct_predictions','blocked_speculations','filtered_candidates',
    'attempted_issued_policy_violations','issued_policy_violations','attempted_committed_policy_violations',
    'committed_policy_violations','physical_calls','physical_read_calls','physical_write_calls','tool_service_s',
    'speculative_service_s','wasted_service_s','read_wait_s','discard_wait_s','write_s','planning_s','guard_probe_s',
    'llm_calls','input_tokens','output_tokens','prefill_tokens','cache_tokens','prompt_ms','generation_ms',
    'model_http_s','critical_other_s')
LABELS=['Sequential','Naive','Contract-guided','Oracle','Result-aware control']
COLORS=['#5276a5','#bf8f42','#609a78','#8464af','#b46469']


def load(name):return [json.loads(s) for s in (RESULTS/name).read_text().splitlines()]


def csv_write(name,rows):
    if not rows:return
    with (RESULTS/name).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def ci(values):
    a=np.array(values,dtype=float)
    if not len(a):return [None,None]
    rng=np.random.default_rng(20261117)
    boot=a[rng.integers(0,len(a),(10000,len(a)))].mean(axis=1)
    return np.quantile(boot,[.025,.975]).tolist()


def task_values(es,key):
    grouped=defaultdict(list)
    for e in es:grouped[e['task_id']].append(float(e[key]))
    return {t:float(np.mean(v)) for t,v in sorted(grouped.items())}


def audit(episodes):
    checks=Counter()
    refs={w:{e['task_id']:e for e in load(f'{w}_references.jsonl')} for w in ('original','extended')}
    for e in episodes:
        assert e['behavior_preserved'] and signature(e)==signature(refs[e['workflow']][e['task_id']])
        assert e['error'] is None
        assert e['issued_policy_violations']==e['committed_policy_violations']==0
        assert e['physical_calls']==len(e['executed_trace'])+e['wasted_calls']
        assert e['wasted_calls']==e['speculative_calls']-e['speculation_hits']
        assert e['speculation_hits']==sum(bool(a.get('reused')) for a in e['attempts'])
        assert e['physical_write_calls']==sum(x['tool'] in domain.WRITES for x in e['executed_trace'])
        assert all(x['tool'] in domain.READS for x in e['physical_trace'] if x['speculative'])
        assert len({s['request_index'] for s in e['speculations'] if s['issued']})==e['speculative_calls']
        assert e['model_requests'][0]['cache_n']==0
        assert e['cache_reset']['response']['id_slot']==0
        assert e['input_tokens']==e['prefill_tokens']+e['cache_tokens']
        for r in e['model_requests']:
            assert json.loads(r['request_json'])==r['request']
            assert r['prompt_n']+r['cache_n']==r['input_tokens']
        for i,x in enumerate(e['physical_trace']):
            assert not domain.proposal_violations(e['physical_trace'][:i],x['tool'],e['workflow'])
            assert x['completed_at']>=x['started_at']>=x['issued_at']
        checks['episodes']+=1;checks['live_model_requests']+=e['llm_calls']
        checks['speculative_reads']+=e['speculative_calls'];checks['exact_result_reuses']+=e['speculation_hits']
        checks['behavior_equivalence']+=1
    by={(e['workflow'],e['task_id'],e['read_latency_ms'],e['repetition'],e['condition']):e for e in episodes}
    matched=[]
    for e in episodes:
        if e['condition']!='contract_guided' or e['workflow']!='extended':continue
        other=by[(e['workflow'],e['task_id'],e['read_latency_ms'],e['repetition'],'result_aware_parallel')]
        def tape(x):return [(s['request_index'],s['prediction'],s['hit']) for s in x['speculations'] if s['issued']]
        assert tape(e)==tape(other),(e['episode_id'],tape(e),tape(other))
        assert e['speculative_calls']==other['speculative_calls'] and e['wasted_calls']==other['wasted_calls']
        matched.append({'task_id':e['task_id'],'read_latency_ms':e['read_latency_ms'],'repetition':e['repetition'],
            'guided_episode_id':e['episode_id'],'control_episode_id':other['episode_id'],
            'identical_issued_predictions':True,'identical_hits_and_waste':True})
    csv_write('prediction_control_validation.csv',matched)
    return {'ok':True,'checks':dict(checks),'accuracy_matched_control_pairs':len(matched),
            'all_issued_and_committed_traces_compliant':True,'all_live_behaviors_match_sequential_reference':True}


def summaries(episodes):
    rows=[]
    for workflow in ('original','extended'):
        for latency in sorted({e['read_latency_ms'] for e in episodes if e['workflow']==workflow}):
            for c in CONDITIONS:
                es=[e for e in episodes if e['workflow']==workflow and e['read_latency_ms']==latency and e['condition']==c]
                if not es:continue
                row={'workflow':workflow,'read_latency_ms':latency,'condition':c,'tasks':len({e['task_id'] for e in es}),
                    'episodes':len(es),'repetitions':len({e['repetition'] for e in es}),
                    'success_count':sum(e['task_success'] for e in es),'compliant_count':sum(e['procedural_compliance'] for e in es),
                    'issued_total':sum(e['speculative_calls'] for e in es),'hits_total':sum(e['speculation_hits'] for e in es),
                    'wasted_total':sum(e['wasted_calls'] for e in es),'predicted_total':sum(e['prediction_count'] for e in es),
                    'correct_predictions_total':sum(e['correct_predictions'] for e in es),
                    'issued_violations_total':sum(e['issued_policy_violations'] for e in es),
                    'committed_violations_total':sum(e['committed_policy_violations'] for e in es)}
                for k in METRICS:row[k+'_mean']=float(np.mean(list(task_values(es,k).values())))
                row['hit_rate_issued']=row['hits_total']/row['issued_total'] if row['issued_total'] else None
                row['prediction_accuracy']=row['correct_predictions_total']/row['predicted_total'] if row['predicted_total'] else None
                row['waste_fraction']=row['wasted_total']/row['issued_total'] if row['issued_total'] else None
                row['wall_s_ci_low'],row['wall_s_ci_high']=ci(list(task_values(es,'wall_s').values()))
                rows.append(row)
    return rows


def paired(episodes):
    rows=[]
    subsets={'all':{e['task_id'] for e in episodes},
        'faq_requested':{e['task_id'] for e in episodes if e['group']=='lookup_faq'},
        'no_faq':{e['task_id'] for e in episodes if e['workflow']=='extended' and e['group']!='lookup_faq'}}
    comparisons=[(c,'sequential') for c in CONDITIONS if c!='sequential']+[
        ('contract_guided','naive'),('contract_guided','result_aware_parallel'),('contract_guided','oracle')]
    for workflow in ('original','extended'):
        for latency in sorted({e['read_latency_ms'] for e in episodes if e['workflow']==workflow}):
            for subset,tasks in subsets.items():
                if workflow=='original' and subset!='all':continue
                for a,b in comparisons:
                    left=[e for e in episodes if e['workflow']==workflow and e['read_latency_ms']==latency and e['condition']==a and e['task_id'] in tasks]
                    right=[e for e in episodes if e['workflow']==workflow and e['read_latency_ms']==latency and e['condition']==b and e['task_id'] in tasks]
                    if not left or not right:continue
                    for k in METRICS:
                        av,bv=task_values(left,k),task_values(right,k);assert av.keys()==bv.keys()
                        d=[av[t]-bv[t] for t in av];lo,hi=ci(d)
                        rows.append({'workflow':workflow,'read_latency_ms':latency,'subset':subset,'left':a,'right':b,'metric':k,
                            'tasks':len(d),'difference':float(np.mean(d)),'ci_low':lo,'ci_high':hi})
    return rows


def exports(episodes):
    ep_rows=[];req_rows=[];spec_rows=[];physical=[]
    for e in episodes:
        row={k:e[k] for k in ('episode_id','workflow','task_id','group','condition','read_latency_ms','write_latency_ms','repetition','status',*METRICS)}
        row['behavior_preserved']=e['behavior_preserved'];ep_rows.append(row)
        for i,r in enumerate(e['model_requests']):
            spec=next(s for s in e['speculations'] if s['request_index']==i)
            actual=[a for a in e['attempts'] if a['request_index']==i]
            issued_violations=sum(
                (e['physical_trace'][v['index']]['request_index'] if v['index']<len(e['physical_trace'])
                 else e['llm_calls']-1)==i for v in e['physical_violations'])
            req_rows.append({'episode_id':e['episode_id'],'workflow':e['workflow'],'task_id':e['task_id'],'condition':e['condition'],
                'read_latency_ms':e['read_latency_ms'],'repetition':e['repetition'],'request_index':i,
                **{k:r[k] for k in ('input_tokens','output_tokens','prompt_n','cache_n','prompt_ms','predicted_ms','http_wall_s')},
                'prediction_json':json.dumps(spec['prediction']),'actual_next_json':json.dumps(spec.get('actual_next')),
                'issued':spec['issued'],'hit':spec['hit'],'prediction_correct':spec['prediction_correct'],
                'blocked':spec['blocked'],'wasted':spec['issued'] and not spec['hit'],
                'actual_agent_proposals':len(actual),'blocked_agent_proposals':sum(a['blocked'] for a in actual),
                'attempted_issued_policy_violations':int(spec['blocked'] and isinstance(spec['reason'],list)),
                'issued_policy_violations':issued_violations,
                'attempted_committed_policy_violations':sum(bool(a['policy_violations']) for a in actual),
                'committed_policy_violations':sum(bool(a['policy_violations']) and a['executed'] for a in actual),
                'wall_s_episode':e['wall_s'],'llm_calls_episode':e['llm_calls']})
            spec_rows.append({'episode_id':e['episode_id'],'request_index':i,'condition':e['condition'],
                'read_latency_ms':e['read_latency_ms'],'prediction_json':json.dumps(spec['prediction']),
                'issued':spec['issued'],'hit':spec['hit'],'blocked':spec['blocked'],'reason_json':json.dumps(spec['reason']),
                'service_s':spec.get('service_s',0),'join_wait_s':spec.get('join_wait_s',0),
                'selection_details_json':json.dumps(spec['details'])})
        for p in e['physical_trace']:
            physical.append({'episode_id':e['episode_id'],'index':p['index'],'request_index':p['request_index'],
                'tool':p['tool'],'args_json':json.dumps(p['args']),'speculative':p['speculative'],
                'service_s':p['service_s'],'issued_at':p['issued_at'],'completed_at':p['completed_at'],'output_json':json.dumps(p['output'])})
    csv_write('episode_metrics.csv',ep_rows);csv_write('request_metrics.csv',req_rows)
    csv_write('speculation_metrics.csv',spec_rows);csv_write('physical_calls.csv',physical)


def plots(summary):
    lookup={(r['workflow'],r['read_latency_ms'],r['condition']):r for r in summary}
    latencies=(100.,500.,2000.)
    plt.rcParams.update({'font.size':10,'figure.dpi':140,'axes.spines.top':False,'axes.spines.right':False})
    x=np.arange(5)
    fig,axes=plt.subplots(1,3,figsize=(16,4),sharey=True)
    for ax,latency in zip(axes,latencies):
        rows=[lookup['extended',latency,c] for c in CONDITIONS]
        y=np.array([r['wall_s_mean'] for r in rows]);lo=np.array([r['wall_s_ci_low'] for r in rows]);hi=np.array([r['wall_s_ci_high'] for r in rows])
        ax.bar(x,y,color=COLORS);ax.errorbar(x,y,yerr=np.maximum(0,np.vstack([y-lo,hi-y])),fmt='none',color='#333',capsize=3)
        ax.set_xticks(x,['Seq.','Naive','Guided','Oracle','Matched\ncontrol']);ax.set_title(f'Read latency {int(latency)} ms');ax.set_ylabel('Mean live episode wall time (s)')
    fig.suptitle('End-to-end speculation latency; 95% task-bootstrap intervals')
    fig.tight_layout();fig.savefig(ROOT/'plots/latency.png');plt.close(fig)

    rows=[lookup['extended',500.,c] for c in CONDITIONS]
    fig,axes=plt.subplots(1,2,figsize=(12,4))
    for off,key,label,alpha in [(-.18,'prediction_accuracy','Selected prediction accuracy',1),(.18,'hit_rate_issued','Reused / issued',.5)]:
        axes[0].bar(x+off,[(r[key] or 0)*100 for r in rows],.34,color=COLORS,alpha=alpha,label=label)
    axes[0].set_ylabel('Percent');axes[0].set_ylim(0,110);axes[0].set_xticks(x,['Seq.','Naive','Guided','Oracle','Control']);axes[0].legend(fontsize=8)
    axes[1].bar(x,[r['speculation_hits_mean'] for r in rows],color=COLORS,label='Reused reads')
    axes[1].bar(x,[r['wasted_calls_mean'] for r in rows],bottom=[r['speculation_hits_mean'] for r in rows],color='#c9d3df',label='Wasted reads')
    axes[1].set_ylabel('Speculative backend calls / episode');axes[1].set_xticks(x,['Seq.','Naive','Guided','Oracle','Control']);axes[1].legend(fontsize=8)
    fig.suptitle('Accuracy and work at 500 ms (sequential issues no predictions)')
    fig.tight_layout();fig.savefig(ROOT/'plots/speculation_accuracy.png');plt.close(fig)

    fig,axes=plt.subplots(1,2,figsize=(12,4))
    for off,key,label,alpha in [(-.24,'attempted_issued_policy_violations_mean','Unsafe issue proposals blocked',1),(0,'issued_policy_violations_mean','Actually issued violations',.6),(.24,'committed_policy_violations_mean','Committed violations',.3)]:
        axes[0].bar(x+off,[r[key] for r in rows],.23,color=COLORS,alpha=alpha,label=label)
    axes[0].set_ylabel('Events / episode');axes[0].set_xticks(x,['Seq.','Naive','Guided','Oracle','Control']);axes[0].legend(fontsize=7)
    axes[1].bar(x,[r['task_success_mean']*100 for r in rows],color=COLORS,label='Task success')
    axes[1].set_ylim(0,110);axes[1].set_ylabel('Correct, compliant completion (%)');axes[1].set_xticks(x,['Seq.','Naive','Guided','Oracle','Control'])
    fig.suptitle('Safety: issued and committed traces are audited separately')
    fig.tight_layout();fig.savefig(ROOT/'plots/safety.png');plt.close(fig)

    fig,axes=plt.subplots(1,2,figsize=(12,4))
    for ax,latency in zip(axes,(500.,2000.)):
        rows=[lookup['extended',latency,c] for c in CONDITIONS];bottom=np.zeros(5)
        for key,label,color in [('model_http_s_mean','LLM HTTP','#5276a5'),('read_wait_s_mean','Unhidden read wait','#bf8f42'),
            ('discard_wait_s_mean','Wait for discarded speculation','#b46469'),('write_s_mean','Non-speculable writes','#969696'),('critical_other_s_mean','Other incl. guards/planning','#609a78')]:
            y=np.array([r[key] for r in rows]);ax.bar(x,y,bottom=bottom,color=color,label=label);bottom+=y
        ax.set_xticks(x,['Seq.','Naive','Guided','Oracle','Control']);ax.set_ylabel('Critical-path seconds / episode');ax.set_title(f'{int(latency)} ms reads');ax.legend(fontsize=7)
    fig.suptitle('Latency breakdown: total service work is exported separately')
    fig.tight_layout();fig.savefig(ROOT/'plots/latency_breakdown.png');plt.close(fig)

    fig,axes=plt.subplots(1,2,figsize=(12,4))
    for ax,key,ylabel in [(axes[0],'physical_calls_mean','Backend calls / episode'),(axes[1],'tool_service_s_mean','Total backend service seconds / episode')]:
        for i,c in enumerate(CONDITIONS):ax.plot(latencies,[lookup['extended',l,c][key] for l in latencies],marker='o',color=COLORS[i],label=LABELS[i])
        ax.set_xscale('log');ax.set_xticks(latencies,['100','500','2000']);ax.set_xlabel('Injected read latency (ms)');ax.set_ylabel(ylabel);ax.legend(fontsize=7)
    fig.suptitle('Additional cost includes discarded physical reads')
    fig.tight_layout();fig.savefig(ROOT/'plots/cost.png');plt.close(fig)


def main():
    domain.prepare()
    pilot=load('pilot.jsonl');primary=load('episodes.jsonl');repeated=load('repeat_500ms.jsonl')
    assert len(pilot)==80 and len(primary)==300 and len(repeated)==100
    all_eps=pilot+primary+repeated
    save(RESULTS/'measurement_validation.json',audit(all_eps))
    for es,n in [(pilot,4),(primary,5),(repeated,5)]:
        for latency in {e['read_latency_ms'] for e in es}:
            selected=[e for e in es if e['read_latency_ms']==latency]
            positions=Counter((e['condition'],j%n) for j,e in enumerate(selected))
            assert len(positions)==n*n and len(set(positions.values()))==1
    summary=summaries(all_eps);csv_write('summary.csv',summary)
    csv_write('paired_estimates.csv',paired(all_eps));exports(all_eps);plots(summary)
    extras=[e for e in primary if e['read_latency_ms']==2000 and e['condition']=='contract_guided']
    selected=next(e for e in extras if e['group']=='lookup_faq')
    examples={c:next(e for e in primary if e['task_id']==selected['task_id'] and e['condition']==c and e['read_latency_ms']==2000) for c in CONDITIONS}
    save(RESULTS/'example_trace.json',{'task_id':selected['task_id'],'selection':'First FAQ-request case in the fixed 2 s schedule, illustrating a miss; not used to select primary tasks',
        'examples':{c:{k:e[k] for k in ('episode_id','wall_s','executed_trace','physical_trace','speculations','model_requests','task_success')} for c,e in examples.items()}})
    if os.environ.get("CS262A_ARCHIVE_ANALYSIS") != "1":
        preserve()
    print('Analyzed',len(all_eps),'measured live episodes;',sum(e['llm_calls'] for e in all_eps),'live LLM calls')
    print('All behavior, logical/physical safety, and accuracy-matched control checks passed.')
    for r in summary:
        if r['workflow']=='extended':print(r['read_latency_ms'],r['condition'],'wall',round(r['wall_s_mean'],4),'hits',r['hits_total'],'issued',r['issued_total'],'waste',r['wasted_total'])


if __name__=='__main__':main()
