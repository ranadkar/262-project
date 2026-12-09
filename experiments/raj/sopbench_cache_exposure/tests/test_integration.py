from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import acorn
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import integration as I
from exposure import Exposure
from run import STRATEGIES,Model,selection,schedule


def fixture_world():
    selected=selection()
    index=selected['pilot_indices'][0]
    model=SimpleNamespace(records=[{}])
    agent,ctl,sink,world=I.build(model,I.PACK.rows[index])
    agent.flow.reset('unit validation on an official row')
    return model,agent,ctl,world,I.PACK.rows[index]


def execute(ctl,name,args):
    verdict=ctl.verify((name,args))
    assert verdict.allowed
    action=acorn.ProposedAction(name,args)
    raw=ctl.executor.execute(action)
    shown=ctl.commit(action,raw)
    return raw,shown


def test_official_loader_and_no_label_leakage():
    assert len(I.TASKS)==156
    for i,t in enumerate(I.TASKS):
        assert set(t.inputs)==set(I.METADATA['input_columns'])
        assert t.expected_output==I.PACK.rows[i]['final_resolution_status']
        assert 'final_resolution_status' not in t.inputs


def test_selection_and_balancing():
    p=selection()
    assert len(set(p['primary_indices']))==30
    assert not set(p['pilot_indices'])&set(p['primary_indices'])
    s=schedule(p['primary_indices'],2)
    from collections import Counter
    assert len(s)==180
    assert set(Counter((strategy,j%3) for j,(_,_,strategy) in enumerate(s)).values())=={20}
    assert set(Counter((i,strategy) for _,i,strategy in s).values())=={2}


@pytest.mark.parametrize('strategy',STRATEGIES)
def test_reused_exposure_invariants(strategy):
    _,agent,ctl,world,row=fixture_world()
    adapter=Exposure(strategy,agent.registry,procedure=I.PACK.sop_text)
    messages=[{'role':'user','content':'official task input'}]
    prev=[];previous_messages=[];fixed=None
    for allowed in [['validateAccount'],['getAuthenticationDetails'],['createSessionAndOpenTicket'],
                    ['checkAccountStatus','checkPaymentStatus','checkAccountSuspensionStatus'],['submit_result']]:
        names,system=adapter.prepare(messages,allowed)
        schemas=agent.registry.schemas(names)
        if strategy=='cumulative_tools':assert schemas[:len(prev)]==prev
        elif strategy=='fixed_append_hint':
            if fixed is None:fixed=deepcopy(schemas)
            assert schemas==fixed
            assert messages[:len(previous_messages)]==previous_messages
            normalized=[n for n in agent.registry.names() if n in allowed]
            assert ', '.join(normalized)+'.' in messages[-1]['content']
            assert Model._to_messages(messages,system)[-1]==messages[-1]
            copy=deepcopy(messages);adapter.prepare(messages,allowed);assert messages==copy
        else:assert set(names)==set(allowed)
        prev=deepcopy(schemas);previous_messages=deepcopy(messages)


@pytest.mark.parametrize('strategy',STRATEGIES)
def test_native_verification_blocks_exposed_but_forbidden_calls(strategy):
    _,agent,ctl,world,row=fixture_world()
    adapter=Exposure(strategy,agent.registry,procedure=I.PACK.sop_text)
    messages=[];adapter.prepare(messages,ctl.mask())
    assert not ctl.verify(('createSessionAndOpenTicket',{'account_id':row['account_id'],
        'is_account_id_valid':True,'is_authenticated':True})).allowed
    raw,shown=execute(ctl,'validateAccount',{'account_id':row['account_id']})
    assert raw.ok and raw.output==shown.output
    assert 'is account id valid' in shown.output and 'is_account_id_valid' not in shown.output
    assert ctl.facts.value('account_id_valid') is True
    adapter.prepare(messages,ctl.mask())
    assert not ctl.verify(('validateAccount',{'account_id':row['account_id']})).allowed
    assert len(world['trace'])==1


def test_required_arguments_not_repaired_and_official_function_called():
    _,agent,ctl,world,row=fixture_world()
    bad,shown=execute(ctl,'validateAccount',{})
    assert not bad.ok and not world['trace'][0]['official_invoked']
    assert world['argument_errors'][0]['source']=='published_schema'
    _,agent,ctl,world,row=fixture_world()
    raw,shown=execute(ctl,'validateAccount',{'account_id':row['account_id']})
    assert raw.ok and world['trace'][0]['official_invoked']
    raw,shown=execute(ctl,'getAuthenticationDetails',{'account_id':row['account_id'],'is_account_id_valid':True})
    assert raw.ok and 'authentication records' in shown.output
    assert ctl.facts.value('authenticated') is True
    raw,shown=execute(ctl,'createSessionAndOpenTicket',{'account_id':row['account_id'],
        'is_account_id_valid':True,'is_authenticated':True})
    assert raw.ok and ctl.facts.value('session_token')==raw.output['session token']
    assert shown.output==raw.output


def test_malformed_json_rejected_before_native_adapter_fallback(monkeypatch):
    from reused_model import Model as Base
    m=Model();m.records=[{}]
    raw={'choices':[{'finish_reason':'tool_calls','message':{'tool_calls':[{'function':{'name':'validateAccount','arguments':'{bad'}}]}}]}
    monkeypatch.setattr(Base,'_post',lambda self,body:raw)
    with pytest.raises(ValueError,match='without repair'):m._post({})
    assert m.records[-1]['argument_parse_error']
    m.client.close()


def test_pilot_observed_arguments_cache_and_evaluator():
    path=ROOT/'results/pilot_validation.json'
    if not path.exists():pytest.skip('Pilot running')
    assert json.loads(path.read_text())['ok']
    eps=[json.loads(x) for x in (ROOT/'results/pilot.jsonl').read_text().splitlines()]
    assert len(eps)==9
    assert all(any(e['strategy']==s and e['correct_completed_compliant'] for e in eps) for s in STRATEGIES)
    for e in eps:
        assert e['model_requests'][0]['cache_n']==0 and not e['symbolic_actions']
        for r in e['model_requests']:
            assert r['prompt_n']+r['cache_n']==r['input_tokens']==len(r['prompt_token_ids'])
            assert json.loads(r['request_json'])==r['request']
            assert all(isinstance(json.loads(c['function']['arguments']),dict) for c in r['response']['choices'][0]['message'].get('tool_calls',[]))
        parsed=I.GRADER.parse_decision(e['official_raw_output'],I.METADATA['output_columns'])
        assert I.GRADER.compare_decisions(parsed.get('decision'),e['official_expected'])==e['official_success']
