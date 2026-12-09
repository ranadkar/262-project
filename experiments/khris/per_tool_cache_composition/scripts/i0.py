"""Full-input segmentation and cross-order per-tool token identity gate."""
import hashlib
import json
from .common import ROOT, read_jsonl, write_json, sha, tokenizer
from .data import segment_prompt

def token_hash(ids):
    return hashlib.sha256(json.dumps(ids,separators=(',',':')).encode()).hexdigest()

def tool_slices(v,tools):
    return {tool['function']['name']:[t for t,s in zip(v['token_ids'],v['segments']) if s==index] for index,tool in enumerate(tools,1)}

def validate_i0(rows):
    concatenation=True; straddles=[]; mismatches=[]; identities=[]; variants=0
    for row in rows:
        canonical=tool_slices(row,row['tools'])
        hashes={name:{'A':token_hash(ids)} for name,ids in canonical.items()}
        for condition,v in [('A',row),*row['permutations'].items()]:
            variants+=1
            count=len(row['tools'])+2
            joined=[t for label in range(count) for t,s in zip(v['token_ids'],v['segments']) if s==label]
            concatenation &= joined==v['token_ids'] and len(v['segments'])==len(v['token_ids']) and set(v['segments'])==set(range(count))
            if v['straddles']: straddles.append({'id':row['id'],'regime':row['regime'],'condition':condition,'tokens':v['straddles']})
            if condition!='A':
                assert sorted(v['order'])==list(range(len(row['tools'])))
                tools=[row['tools'][i] for i in v['order']]
                for name,ids in tool_slices(v,tools).items():
                    hashes[name][condition]=token_hash(ids)
                    if ids!=canonical[name]: mismatches.append({'id':row['id'],'regime':row['regime'],'condition':condition,'tool':name,'canonical_ids':canonical[name],'variant_ids':ids})
        identities.extend({'id':row['id'],'regime':row['regime'],'tool':name,'length':len(canonical[name]),'hashes':h} for name,h in hashes.items())
    canonical_straddles=sum(bool(r['straddles']) for r in rows)
    passed=concatenation and not mismatches and canonical_straddles==0 and len(straddles)==0
    return {'gate':'I0','boundary_rule':'JSON line plus following newline; newline after <tools> in S; </tools> starts Q','canonical_prompts':len(rows),'all_variants':variants,'exact_token_slice_concatenation':bool(concatenation),'canonical_straddling_prompts':canonical_straddles,'all_straddling_variants':len(straddles),'straddles':straddles,'tool_token_identity_across_permutations':not mismatches,'tool_comparisons':len(rows)*len(rows[0]['tools'])*3,'tool_identity_mismatches':mismatches,'per_tool_identity_hashes':identities,'passed':bool(passed)}

def refresh_example(rows,tok):
    row=rows[0]
    with (ROOT/'segmentation_example.txt').open('w') as f:
        for label in range(22):
            ix=[i for i,s in enumerate(row['segments']) if s==label]
            name='S' if label==0 else 'Q' if label==21 else 'T'+str(label)
            f.write(f'\n=== {name} tokens [{ix[0]}, {ix[-1]+1}) ===\n')
            f.write(tok.decode([row['token_ids'][i] for i in ix]))

def rerun(resegment=False):
    rows=read_jsonl(ROOT/'items.jsonl'); assert len(rows)==200
    tok=tokenizer(); old_hash=sha(ROOT/'items.jsonl')
    for row in rows:
        for condition,v in [('A',row),*row['permutations'].items()]:
            tools=row['tools'] if condition=='A' else [row['tools'][i] for i in v['order']]
            actual=segment_prompt(tok,tools,row['user'])
            assert actual['text']==v['text'] and actual['token_ids']==v['token_ids']
            if resegment:
                for key in ['segments','straddles','char_boundaries']: v[key]=actual[key]
            else:
                assert all(v[k]==actual[k] for k in actual)
    if resegment:
        temp=ROOT/'items.jsonl.tmp'
        with temp.open('w') as f:
            for row in rows: f.write(json.dumps(row,ensure_ascii=False)+'\n')
        temp.replace(ROOT/'items.jsonl')
    result=validate_i0(rows)
    result.update({'items_sha256':sha(ROOT/'items.jsonl'),'spec_sha256':sha(ROOT/'REQUEST.md'),'rendered_text_and_full_token_ids_preserved':True})
    if resegment: result['pre_amendment_items_sha256']=old_hash
    write_json(ROOT/'results/gates/I0.json',result)
    refresh_example(rows,tok)
    print(json.dumps({k:v for k,v in result.items() if k not in ['per_tool_identity_hashes','straddles']},indent=2))
    if not result['passed']:
        (ROOT/'GATE_FAILURE.md').write_text('# I0 failed under approved segmentation rule\n\nSee results/gates/I0.json for raw evidence. Model inference and the main run are prohibited.\n')
        raise RuntimeError('I0 failed')
    return result
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(); parser.add_argument('--resegment',action='store_true')
    rerun(parser.parse_args().resegment)
