"""Read-only assessment of a proposed change to REQUEST.md §6.1.

This does not rewrite items, gates, or the specification and never runs a model.
"""
import json
from .common import ROOT, read_jsonl, tokenizer, write_json

def inspect():
    tok=tokenizer(); rows=read_jsonl(ROOT/'items.jsonl'); examples=[]; original=0; proposed=0; total=0
    for row in rows:
        for condition,v in [('A',row),*row['permutations'].items()]:
            total+=1
            encoded=tok(v['text'],return_offsets_mapping=True,add_special_tokens=False)
            assert encoded['input_ids']==v['token_ids']
            boundaries=[b+1 for b in v['char_boundaries']]
            assert v['text'][boundaries[-1]-1]=='\n'
            original+=bool(v['straddles'])
            straddles=[]
            for index,(a,b) in enumerate(encoded['offset_mapping']):
                crossed=[p for p in boundaries if a<p<b]
                if crossed: straddles.append({'token':index,'offset':[a,b],'boundaries':crossed})
            proposed+=bool(straddles)
            if len(examples)<3:
                examples.append({'id':row['id'],'regime':row['regime'],'condition':condition,
                    'original_straddles':[dict(s,decoded=tok.decode([v['token_ids'][s['token']]])) for s in v['straddles'][:3]],'proposed_straddles':straddles})
    out={'status':'proposal_only_not_applied','variants_checked':total,'original_straddling_variants':original,'proposed_straddling_variants':proposed,'proposal':'Start each tool at the first character of its JSON line; include the following newline in that tool segment. Prefix includes newline after <tools>. Q starts after newline following last JSON line.','full_prompt_token_ids_unchanged':True,'examples':examples}
    write_json(ROOT/'results/gates/boundary_diagnostic.json',out)
    print(json.dumps(out,indent=2))
if __name__=='__main__': inspect()
