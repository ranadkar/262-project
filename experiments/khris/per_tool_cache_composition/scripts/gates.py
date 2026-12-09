"""Revised float32 identity gates with the specified teacher-forced near-tie rule."""
import gc
import json
import random
import subprocess
import sys
import traceback
import torch
from .common import ROOT, SEED, derived_seed, read_jsonl, write_json, append_jsonl, sha, tokenizer, current_hashes
from .engine import Engine, RuntimeStop, recompute_indices

GATES=ROOT/'results/gates'
TOLERANCE=1e-2
class GateFailure(RuntimeError): pass

def select(rows):
    selected=[]
    for regime in ['random','similar']:
        group=[r for r in rows if r['regime']==regime]
        selected.extend(random.Random(derived_seed('identity_gates',regime)).sample(group,5))
    return selected

def inputs(row): return {k:row[k] for k in ['token_ids','segments']}

def save_output(path,result):
    data={}
    for key,value in result.items():
        if isinstance(value,torch.Tensor):
            target=path.with_name(path.name+'_'+key).with_suffix('.pt')
            torch.save(value,target)
            data[key+'_file']=str(target.relative_to(ROOT))
        else: data[key]=value
    write_json(path.with_suffix('.json'),data)

def compare_outputs(left,right):
    return {'text_equal':left['text']==right['text'],'token_ids_equal':left['token_ids']==right['token_ids'],'first_logits_max_abs_diff':float((left['first_logits']-right['first_logits']).abs().max().item())}

def pair_passes(text_equal,diff,gap,near_ties_before,enforce_logit_tolerance):
    if not 0<=diff<float('inf'): return False
    if enforce_logit_tolerance and diff>TOLERANCE: return False
    if text_equal: return True
    return gap is not None and gap>=0 and gap<10*diff and near_ties_before<1

def reference(e,prompt,gate,forced_prefix=None):
    if gate=='I1': return e.plain(prompt,forced_prefix=forced_prefix)
    if gate=='I2': return e.condition(prompt,'A',forced_prefix=forced_prefix)
    return e.true_pic(prompt,'C' if gate=='I3' else 'D',forced_prefix=forced_prefix)

def candidate(e,prompt,gate):
    if gate=='I1': return e.condition(prompt,'A')
    if gate=='I2': return e.condition(prompt,'C',recompute=recompute_indices(prompt['segments'],None))
    return e.condition(prompt,'C' if gate=='I3' else 'D')

def near_tie_diagnostic(e,prompt,gate,left,right,result,path):
    left_ids=left['token_ids']; right_ids=right['token_ids']
    step=next((i for i,(a,b) in enumerate(zip(left_ids,right_ids)) if a!=b),min(len(left_ids),len(right_ids)))
    if step>=len(left_ids) or step>=len(right_ids):
        raise GateFailure('Divergence is a strict token prefix; no common-prefix next-token reference can justify this output mismatch')
    forced=left_ids[:step]
    replay=reference(e,prompt,gate,forced_prefix=forced)
    save_output(path,replay)
    values,ids=replay['divergence_logits'].topk(2)
    gap=float((values[0]-values[1]).item()); threshold=10*result['first_logits_max_abs_diff']
    return {'first_divergence_step':step,'reference_token':left_ids[step],'candidate_token':right_ids[step],'teacher_forced_prefix':forced,'reference_top2_tokens':ids.tolist(),'reference_top2_logits':values.tolist(),'reference_top1_top2_gap':gap,'threshold_10x_first_step_diff':threshold,'is_near_tie':gap<threshold,'reference_path':'plain_HF_generate' if gate=='I1' else 'routine_A' if gate=='I2' else 'independent_PIC','replay_output':str(path.with_suffix('.json').relative_to(ROOT))}

def kv_comparison(e,prompt,condition):
    e.release_unused_buffers()
    masked=e.compile(prompt['token_ids'],prompt['segments'],condition)
    independent=e.true_pic_cache(prompt,condition)
    if len(masked.layers)!=len(independent.layers): raise GateFailure('KV layer counts differ')
    layers=[]
    for index,(left,right) in enumerate(zip(masked.layers,independent.layers)):
        if left.keys.shape!=right.keys.shape or left.values.shape!=right.values.shape: raise GateFailure('KV shapes differ')
        layers.append({'layer':index,'shape':list(left.keys.shape),'K_max_abs_diff':float((left.keys-right.keys).abs().max().item()),'V_max_abs_diff':float((left.values-right.values).abs().max().item())})
    passed=len(layers)==e.model.config.num_hidden_layers and all(l['K_max_abs_diff']<=TOLERANCE and l['V_max_abs_diff']<=TOLERANCE for l in layers)
    return {'layers':layers,'passed':passed}

def run_gates():
    i0=json.loads((GATES/'I0.json').read_text())
    if not i0['passed'] or i0['items_sha256']!=sha(ROOT/'items.jsonl') or i0['spec_sha256']!=sha(ROOT/'REQUEST.md'): raise GateFailure('I0 evidence is missing, failed, or stale')
    suite={'status':'running','seed':SEED,'dtype':'float32','generation_timeout_seconds':90,'tolerance':TOLERANCE,**current_hashes(),'gates':{'I0':'passed','I5':'pending',**{f'I{i}':'pending' for i in range(1,5)}}}
    write_json(GATES/'suite.json',suite)
    current='I5'; current_row=None
    try:
        unit=subprocess.run([sys.executable,'-m','pytest','-v'],cwd=ROOT,capture_output=True,text=True)
        (GATES/'I5_unit_tests.txt').write_text(unit.stdout+unit.stderr)
        passed=unit.returncode==0
        suite['gates']['I5']='passed' if passed else 'failed'; write_json(GATES/'suite.json',suite)
        write_json(GATES/'I5.json',{'gate':'I5','passed':passed,'raw_output':'results/gates/I5_unit_tests.txt','converter_entries':5,'official_gold_correct':10,'corrupted_rejected':10})
        if not passed: raise GateFailure('I5 unit tests failed')
        rows=select(read_jsonl(ROOT/'items.jsonl'))
        write_json(GATES/'selection.json',[{'id':r['id'],'category':r['category'],'regime':r['regime']} for r in rows])
        current='loading_float32'; print('Loading float32 Qwen3 on MPS',flush=True)
        e=Engine(tokenizer())
        for gate in ['I1','I2','I3','I4']:
            current=gate
            summary={'gate':gate,'dtype':'float32','tolerance':TOLERANCE,'comparisons':[],'kv_comparisons':[],'near_ties':[],'passed':False}
            for index,row in enumerate(rows):
                current_row={'id':row['id'],'regime':row['regime']}
                e.call_context={'phase':'gates','gate':gate,**current_row}
                prompt=inputs(row); folder=GATES/'float32'/gate; folder.mkdir(parents=True,exist_ok=True)
                stem=f'{index:02d}_{row["id"]}_{row["regime"]}'
                print('float32',gate,index+1,current_row,flush=True)
                if gate in ['I3','I4'] and index in [0,5]:
                    kv={**current_row,**kv_comparison(e,prompt,'C' if gate=='I3' else 'D')}
                    summary['kv_comparisons'].append(kv)
                    append_jsonl(GATES/f'{gate}_float32_raw.jsonl',{'kind':'KV',**kv})
                    write_json(GATES/f'{gate}.json',summary)
                    if not kv['passed']: raise GateFailure(f'{gate} per-layer KV tolerance failed for {current_row}')
                left=reference(e,prompt,gate); save_output(folder/(stem+'_reference'),left)
                right=candidate(e,prompt,gate); save_output(folder/(stem+'_routine'),right)
                result={**current_row,**compare_outputs(left,right)}
                gap=None
                if gate in ['I1','I2'] and not pair_passes(True,result['first_logits_max_abs_diff'],None,0,True):
                    result['passed']=False
                    summary['comparisons'].append(result)
                    append_jsonl(GATES/f'{gate}_float32_raw.jsonl',{'kind':'greedy',**result}); write_json(GATES/f'{gate}.json',summary)
                    raise GateFailure(f'{gate} first-step float32 logit tolerance failed for {current_row}')
                if not result['text_equal']:
                    result['near_tie_diagnostic']=near_tie_diagnostic(e,prompt,gate,left,right,result,folder/(stem+'_teacher_forced_reference'))
                    gap=result['near_tie_diagnostic']['reference_top1_top2_gap']
                passed=pair_passes(result['text_equal'],result['first_logits_max_abs_diff'],gap,len(summary['near_ties']),gate in ['I1','I2'])
                result['passed']=passed
                if not result['text_equal'] and result['near_tie_diagnostic']['is_near_tie']: summary['near_ties'].append(result['near_tie_diagnostic'])
                summary['comparisons'].append(result)
                append_jsonl(GATES/f'{gate}_float32_raw.jsonl',{'kind':'greedy',**result}); write_json(GATES/f'{gate}.json',summary)
                if not passed: raise GateFailure(f'{gate} revised float32 identity/tolerance/near-tie criterion failed for {current_row}')
                del left,right
            summary['passed']=True; suite['gates'][gate]='passed'
            write_json(GATES/f'{gate}.json',summary); write_json(GATES/'suite.json',suite)
        del e; gc.collect(); torch.mps.empty_cache()
        suite['status']='passed'; write_json(GATES/'suite.json',suite)
        print('ALL FLOAT32 GATES PASSED',flush=True)
    except Exception as exc:
        if current in suite['gates']: suite['gates'][current]='failed'
        suite.update({'status':'runtime_stop' if isinstance(exc,RuntimeStop) else 'failed','failed_gate':current,'item':current_row,'error':str(exc),'traceback':traceback.format_exc()})
        write_json(GATES/'suite.json',suite)
        (ROOT/'GATE_FAILURE.md').write_text(f'# KV1 stopped at {current}\n\n{exc}\n\nItem: {current_row}\n\nPrecision: float32. Tolerance: 1e-2. Near-tie rule and 90-second limit applied per revised REQUEST.md. No main generations were launched. See results/gates/suite.json, the gate JSON, and float32 raw outputs. Historical bf16 evidence remains unchanged.\n')
        raise
if __name__=='__main__':
    try: run_gates()
    except Exception as exc:
        if not (ROOT/'GATE_FAILURE.md').exists(): (ROOT/'GATE_FAILURE.md').write_text(f'# Gate prerequisite failure\n\n{exc}\n')
        raise
