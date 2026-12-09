import copy
import json
import pytest
from scripts.common import ROOT, read_jsonl, tokenizer
from scripts.data import segment_prompt

def test_approved_json_line_and_following_newline_boundaries():
    item=read_jsonl(ROOT/'items.jsonl')[0]
    tok=tokenizer()
    result=segment_prompt(tok,item['tools'],item['user'])
    assert result['token_ids']==item['token_ids']
    assert result['straddles']==[]
    spans=[]
    for label in range(22):
        ids=[t for t,s in zip(result['token_ids'],result['segments']) if s==label]
        spans.append(tok.decode(ids))
    assert spans[0].endswith('<tools>\n')
    assert spans[-1].startswith('</tools>')
    for text,tool in zip(spans[1:-1],item['tools']):
        assert text.startswith('{') and text.endswith('\n')
        assert json.loads(text)==tool
    assert ''.join(spans)==result['text']

def test_i0_detects_order_dependent_tool_tokens():
    from scripts.i0 import validate_i0
    tools=[{'function':{'name':'f'}},{'function':{'name':'g'}}]
    row={'id':'synthetic','regime':'random','tools':tools,'token_ids':[9,1,2,8], 'segments':[0,1,2,3], 'straddles':[], 'permutations':{}}
    for b in ['B1','B2','B3']:
        row['permutations'][b]={'order':[1,0],'token_ids':[9,2,1,8], 'segments':[0,1,2,3], 'straddles':[]}
    assert validate_i0([row])['tool_token_identity_across_permutations']
    changed=copy.deepcopy(row)
    changed['permutations']['B2']['token_ids'][2]=7
    gate=validate_i0([changed])
    assert not gate['passed']
    assert gate['tool_identity_mismatches'][0]['tool']=='f'

def test_i0_rejects_even_one_straddle_under_updated_gate():
    from scripts.i0 import validate_i0
    tools=[{'function':{'name':'f'}},{'function':{'name':'g'}}]
    rows=[]
    for index in range(100):
        rows.append({'id':str(index),'regime':'random','tools':tools,'token_ids':[9,1,2,8],'segments':[0,1,2,3],'straddles':[], 'permutations':{b:{'order':[1,0],'token_ids':[9,2,1,8],'segments':[0,1,2,3],'straddles':[]} for b in ['B1','B2','B3']}})
    rows[0]['permutations']['B1']['straddles']=[{'token':1}]
    assert not validate_i0(rows)['passed']
