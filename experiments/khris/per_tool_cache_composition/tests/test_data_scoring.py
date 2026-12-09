import copy
import json
from pathlib import Path
import pytest
from scripts.common import ROOT, read_jsonl
from scripts.data import convert_tool, segment_prompt
from scripts.scoring import parse_calls, score, concrete_gold

DATA = Path(__import__('bfcl_eval').__file__).parent / 'data'

@pytest.mark.parametrize('index', range(5))
def test_converter_official_entries(index):
    entry = read_jsonl(DATA / 'BFCL_v4_multiple.json')[index]
    original = copy.deepcopy(entry)
    for f in entry['function']:
        t = convert_tool(f)
        assert t['type'] == 'function'
        assert t['function']['name'] == f['name']
        assert t['function']['parameters']['type'] == 'object'
        assert '"type": "float"' not in json.dumps(t)
    assert entry == original

@pytest.mark.parametrize('index', range(10))
def test_official_gold_and_corrupted(index):
    entry = read_jsonl(DATA / 'BFCL_v4_multiple.json')[index]
    gold = read_jsonl(DATA / 'possible_answer/BFCL_v4_multiple.json')[index]['ground_truth']
    item = {'functions': entry['function'], 'gold': gold, 'category':'multiple',
            'tools': [convert_tool(f) for f in entry['function']]}
    call = concrete_gold(gold)
    raw = '<tool_call>\n'+json.dumps(call)+'\n</tool_call>'
    assert score(item, raw)['correct']
    call['arguments']['__invalid_parameter__'] = 'bad'
    assert score(item, '<tool_call>'+json.dumps(call)+'</tool_call>')['failure_type'] == 'wrong_args'

@pytest.mark.parametrize('raw,kind', [('hello','no_call'),('<tool_call>{bad}</tool_call>','parse_error'),('<tool_call>{"name":"f","arguments":[]}</tool_call>','parse_error'),('<tool_call>{','parse_error')])
def test_parser_failure(raw,kind):
    assert parse_calls(raw)[1] == kind

def test_failure_priority():
    item={'tools':[{'function':{'name':'right'}},{'function':{'name':'wrong'}}], 'gold':[{'right':{}}]}
    for name,kind in [('ghost','hallucinated_name'),('wrong','wrong_function')]:
        assert score(item,'<tool_call>'+json.dumps({'name':name,'arguments':{}})+'</tool_call>')['failure_type']==kind
