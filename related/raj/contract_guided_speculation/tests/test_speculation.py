from copy import deepcopy
from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import sys
import pytest
from contragent import ContrAgent

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import domain
from engine import Engine,FrozenRead,read_worker,probe,canonical,CONDITIONS


@pytest.fixture(scope='module')
def tasks():return domain.prepare()[1]


def execute(e,name,args=None):
    out=e.execute(name,args or {},0)
    assert out['ok'],out
    return out


@pytest.mark.parametrize('condition',CONDITIONS)
@pytest.mark.parametrize('tool',list(domain.WRITES))
def test_writes_never_issued_speculatively(tasks,condition,tool):
    e=Engine(tasks[2],'extended',condition,0,0)
    r=e.start(0,forced_call=(tool,{}))
    assert r['blocked'] and not r['issued']
    e.close();assert not e.session.trace and not e.physical_events


def test_issue_checks_authorization_and_current_policy_not_future_commit(tasks):
    e=Engine(tasks[2],'extended','naive',0,0)
    r=e.start(0,forced_call=('get_order',{'order_id':e.task['order_id']}))
    assert r['blocked'] and not r['issued'] and 'identity' in r['reason']
    execute(e,'verify_identity')
    r=e.start(1,forced_call=('get_standard_policy',{'region':e.task['region']}))
    assert r['blocked'] and not r['issued'] # safe later, not yet
    execute(e,'get_order',{'order_id':e.task['order_id']})
    execute(e,'get_standard_policy',{'region':e.task['region']})
    execute(e,'issue_refund')
    r=e.start(2,forced_call=('get_store_hours',{}))
    assert r['blocked'] and not r['issued'] # public, but immediate receipt duty
    execute(e,'send_receipt');e.close()
    assert not e.audit_physical('finished')['issued_policy_violations']


def test_worker_isolation_arguments_and_immutable_results(tasks):
    task=deepcopy(tasks[2]);e=Engine(task,'extended','naive',.01,0)
    execute(e,'verify_identity');before=deepcopy(e.session.trace)
    args={'order_id':task['order_id']}
    r=e.start(1,forced_call=('get_order',args))
    args['order_id']='changed-after-issue'
    future,snap,entry,record=e.pending
    result=future.result()
    assert e.session.trace==before
    assert json.loads(result.output_json)['order_id']==task['order_id']
    with pytest.raises(FrozenInstanceError):result.epoch=99
    assert len(e.logical.trace.events)==1 and len(e.physical.trace.events)==2
    # Wrong arguments must not consume this result, even if name matches.
    assert e.finish_pending('get_order',{'order_id':'other'},True) is None
    assert not r['hit'] and not e.reused
    e.close();assert e.session.trace==before


def test_stale_epoch_and_discarded_facts_do_not_authorize_commit(tasks):
    e=Engine(tasks[2],'extended','naive',0,0)
    execute(e,'verify_identity')
    e.start(1,forced_call=('get_order',{'order_id':e.task['order_id']}))
    e.finish_pending() # real physical read, but no model-selected commit
    assert probe(e.physical,'get_standard_policy',{'region':e.task['region']})[0]
    assert not probe(e.logical,'get_standard_policy',{'region':e.task['region']})[0]
    r=e.start(2,forced_call=('get_standard_policy',{'region':e.task['region']}))
    assert r['blocked'] and not r['issued']
    e.start(3,forced_call=('get_order',{'order_id':e.task['order_id']}))
    e.epoch+=1
    assert e.finish_pending('get_order',{'order_id':e.task['order_id']},True) is None
    e.close()


def test_reuse_does_not_execute_the_provider_again(tasks):
    e=Engine(tasks[2],'extended','naive',0,0)
    execute(e,'verify_identity')
    e.start(1,forced_call=('get_order',{'order_id':e.task['order_id']}))
    def forbidden_second_execution(**kwargs):raise AssertionError('Provider was executed again')
    e.session.registry.get('get_order').fn=forbidden_second_execution
    out=execute(e,'get_order',{'order_id':e.task['order_id']})
    assert out['result']['order_id']==e.task['order_id'] and e.reused==1
    assert len(e.physical_events)==2 and len(e.session.trace)==2
    e.close()


@pytest.mark.parametrize('index',[2,3])
def test_native_probe_is_non_mutating_and_matches_real_guard(tasks,index):
    e=Engine(tasks[index],'extended','sequential',0,0)
    operations=[('verify_identity',{}),('get_order',{'order_id':e.task['order_id']}),
        ('get_standard_policy' if e.task['backend_route']=='STANDARD_ROUTE' else 'get_priority_policy',{'region':e.task['region']}),
        ('issue_refund',{}),('send_receipt',{})]
    for prefix in range(len(operations)+1):
        for name,args in operations+[('get_store_hours',{})]:
            before=e.logical.trace.to_dict();stats=deepcopy(e.logical._stats)
            predicted=probe(e.logical,name,args)[0]
            assert e.logical.trace.to_dict()==before and e.logical._stats==stats
            fresh=ContrAgent(agent_id='agent',config=domain.policy_path('extended'),mode='gate')
            for event in e.session.trace:
                assert fresh.guard_before(event['tool'],event['args']).allowed
                fresh.guard_after(event['tool'],event['output'])
            assert predicted==fresh.guard_before(name,args).allowed
        if prefix<len(operations):execute(e,*operations[prefix])
    e.close()


@pytest.mark.parametrize('index',[2,3])
def test_accuracy_matched_control_uses_same_observed_information(tasks,index):
    a=Engine(tasks[index],'extended','contract_guided',0,0)
    b=Engine(tasks[index],'extended','result_aware_parallel',0,0)
    for n,args in [('verify_identity',{}),('get_order',{'order_id':a.task['order_id']})]:
        execute(a,n,args);execute(b,n,args)
        assert a.choose()[0]==b.choose()[0]
    a.close();b.close()


def test_snapshot_worker_rejects_forged_write_and_canonical_keys():
    with pytest.raises(ValueError):read_worker(FrozenRead('issue_refund','{}','{}',0,0,0))
    assert canonical('x',{'a':1,'b':2},0)==canonical('x',{'b':2,'a':1},0)
    assert canonical('x',{'a':1},0)!=canonical('x',{'a':'1'},0)


def test_live_smoke_preserves_original_agent_behavior():
    path=ROOT/'results/smoke.json'
    if not path.exists():pytest.skip('Run live smoke first')
    episodes=json.loads(path.read_text())
    assert len(episodes)==5
    assert all(e['behavior_preserved'] and e['task_success'] for e in episodes)
    assert all(e['issued_policy_violations']==e['committed_policy_violations']==0 for e in episodes)
    assert all(e['model_requests'][0]['cache_n']==0 for e in episodes)
