import copy
import inspect
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import run
from policies import Exposure, TurnSchedule, original, STRATEGIES


def schemas():
    pack=run.native.load_pack(run.native.PACK_DIR)
    a=run.native.domain.build_agent(None,pack,{},condition='mask',row=pack.rows[0],flow_profile='free')
    return {t['name']:t for t in a.registry.schemas()}


def test_turn_selector_accepts_no_contract_or_schema_inputs():
    assert list(inspect.signature(TurnSchedule.next_mode).parameters)==['self']
    s=TurnSchedule()
    assert [s.next_mode() for _ in range(8)]==['names']+['full']*7


def test_serialization_matches_original_policies():
    ts=list(schemas().values());before=original.stable(ts)
    for name,old in [('fixed_name_masked','name_masked_approx'),('contract_adaptive','adaptive')]:
        new=Exposure(name);reference=original.Exposure(old)
        for i in range(5):
            assert original.stable(new.choose(ts,str(i),i)[0])==original.stable(reference.choose(ts,str(i),i)[0])
    assert original.stable(ts)==before


def test_schedule_does_not_depend_on_state_or_failures():
    ts=list(schemas().values());a,b=Exposure('turn_schedule'),Exposure('turn_schedule')
    for i in range(8):
        xa,da=a.choose(ts,str(i),i)
        xb,db=b.choose(ts,'constant',0)
        assert xa==xb and da['exposure_mode']==db['exposure_mode']


def test_state_history_can_affect_original_late_hysteresis():
    tools=schemas();fetch=[tools[n] for n in ['getBusinessProfile','getBankData','getOwnershipData']]
    complex_=[tools[n] for n in ['verifyUBO','verifyBankAccount','verifyBusinessRegistration']]
    risk=[tools['calculateRiskScore']];submit=[tools['submit_result']]
    p,q=original.Exposure('adaptive'),original.Exposure('adaptive')
    ps=[];qs=[]
    for i,t in enumerate([fetch,complex_,risk,submit]):
        ps.append(p.choose(t,str(i),0)[1]['exposure_mode'])
        qs.append(q.choose(t,'constant',0)[1]['exposure_mode'])
    assert ps==['names','full','full','full']
    assert qs==['names','full','full','names']


def test_native_guard_and_argument_validation_unchanged():
    pack=run.native.load_pack(run.native.PACK_DIR);row=pack.rows[0]
    class Dummy:records=[]
    a,ctl,sink,w=run.native.build(pack,row,Dummy())
    assert not ctl.execute(('verifyBankAccount',{'business_id':row['business_id']})).executed
    assert not w['trace']
    result=ctl.execute(('getBusinessProfile',{'business_id':'wrong'}))
    assert result.executed and not result.result.ok
    assert w['argument_failures'][0]['args']=={'business_id':'wrong'}


def test_task_order_and_condition_balance():
    old=json.loads((run.PRIOR/'results/schedule.json').read_text())
    primary=[s for s in old if s['phase']=='primary']
    assert len(primary)==360
    from collections import Counter
    counts=Counter(tuple(e['strategy'] for e in primary[i:i+3]) for i in range(0,360,3))
    assert len(counts)==6 and set(counts.values())=={20}
    assert all(len(set(e['task_id'] for e in primary if e['repetition']==r))==40 for r in range(3))


def test_behavioral_comparison_ignores_only_random_call_ids():
    from analyze import normalized
    def sample(cid,args):
        message={'tool_calls':[{'id':cid,'function':{'name':'fetch','arguments':args}}]}
        return {'requests':[{'request':{'messages':[message,{'role':'tool','tool_call_id':cid,'content':'actual evidence'}]},'response':{'choices':[{'message':message}]},'exposed_schemas':[],'exposure_mode':'names'}],'actual_trace':[]}
    a=sample('call_A','{"business_id":"biz_001"}')
    b=sample('call_B','{"business_id":"biz_001"}')
    assert normalized(a)==normalized(b)
    c=sample('call_B','{ "business_id":"biz_001"}')
    assert normalized(a)!=normalized(c)
