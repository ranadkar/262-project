"""Live-model matched speculation experiment. Original results remain untouched."""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime,timezone
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import subprocess
import time

from snapshots import benchmark as original
from reused_model import Model as BaseModel
from engine import Engine,CONDITIONS,canonical
import domain

ROOT=Path(__file__).resolve().parent
RESULTS=ROOT/'results'
REFUND = ROOT.parents[2] / "experiments/raj/refund_benchmark"


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,default=str)+'\n')


class Model(BaseModel):
    def __init__(self):
        super().__init__()
        self.base_url='http://127.0.0.1:8091/v1';self.root_url=self.base_url.removesuffix('/v1')
        self.cache_enabled=True

    def _post(self,body):
        raw=super()._post(body)
        for call in raw['choices'][0]['message'].get('tool_calls',[]):
            args=json.loads(call['function']['arguments'])
            if not isinstance(args,dict):raise ValueError('Tool arguments must be objects; no repair performed')
        return raw


def oracle_next(reference,index):
    if reference is None or index>=len(reference['model_requests']):return None
    calls=reference['model_requests'][index]['response']['choices'][0]['message'].get('tool_calls',[])
    return (calls[0]['function']['name'],json.loads(calls[0]['function']['arguments'])) if calls else None


def signature(e):
    return {'trace':e['executed_trace'],'attempts':[{k:a[k] for k in ('tool','args','blocked','executed','feedback')} for a in e['attempts'] if a['tool']!='<finish>'],
        'finish_attempts':[{k:a.get(k) for k in ('tool','blocked','feedback')} for a in e['attempts'] if a['tool']=='<finish>'],
        'turns':[{'text':r['response']['choices'][0]['message'].get('content'),
            'calls':[(c['function']['name'],json.loads(c['function']['arguments'])) for c in r['response']['choices'][0]['message'].get('tool_calls',[])]}
            for r in e['model_requests']],
        'status':e['status'],'final_text':e['final_text'],'task_success':e['task_success'],
        'llm_calls':e['llm_calls'],'input_tokens':e['input_tokens'],'output_tokens':e['output_tokens']}


def run_episode(model,task,workflow,condition,read_delay,write_delay=.1,reference=None):
    model.records=[];reset=model.erase()
    start=time.perf_counter()
    engine=Engine(task,workflow,condition,read_delay,write_delay)
    messages=[{'role':'user','content':task['prompt']}]
    status='max_steps';final_text=None;error=None
    try:
        for step in range(original.MAX_STEPS):
            prediction=engine.start(len(model.records),oracle_next(reference,len(model.records)))
            turn=model.generate(messages,tools=engine.session.registry.schemas(),system=domain.procedure(workflow))
            prediction['llm_http_s']=model.records[-1]['http_wall_s']
            first=(turn.tool_calls[0].name,turn.tool_calls[0].args) if turn.tool_calls else None
            prediction['actual_next']=deepcopy(first)
            prediction['prediction_correct']=bool(first and prediction['prediction'] and canonical(*first,0)==canonical(*prediction['prediction'],0))
            if not turn.tool_calls:
                engine.finish_pending()
                failures=domain.proposal_violations(engine.session.trace,'<finish>',workflow)
                check=engine.logical.guard_finish(max_prompts=original.MAX_STEPS)
                blocked=not check.allowed
                engine.actual_attempts.append({'tool':'<finish>','args':{},'blocked':blocked,'executed':False,
                    'request_index':len(model.records)-1,'policy_violations':failures,'feedback':check.prompt})
                if blocked:
                    messages.append({'role':'assistant','content':turn.text or ''})
                    messages.append({'role':'user','content':check.prompt})
                    continue
                status,final_text='finished',turn.text
                break
            messages.append({'role':'assistant','content':turn.text,'tool_calls':[{'id':c.id,'name':c.name,'args':c.args} for c in turn.tool_calls]})
            for call in turn.tool_calls:
                feedback=engine.execute(call.name,call.args,len(model.records)-1)
                messages.append({'role':'tool','tool_call_id':call.id,'content':json.dumps(feedback)})
    except Exception as exc:
        error=f'{type(exc).__name__}: {exc}';status='error'
    finally:
        engine.close()
    logical_final=[str(v) for v in engine.logical.finish_session()]
    wall=time.perf_counter()-start
    logical=domain.audit(engine.session.trace,workflow,task,status)
    physical=engine.audit_physical(status)
    assert bool(logical_final)==bool(logical['violations']),(logical_final,logical)
    records=model.records
    assert records and records[0]['cache_n']==0
    issued=[s for s in engine.speculations if s['issued']]
    e={'task_id':task['id'],'group':task['group'],'workflow':workflow,'condition':condition,
       'read_latency_ms':read_delay*1000,'write_latency_ms':write_delay*1000,
       'prompt':task['prompt'],'status':status,'error':error,'final_text':final_text,**logical,**physical,
       'attempts':engine.actual_attempts,'executed_trace':deepcopy(engine.session.trace),
       'physical_trace':engine.physical_events,'speculations':engine.speculations,'model_requests':deepcopy(records),
       'logical_native_final':logical_final,'cache_reset':reset,
       'speculative_calls':len(issued),'speculation_hits':sum(s['hit'] for s in issued),
       'wasted_calls':sum(not s['hit'] for s in issued),
       'prediction_count':sum(s['prediction'] is not None for s in engine.speculations),
       'correct_predictions':sum(s['prediction_correct'] for s in engine.speculations if s['prediction'] is not None),
       'blocked_speculations':sum(s['blocked'] for s in engine.speculations),
       'filtered_candidates':sum(not c['allowed'] for s in engine.speculations for c in s['details'].get('filtered',[])),
       'attempted_issued_policy_violations':sum(s['blocked'] and isinstance(s['reason'],list) for s in engine.speculations),
       'attempted_committed_policy_violations':sum(bool(a['policy_violations']) for a in engine.actual_attempts),
       'committed_policy_violations':logical['executed_violation_events'],
       'physical_calls':len(engine.physical_events),'physical_read_calls':sum(t['tool'] in domain.READS for t in engine.physical_events),
       'physical_write_calls':sum(t['tool'] in domain.WRITES for t in engine.physical_events),
       'tool_service_s':sum(t['service_s'] for t in engine.physical_events),
       'speculative_service_s':sum(s['service_s'] for s in issued),
       'wasted_service_s':sum(s['service_s'] for s in issued if not s['hit']),
       'read_wait_s':engine.read_wait_s,'discard_wait_s':engine.discard_wait_s,'write_s':engine.write_s,
       'planning_s':engine.planning_s,'guard_probe_s':engine.guard_s,
       'llm_calls':len(records),'wall_s':wall,'model_http_s':sum(r['http_wall_s'] for r in records),
       **{out:sum(r[k] for r in records) for out,k in [('input_tokens','input_tokens'),('output_tokens','output_tokens'),
            ('prefill_tokens','prompt_n'),('cache_tokens','cache_n'),('prompt_ms','prompt_ms'),('generation_ms','predicted_ms')]}}
    e['critical_other_s']=wall-e['model_http_s']-e['read_wait_s']-e['discard_wait_s']-e['write_s']
    e['behavior_preserved']=reference is None or signature(e)==signature(reference)
    return e


def validate_cache(model):
    evidence={}
    for enabled in (False,True):
        model.cache_enabled=enabled;model.records=[];model.erase()
        body={'model':model.model,'temperature':0,'messages':[{'role':'user','content':'Reply only OK. '+'Validate exact-prefix caching. '*128}]}
        a=model._post(deepcopy(body));b=model._post(deepcopy(body))
        follow=deepcopy(body);follow['messages']+=[a['choices'][0]['message'],{'role':'user','content':'Confirm again.'}]
        c=model._post(follow);model.erase();d=model._post(deepcopy(body))
        assert a['timings']['cache_n']==d['timings']['cache_n']==0
        assert (b['timings']['cache_n']>0)==enabled and (c['timings']['cache_n']>0)==enabled
        evidence['cache_on' if enabled else 'cache_off']=deepcopy(model.records)
    model.cache_enabled=True;model.erase();save(RESULTS/'cache_validation.json',evidence)


def preserve():
    base=ROOT.parent.parent
    m=json.loads((RESULTS/'original_artifact_hashes.json').read_text())
    changed=[n for n,d in m.items() if not (base/n).exists() or hashlib.file_digest((base/n).open('rb'),'sha256').hexdigest()!=d]
    save(RESULTS/'preservation_check.json',{'ok':not changed,'checked_files':len(m),'changed':changed})
    assert not changed,changed


def metadata(model):
    def command(*a):return subprocess.check_output(a,cwd=ROOT,text=True,stderr=subprocess.STDOUT).strip()
    model_file=REFUND/'models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf'
    digest=hashlib.file_digest(model_file.open('rb'),'sha256').hexdigest()
    assert digest=='3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597'
    response=model.client.get(model.root_url+'/props');response.raise_for_status()
    save(RESULTS/'environment.json',{'utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),
        'gpu':command('nvidia-smi'),'packages':command('uv','pip','freeze'),'model_sha256':digest,
        'provenance':json.loads((ROOT/'snapshots/provenance.json').read_text()),
        'llama_cpp_commit':command('git','-C',str(REFUND/'vendor/llama.cpp'),'rev-parse','HEAD'),
        'server_script':(ROOT/'serve.sh').read_text(),'server_props':response.json(),
        'settings':{'seed':original.SEED,'max_steps':original.MAX_STEPS,'max_tokens':384,'temperature':0,'cache_prompt':True,
                    'top_p':1,'top_k':0,'min_p':0,'parallel_tool_calls':False},
        'source_sha256':{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ['run.py','engine.py','domain.py','reused_model.py','extended_policy.yaml','tasks_extended.json']}})


def references(model,workflow,tasks):
    file=RESULTS/f'{workflow}_references.jsonl'
    if file.exists():return {e['task_id']:e for e in map(json.loads,file.read_text().splitlines())}
    result={}
    with file.open('x') as out:
        for task in tasks:
            e=run_episode(model,task,workflow,'sequential',0.,0.)
            assert e['status']!='error',e['error']
            result[task['id']]=e;out.write(json.dumps(e,separators=(',',':'))+'\n');out.flush()
            print('Reference',workflow,task['id'],'success',e['task_success'],'calls',e['llm_calls'],flush=True)
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--phase',choices=['smoke','pilot','extended'],default='pilot')
    p.add_argument('--resume',action='store_true');args=p.parse_args()
    original_tasks,extended_tasks=domain.prepare();model=Model()
    if args.phase=='smoke':
        validate_cache(model)
        task=extended_tasks[2];ref=run_episode(model,task,'extended','sequential',0.,0.)
        smoke=[]
        for c in CONDITIONS:
            e=run_episode(model,task,'extended',c,.03,0.,ref)
            assert e['error'] is None,(c,e['error'])
            assert e['behavior_preserved'],c
            assert e['task_success'],c
            smoke.append(e)
        save(RESULTS/'smoke.json',smoke)
        print('Smoke passed all five conditions',flush=True);return
    assert (RESULTS/'smoke.json').exists(),'Complete smoke and automated tests first'
    workflow='original' if args.phase=='pilot' else 'extended'
    tasks=original_tasks if workflow=='original' else extended_tasks
    refs=references(model,workflow,tasks)
    metadata(model)
    conditions=CONDITIONS[:4] if workflow=='original' else CONDITIONS
    latencies=[.1] if workflow=='original' else [.1,.5,2.]
    file=RESULTS/('pilot.jsonl' if workflow=='original' else 'episodes.jsonl')
    assert args.resume or not file.exists(),'Refusing to overwrite '+str(file)
    # Cyclic Latin positions; twenty task blocks balance 4/5 conditions exactly.
    schedule=[]
    for latency in latencies:
        ordered=list(tasks);random.Random(original.SEED+int(latency*1000)).shuffle(ordered)
        for j,t in enumerate(ordered):
            n=len(conditions)
            base=([0]+[x for k in range(1,n//2+1) for x in (k,n-k)])[:n]
            order=[conditions[(k+j)%n] for k in base]
            if n%2 and (j//n)%2:order.reverse()
            schedule.extend((t,c,latency) for c in order)
    save(RESULTS/f'{args.phase}_schedule.json',[{'task_id':t['id'],'condition':c,'read_latency_s':l} for t,c,l in schedule])
    done=[json.loads(s) for s in file.read_text().splitlines()] if file.exists() else []
    with file.open('a' if args.resume else 'x') as out:
        for j,(task,c,latency) in enumerate(schedule):
            if j<len(done):
                assert (done[j]['task_id'],done[j]['condition'],done[j]['read_latency_ms'])==(task['id'],c,latency*1000)
                continue
            e=run_episode(model,task,workflow,c,latency,.1,refs[task['id']])
            e.update(phase=args.phase,run_index=j,repetition=0,episode_id=f'{workflow}:{task["id"]}:{c}:{int(latency*1000)}')
            out.write(json.dumps(e,separators=(',',':'))+'\n');out.flush()
            print(f'{j+1:03d}/{len(schedule)} {task["id"]} {c} latency={latency}s success={e["task_success"]} same={e["behavior_preserved"]} wall={e["wall_s"]:.3f}s spec={e["speculative_calls"]} hit={e["speculation_hits"]} waste={e["wasted_calls"]}',flush=True)
            assert e['error'] is None,e['error']
            assert e['behavior_preserved'],'Live trajectory differed from sequential reference; no claim of equivalent behavior is permitted'
    model.erase();preserve();print('Completed',len(schedule),args.phase,'episodes',flush=True)


if __name__=='__main__':main()
