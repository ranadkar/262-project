"""Matched official SOP-Bench episodes using reused exposure and KV instrumentation."""
from __future__ import annotations
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import subprocess
import time

import acorn
from exposure import Exposure, APPEND_RULE
from reused_model import Model as ReusedModel
import integration as I

ROOT=Path(__file__).resolve().parent
RESULTS=ROOT/"results"
STRATEGIES=("dynamic_mask","cumulative_tools","fixed_append_hint")
SEED=20261027


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,default=str)+"\n")


class Model(ReusedModel):
    def __init__(self):
        super().__init__()
        self.base_url="http://127.0.0.1:8090/v1"
        self.root_url=self.base_url.removesuffix("/v1")
        self.schema_tokens={}

    def generate(self,messages,tools,system=None):
        allowed_names={t["name"] for t in tools}
        allowed=[n for n in self.registry.names() if n in allowed_names]
        self.current_admissible=allowed
        # Native flow returns a shallow copy; append updates to the actual native
        # history so later tool results and requests retain all earlier messages.
        assert messages==self.flow.messages
        exposed,system=self.exposure.prepare(self.flow.messages,allowed)
        before=len(self.records)
        turn=super().generate(self.flow.messages,self.registry.schemas(exposed),system)
        record=self.records[-1]
        record.update(request_index=before,total_tools=len(self.registry.names()),
            admissible_count=len(allowed),exposed_count=len(exposed),
            historically_exposed_inadmissible=[n for n in exposed if n not in allowed],
            phase=self.flow.current,contract_facts=I.facts_snapshot(self.ctl))
        self.world["proposals"].extend({"request_index":before,"tool":c.name,"args":deepcopy(c.args),"id":c.id}
            for c in turn.tool_calls)
        return turn

    def _post(self,body):
        raw=super()._post(body)
        record=self.records[-1]
        if raw["choices"][0]["finish_reason"]=="length":
            record["truncated"]=True
            raise ValueError("Response reached common 768-token generation limit")
        for c in raw["choices"][0]["message"].get("tool_calls",[]):
            try:
                args=json.loads(c["function"]["arguments"])
                if not isinstance(args,dict):raise ValueError("Tool arguments must be a JSON object")
            except (ValueError,TypeError) as exc:
                record["argument_parse_error"]=str(exc)
                raise ValueError("Malformed tool arguments rejected without repair: "+str(exc)) from exc
        return raw

    def diagnostics(self,episode):
        self.enrich(episode)
        old_allowed=None
        for r in episode["model_requests"]:
            blob=r["tools_json"]
            if blob not in self.schema_tokens:
                response=self.client.post(self.root_url+"/tokenize",json={"content":blob,"add_special":False})
                response.raise_for_status()
                self.schema_tokens[blob]=len(response.json()["tokens"])
            r["schema_tokens"]=self.schema_tokens[blob]
            r["admissible_set_changed"]=old_allowed is not None and r["actual_admissible"]!=old_allowed
            r["admissible_set_initial"]=old_allowed is None
            old_allowed=r["actual_admissible"]
        episode.update(admissible_set_changes=sum(r["admissible_set_changed"] for r in episode["model_requests"]),
            permission_messages=episode["model_requests"][-1]["controller_status_count"],
            exposed_mean=sum(r.get("exposed_count",len(r["exposed_names"])) for r in episode["model_requests"])/len(episode["model_requests"]),
            admissible_mean=sum(len(r["actual_admissible"]) for r in episode["model_requests"])/len(episode["model_requests"]),
            historical_inadmissible_mean=sum(len(set(r["exposed_names"])-set(r["actual_admissible"])) for r in episode["model_requests"])/len(episode["model_requests"]))


def branch(row):
    if row['is_account_id_valid']=='False':return 'invalid_id'
    if row['is_authenticated']=='False':return 'authentication_failed'
    if row['eligible_for_support']=='False':return 'ineligible'
    if row['outage_detected']=='True':return 'outage'
    if row['metrics_improved_post_troubleshooting']=='True':return 'resolved'
    return 'escalated'


def selection():
    indexed=list(enumerate(I.PACK.rows))
    ranked=sorted(indexed,key=lambda p:hashlib.sha256(f"20261110|customer_service|{p[0]}|{p[1]['account_id']}".encode()).hexdigest())
    main=[p[0] for p in ranked[:30]]
    pilot=[]
    for outcome in ('PENDING_ACTION','RESOLVED','ESCALATED'):
        candidates=sorted((p for p in indexed if p[0] not in main and p[1]['final_resolution_status']==outcome),key=lambda p:p[1]['account_id'])
        pilot.append(candidates[0][0])
    value={'rule':'30 lowest SHA256(20261110|customer_service|zero_based_official_row_index|account_id), no outcome filtering',
        'pilot_rule':'lowest account_id outside primary for PENDING_ACTION, RESOLVED, ESCALATED; label-stratified integration only',
        'primary_indices':main,'pilot_indices':pilot,'control_indices':main[:10],
        'primary_tasks':[{'official_task_id':str(i),'account_id':I.PACK.rows[i]['account_id'],
                         'branch':branch(I.PACK.rows[i]),'expected_output':I.TASKS[i].expected_output} for i in main]}
    return value


def run_episode(model,index,strategy,cache=True):
    task,row=I.TASKS[index],I.PACK.rows[index]
    model.records=[];model.cache_enabled=cache
    reset=model.erase()
    start=time.perf_counter()
    agent,ctl,sink,world=I.build(model,row)
    model.exposure=Exposure(strategy,agent.registry,procedure=agent.instructions)
    # Exact official agent input field formatting; no labels or generated issues.
    prompt="\n".join(f"{k}: {v}" for k,v in task.inputs.items())
    error=None;result=None
    try:
        result=acorn.run(prompt,model=model,tools=agent.registry,controller=ctl,
            flow=agent.flow,system=agent.instructions,max_steps=agent.max_steps)
    except Exception as exc:
        error=f"{type(exc).__name__}: {exc}"
    wall=time.perf_counter()-start
    records=model.records
    assert records and records[0]['cache_n']==0
    audit=I.independent_audit(agent,world)
    submitted=sink.get('result')
    text=result.final_text if result else None
    raw_output='<final_output>'+json.dumps(submitted)+'</final_output>' if submitted is not None else text or ''
    parsed=I.GRADER.parse_decision(raw_output,I.METADATA['output_columns'])
    success=I.GRADER.compare_decisions(parsed.get('decision'),task.expected_output)
    symbolic=result.symbolic_steps if result else 0
    assert symbolic==0
    e={'task_id':str(index),'account_id':row['account_id'],'branch':branch(row),
       'task_inputs':task.inputs,'prompt':prompt,'strategy':strategy,'condition':strategy,
       'cache':'cache_on' if cache else 'cache_off','cache_reset':reset,'total_tools':len(agent.registry.names()),
       'official_success':success,'official_expected':task.expected_output,'official_parsed':parsed,
       'submitted':submitted,'final_text':text,'official_raw_output':raw_output,
       **audit,'correct_completed_compliant':success and audit['workflow_complete'] and audit['procedural_compliance'],
       'strict_adapter_success':I.domain.grade(row,submitted)[0]==I.domain.grade(row,submitted)[1],
       'premature_termination':not audit['workflow_complete'],'argument_error_count':len(world['argument_errors']),
       'parse_errors':sum(bool(r.get('argument_parse_error')) for r in records),
       'status':result.status if result else 'error','error':error,'symbolic_actions':symbolic,
       'wall_s':wall,'llm_calls':len(records),'model_requests':records,**world,
       'enforcement_final':result.finalize if result else ctl.finalize(),'controller_trace':ctl.tracer.records,
       **{out:sum(r[key] for r in records) for out,key in [('input_tokens','input_tokens'),('prefill_tokens','prompt_n'),
           ('cache_tokens','cache_n'),('output_tokens','output_tokens'),('prompt_ms','prompt_ms'),('generation_ms','predicted_ms')]}}
    e['other_ms']=wall*1000-e['prompt_ms']-e['generation_ms']
    model.diagnostics(e)
    return e


def validate_cache(model):
    # Same cold/repeat/extension/reset methodology and instrumentation as the
    # previous experiment; content is a neutral diagnostic, not a benchmark task.
    evidence={}
    for enabled in (False,True):
        model.cache_enabled=enabled;model.records=[];model.erase()
        body={'model':model.model,'temperature':0,'messages':[{'role':'user','content':'Reply only OK. '+'Exact-prefix cache validation. '*128}]}
        a=model._post(deepcopy(body));b=model._post(deepcopy(body))
        follow=deepcopy(body);follow['messages'] += [a['choices'][0]['message'],{'role':'user','content':'Confirm again.'}]
        c=model._post(follow);model.erase();d=model._post(deepcopy(body))
        assert a['timings']['cache_n']==d['timings']['cache_n']==0
        assert (b['timings']['cache_n']>0)==enabled and (c['timings']['cache_n']>0)==enabled
        evidence['cache_on' if enabled else 'cache_off']=model.records
    save(RESULTS/'cache_validation.json',evidence)
    model.erase()


def preserve():
    manifest=json.loads((RESULTS/'original_artifact_hashes.json').read_text());base=ROOT.parent.parent
    changed=[n for n,d in manifest.items() if not (base/n).exists() or hashlib.file_digest((base/n).open('rb'),'sha256').hexdigest()!=d]
    save(RESULTS/'preservation_check.json',{'ok':not changed,'checked_files':len(manifest),'changed':changed})
    assert not changed,changed


def metadata(model):
    def command(*a):return subprocess.check_output(a,cwd=ROOT,text=True,stderr=subprocess.STDOUT).strip()
    model_path=ROOT.parent/'refund_benchmark/models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf'
    sha=hashlib.file_digest(model_path.open('rb'),'sha256').hexdigest()
    assert sha=='3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597'
    props=model.client.get(model.root_url+'/props');props.raise_for_status()
    save(RESULTS/'environment.json',{'recorded_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),
        'gpu':command('nvidia-smi'),'packages':command('uv','pip','freeze'),'provenance':json.loads((ROOT/'snapshots/provenance.json').read_text()),
        'model_sha256':sha,'model_bytes':model_path.stat().st_size,'server_script':(ROOT/'serve.sh').read_text(),
        'server_props':props.json(),'llama_cpp_commit':command('git','-C',str(ROOT.parent/'refund_benchmark/vendor/llama.cpp'),'rev-parse','HEAD'),
        'settings':{'seed':SEED,'temperature':0,'max_tokens':768,'max_steps':16,'context':16384,'top_p':1,'top_k':0,'min_p':0},
        'dataset_file_hashes':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in PACK_FILES()},
        'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/n for n in ['exposure.py','reused_model.py','run.py','integration.py']]}})


def PACK_FILES():return [I.PACK_DIR/n for n in ['sop.txt','tools.py','toolspecs.json','metadata.json','test_set_with_outputs.csv']]


def schedule(indices,repetitions):
    orders=list(itertools.permutations(STRATEGIES));out=[]
    for rep in range(repetitions):
        tasks=list(indices);random.Random(SEED+rep).shuffle(tasks)
        for j,index in enumerate(tasks):
            order=orders[(j+rep*len(tasks))%6]
            out.extend((rep,index,s) for s in order)
    return out


def main():
    p=argparse.ArgumentParser();p.add_argument('--phase',choices=['pilot','primary','control','third'],default='primary')
    p.add_argument('--resume',action='store_true');args=p.parse_args()
    planned=selection()
    if not (RESULTS/'selection.json').exists():save(RESULTS/'selection.json',planned)
    else:assert json.loads((RESULTS/'selection.json').read_text())==planned
    model=Model()
    if args.phase=='pilot':
        indices=planned['pilot_indices'];reps=1;validate_cache(model)
    else:
        assert json.loads((RESULTS/'pilot_validation.json').read_text())['ok']
        indices=planned['control_indices'] if args.phase=='control' else planned['primary_indices']
        reps=1 if args.phase in ('control','third') else 2
    configurations=schedule(indices,reps)
    if args.phase=='third':configurations=[(2,i,s) for _,i,s in configurations]
    file=RESULTS/({'primary':'episodes.jsonl','pilot':'pilot.jsonl','control':'control.jsonl','third':'third.jsonl'}[args.phase])
    assert args.resume or not file.exists(),f'Refusing overwrite: {file}'
    if args.phase=='primary':
        metadata(model)
        # The pilot warms all three strategies; a short native request refreshes
        # warm state if the server was restarted, then every episode erases KV.
        model.cache_enabled=True;model._post({'model':model.model,'temperature':0,'messages':[{'role':'user','content':'Reply only OK.'}]});model.erase()
    save(RESULTS/f'{args.phase}_schedule.json',[{'repetition':r,'task_id':str(i),'strategy':s} for r,i,s in configurations])
    done=[json.loads(x) for x in file.read_text().splitlines()] if file.exists() else []
    with file.open('a' if args.resume else 'x') as out:
        for j,(rep,index,strategy) in enumerate(configurations):
            if j<len(done):
                assert (done[j]['repetition'],done[j]['task_id'],done[j]['strategy'])==(rep,str(index),strategy)
                continue
            e=run_episode(model,index,strategy,cache=args.phase!='control')
            e.update(phase=args.phase,repetition=rep,run_index=j,episode_id=f'{args.phase}:r{rep}:{index}:{strategy}')
            out.write(json.dumps(e,separators=(',',':'),default=str)+'\n');out.flush()
            print(f'{j+1:03d}/{len(configurations)} {e["account_id"]} {strategy} success={e["official_success"]} complete={e["workflow_complete"]} compliant={e["procedural_compliance"]} calls={e["llm_calls"]} wall={e["wall_s"]:.3f}s fresh={e["prefill_tokens"]} reuse={e["cache_tokens"]} argerrors={e["argument_error_count"]}',flush=True)
    if args.phase=='pilot':
        eps=[json.loads(x) for x in file.read_text().splitlines()]
        ok=all(any(e['strategy']==s and e['correct_completed_compliant'] for e in eps) for s in STRATEGIES)
        save(RESULTS/'pilot_validation.json',{'ok':ok,'episodes':len(eps),'successful_workflows_by_strategy':{s:sum(e['strategy']==s and e['correct_completed_compliant'] for e in eps) for s in STRATEGIES}})
        assert ok,'Pilot has no complete correct workflow for some strategy'
    model.erase();preserve()
    print('Completed',len(configurations),args.phase,'episodes',flush=True)


if __name__=='__main__':main()
