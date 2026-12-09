"""Resumable seven-condition main run, authorized only by current passing gates."""
import gc
import json
import os
import traceback
import torch
from .common import ROOT, CONDITIONS, read_jsonl, write_json, sha, tokenizer, current_hashes
from .engine import Engine, RuntimeStop, recompute_indices
from .scoring import score

def authorize_main(suite,hashes):
    if suite.get('status')!='passed' or any(suite.get('gates',{}).get(f'I{i}')!='passed' for i in range(6)):
        raise RuntimeError('Every I0–I5 gate must pass before the main run')
    for key,value in hashes.items():
        if suite.get(key)!=value: raise RuntimeError(f'Gate evidence does not match current {key}')

def authorize_results(rows,suite,hashes):
    authorize_main(suite,hashes)
    if any(row.get('provenance')!=hashes for row in rows):
        raise RuntimeError('Results contain stale or mixed provenance')

def run_main(include_e4=False):
    suite=json.loads((ROOT/'results/gates/suite.json').read_text()); hashes=current_hashes()
    authorize_main(suite,hashes)
    if (ROOT/'GATE_FAILURE.md').exists(): raise RuntimeError('Unresolved GATE_FAILURE.md prevents main inference')
    items=read_jsonl(ROOT/'items.jsonl'); conditions=CONDITIONS+(['E4'] if include_e4 else [])
    existing=read_jsonl(ROOT/'results/runs.jsonl'); done={}
    for row in existing:
        key=(row['id'],row['regime'],row['condition'])
        if key in done: raise RuntimeError('Duplicate existing run key: '+str(key))
        if row.get('provenance')!=hashes: raise RuntimeError('Existing run has stale or missing provenance: '+str(key))
        done[key]=row
    expected={(r['id'],r['regime'],c) for r in items for c in conditions}
    if not set(done).issubset(expected): raise RuntimeError('Existing runs contain unexpected keys')
    status={'status':'running','expected':len(expected),'completed':len(done),'provenance':hashes,'conditions':conditions}
    write_json(ROOT/'results/run_status.json',status)
    if set(done)==expected:
        status['status']='complete'; write_json(ROOT/'results/run_status.json',status); return
    e=Engine(tokenizer())
    current=None
    try:
        for item in items:
            for condition in conditions:
                key=(item['id'],item['regime'],condition)
                if key in done: continue
                current={'id':item['id'],'regime':item['regime'],'condition':condition}
                print(len(done)+1,'/',len(expected),current,flush=True)
                variant=item['permutations'][condition] if condition.startswith('B') else item
                prompt={k:variant[k] for k in ['token_ids','segments']}
                R=recompute_indices(prompt['segments'],int(condition[1:])) if condition.startswith('E') else []
                e.call_context={'phase':'main',**current}
                result=e.condition(prompt,condition)
                logp=result['first_logits'].log_softmax(-1)
                values,ids=logp.topk(20)
                own=[{'token':int(i),'logprob':float(v)} for i,v in zip(ids.tolist(),values.tolist())]
                support=[x['token'] for x in own] if condition=='A' else [x['token'] for x in done[(*key[:2],'A')]['first_top20']]
                row={**current,'category':item['category'],'permutation_seed':variant['permutation_seed'],'prompt_token_count':len(prompt['token_ids']),'recompute_set_size':len(R),'raw_output':result['text'],'generated_token_ids':result['token_ids'],**score(item,result['text']),'over_length':result['over_length'],'first_top1':own[0]['token'],'first_top20':own,'A_top20_tokens':support,'logprobs_on_A_top20':[float(logp[i]) for i in support],'provenance':hashes}
                with (ROOT/'results/runs.jsonl').open('a') as f:
                    f.write(json.dumps(row,ensure_ascii=False)+'\n'); f.flush(); os.fsync(f.fileno())
                done[key]=row; status['completed']=len(done)
                write_json(ROOT/'results/run_status.json',status)
                del result,logp
        status['status']='complete'; write_json(ROOT/'results/run_status.json',status)
        print('MAIN RUN COMPLETE',len(done),flush=True)
    except Exception as exc:
        status.update({'status':'runtime_stop' if isinstance(exc,RuntimeStop) else 'error','item':current,'error':str(exc),'traceback':traceback.format_exc()})
        write_json(ROOT/'results/run_status.json',status)
        if isinstance(exc,RuntimeStop):
            (ROOT/'RUNTIME_STOP.md').write_text(f'# KV1 runtime stop\n\n{exc}\n\nItem: {current}\nCompleted generations: {len(done)}. No later generation was started.\n')
        raise
    finally:
        del e; gc.collect(); torch.mps.empty_cache()
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--e4',action='store_true')
    run_main(p.parse_args().e4)
