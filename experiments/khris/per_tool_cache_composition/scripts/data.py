import bisect
import copy
import json
import random
from pathlib import Path
import numpy as np
import bfcl_eval
from .common import ROOT, SEED, EMBED, derived_seed, read_jsonl, write_json, append_jsonl, sha, tokenizer

TYPES={'dict':'object','float':'number','tuple':'array','int':'integer','str':'string','bool':'boolean','list':'array','double':'number','long':'integer','any':None}
def convert_tool(function):
    def schema(x):
        if isinstance(x,list): return [schema(v) for v in x]
        if not isinstance(x,dict): return x
        out={k:schema(v) for k,v in x.items()}
        if 'type' in x and isinstance(x['type'],str):
            t=TYPES.get(x['type'],x['type'])
            if t is None: out.pop('type',None)
            else: out['type']=t
        return out
    return {'type':'function','function':{'name':function['name'],'description':function.get('description',''),'parameters':schema(copy.deepcopy(function['parameters']))}}

def render(tok,tools,user):
    return tok.apply_chat_template([{'role':'user','content':user}],tools=tools,add_generation_prompt=True,tokenize=False)

def segment_prompt(tok,tools,user):
    text=render(tok,tools,user)
    lines=[]; offset=0
    for line in text.splitlines(keepends=True):
        try: obj=json.loads(line)
        except ValueError: obj=None
        if isinstance(obj,dict) and obj.get('type')=='function' and 'function' in obj:
            lines.append((offset,len(line.rstrip('\n')),obj))
        offset+=len(line)
    if len(lines)!=len(tools) or [l[2] for l in lines]!=tools:
        raise ValueError('Chat template tool JSON lines do not match ordered input tools')
    boundaries=[start for start,_,_ in lines]+[lines[-1][0]+lines[-1][1]+1]
    if text[boundaries[-1]-1:boundaries[-1]]!="\n" or not text[boundaries[-1]:].startswith("</tools>"):
        raise ValueError("Expected newline after final tool, followed by </tools>")
    encoded=tok(text,return_offsets_mapping=True,add_special_tokens=False)
    labels=[]; straddles=[]
    for i,(start,end) in enumerate(encoded['offset_mapping']):
        label=bisect.bisect_right(boundaries,max(start,end-1))
        labels.append(label)
        crossed=[b for b in boundaries if start<b<end]
        if crossed: straddles.append({'token':i,'offset':[start,end],'boundaries':crossed,'assigned':label})
    assert set(labels)==set(range(len(tools)+2))
    ids=encoded['input_ids']
    assert [x for s in range(len(tools)+2) for x,l in zip(ids,labels) if l==s]==ids
    return {'text':text,'token_ids':ids,'segments':labels,'straddles':straddles,'char_boundaries':boundaries}

def prepare():
    if (ROOT/'items.jsonl').exists():
        raise RuntimeError('items.jsonl already exists; preparation is immutable. Audit or explicitly remove before rebuilding.')
    data=Path(bfcl_eval.__file__).parent/'data'
    categories=['simple_python','multiple','parallel','parallel_multiple','live_simple','live_multiple']
    sources={c:read_jsonl(data/f'BFCL_v4_{c}.json') for c in categories}
    manifests=[]
    for c in categories:
        p=data/f'BFCL_v4_{c}.json'; manifests.append({'category':c,'role':'questions','file':str(p.relative_to(ROOT)),'sha256':sha(p),'entries':len(sources[c])})
    answers={}
    for c in ['multiple','live_multiple']:
        p=data/f'possible_answer/BFCL_v4_{c}.json'
        answers[c]={r['id']:r['ground_truth'] for r in read_jsonl(p)}
        manifests.append({'category':c,'role':'answers','file':str(p.relative_to(ROOT)),'sha256':sha(p),'entries':len(answers[c])})
    pool={}; conflicts=[]
    for cat,entries in sources.items():
        for e in entries:
            if e.get('language','Python').lower()!='python': continue
            for f in e['function']:
                if f['name'] in pool and pool[f['name']]!=f: conflicts.append(f['name'])
                pool.setdefault(f['name'],f)
    names=sorted(pool); functions=[pool[n] for n in names]
    from sentence_transformers import SentenceTransformer
    env=json.loads((ROOT/'environment.json').read_text())
    embedder=SentenceTransformer(EMBED,revision=env['models'][EMBED],cache_folder=str(ROOT/'.runtime/hf'),device='mps')
    emb=embedder.encode([f['name']+': '+f.get('description','') for f in functions],normalize_embeddings=True,batch_size=64,show_progress_bar=True)
    np.save(ROOT/'.runtime/pool_embeddings.npy',emb)
    tok=tokenizer(); result=[]; dropped=[]
    for cat in ['multiple','live_multiple']:
        candidates=sources[cat].copy(); random.Random(derived_seed(cat,'sample')).shuffle(candidates)
        accepted=0
        for e in candidates:
            reason=None
            gold=answers[cat].get(e['id'])
            if e.get('language','Python').lower()!='python': reason='not_python'
            elif not gold or len(gold)!=1 or len(gold[0])!=1: reason='not_one_gold_call'
            elif not 2<=len(e['function'])<=20: reason='original_tool_count'
            if reason:
                dropped.append({'id':e['id'],'category':cat,'reason':reason}); continue
            gold_name=next(iter(gold[0]))
            gold_f=next((f for f in e['function'] if f['name']==gold_name),None)
            if gold_f is None:
                dropped.append({'id':e['id'],'category':cat,'reason':'gold_name_not_in_functions'}); continue
            user=next(m['content'] for m in e['question'][0] if m['role']=='user')
            excluded={f['name'] for f in e['function']}
            eligible=[i for i,n in enumerate(names) if n not in excluded]
            vector=embedder.encode([gold_f['name']+': '+gold_f.get('description','')],normalize_embeddings=True,show_progress_bar=False)[0]
            similarity=emb@vector
            near=[int(i) for i in np.argsort(-similarity,kind='stable') if names[i] not in excluded and similarity[i]<0.98]
            rows=[]
            for regime in ['random','similar']:
                chosen=(random.Random(derived_seed(e['id'],regime,'distractors')).sample(eligible,20-len(excluded)) if regime=='random' else near[:20-len(excluded)])
                tools=[convert_tool(f) for f in e['function']]+[convert_tool(functions[i]) for i in chosen]
                assert len(tools)==20 and len({t['function']['name'] for t in tools})==20
                seed=derived_seed(e['id'],regime,'canonical'); random.Random(seed).shuffle(tools)
                row={'id':e['id'],'category':cat,'regime':regime,'user':user,'tools':tools,'functions':e['function'],'gold':gold,'permutation_seed':seed,
                     'distractors':[{'name':names[i],'gold_cosine':float(similarity[i])} for i in chosen], 'permutations':{}}
                row.update(segment_prompt(tok,tools,user))
                too_long=len(row['token_ids'])>8000
                for b in ['B1','B2','B3']:
                    seed_b=derived_seed(e['id'],regime,b); order=list(range(20)); random.Random(seed_b).shuffle(order)
                    seg=segment_prompt(tok,[tools[i] for i in order],user)
                    row['permutations'][b]={'order':order,'permutation_seed':seed_b,**seg}
                    too_long=too_long or len(seg['token_ids'])>8000
                if too_long: reason='rendered_prompt_over_8000'
                rows.append(row)
            if reason:
                dropped.append({'id':e['id'],'category':cat,'reason':reason,'lengths':[len(r['token_ids']) for r in rows]}); continue
            result.extend(rows); accepted+=1
            print(cat,accepted,e['id'],flush=True)
            if accepted==50: break
        if accepted!=50: raise RuntimeError('Insufficient eligible items')
    assert len(result)==200
    with (ROOT/'items.jsonl').open('w') as f:
        for row in result: f.write(json.dumps(row,ensure_ascii=False)+'\n')
    write_json(ROOT/'data_manifest.json',{'source':'official bfcl-eval package','version':env['packages']['bfcl-eval'],'files':manifests,'seed':SEED,'pool_unique_names':len(pool),'pool_name_conflicts':sorted(set(conflicts)),'dedup_policy':'first occurrence in fixed category and source-row order','drops':dropped,'embedding':{'model':EMBED,'revision':env['models'][EMBED],'text':'name + ": " + description','normalized':True}})
    example=result[0]
    with (ROOT/'segmentation_example.txt').open('w') as f:
        for label in range(22):
            positions=[i for i,l in enumerate(example['segments']) if l==label]
            f.write(f'\n=== {"S" if label==0 else "Q" if label==21 else "T"+str(label)} tokens [{positions[0]}, {positions[-1]+1}) ===\n')
            f.write(tok.decode([example['token_ids'][i] for i in positions]))
    from .i0 import validate_i0
    raw=validate_i0(result)
    write_json(ROOT/'results/gates/I0.json',raw)
    if not raw['passed']: raise RuntimeError('I0 segmentation/token-identity gate failed')
if __name__=='__main__': prepare()
