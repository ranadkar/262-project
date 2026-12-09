"""Offline decision replay; counterfactuals are not benchmark episodes."""
from collections import Counter
import json
from pathlib import Path
import run
from policies import Exposure, original

ROOT=Path(__file__).resolve().parent


def main():
    pack=run.native.load_pack(run.native.PACK_DIR)
    agent=run.native.domain.build_agent(None,pack,{},condition='mask',row=pack.rows[0],flow_profile='free')
    schemas={t['name']:t for t in agent.registry.schemas()}
    records=[];profiles=Counter();switches=Counter();reason_counts=Counter();constant_state_diff=[]
    for line in (run.PRIOR/'results/episodes.jsonl').open():
        e=json.loads(line)
        if e['phase']!='primary' or e['strategy']!='adaptive':continue
        replay=original.Exposure('adaptive');no_state=original.Exposure('adaptive');no_failures=original.Exposure('adaptive');turn=Exposure('turn_schedule')
        altered_state=[];altered_failures=[];turn_diffs=[]
        for r in e['requests']:
            i=r['logical_request_index'];tools=[schemas[n] for n in r['admissible_names']]
            state=r['contract_state_key'];failures=r['previous_validation_failures']
            exposed,d=replay.choose(tools,state,failures)
            assert original.stable(exposed)==original.stable(r['exposed_schemas'])
            assert d['exposure_mode']==r['exposure_mode']
            _,d0=no_state.choose(tools,'constant',failures)
            _,df=no_failures.choose(tools,state,0)
            et,dt=turn.choose(tools,state,failures)
            if d0['exposure_mode']!=d['exposure_mode']:altered_state.append(i)
            if df['exposure_mode']!=d['exposure_mode']:altered_failures.append(i)
            if original.stable(et)!=original.stable(exposed):turn_diffs.append(i)
            prefix=sum(t['request_index']<i for t in e['actual_trace'])
            if r['exposure_switched']:
                switches[(i,prefix)]+=1;reason_counts.update(r['decision_reasons'])
            profiles[(i,r['exposure_mode'],tuple(r['decision_reasons']))]+=1
            records.append({'episode_id':e['episode_id'],'task_id':e['task_id'],'request_index':i,'preceding_tool_invocations':prefix,
                'mode':r['exposure_mode'],'switched':r['exposure_switched'],'reasons':r['decision_reasons'],
                'required_argument_count':r['required_argument_count'],'nested_structures':r['nested_structures'],
                'recent_state_changes':r['recent_state_changes'],'contract_state':r['contract_state'],
                'constant_state_replay_mode':d0['exposure_mode'],'zero_failures_replay_mode':df['exposure_mode'],
                'turn_schedule_mode':dt['exposure_mode']})
        constant_state_diff.append({'episode_id':e['episode_id'],'constant_state_different_requests':altered_state,
            'zero_failures_different_requests':altered_failures,'turn_schedule_different_schemas':turn_diffs})
    out={'prior_adaptive_episodes':len(constant_state_diff),
        'switch_counts':[{'request_index_zero_based':i,'preceding_tool_invocations':t,'episodes':n} for (i,t),n in switches.items()],
        'first_switch_reason_counts':dict(reason_counts),
        'constant_state_replay_changed_episodes':sum(bool(e['constant_state_different_requests']) for e in constant_state_diff),
        'zero_failures_replay_changed_episodes':sum(bool(e['zero_failures_different_requests']) for e in constant_state_diff),
        'turn_schedule_different_schema_episodes':sum(bool(e['turn_schedule_different_schemas']) for e in constant_state_diff),
        'decision_profiles':[{'request_index':i,'mode':m,'reasons':list(rs),'n':n} for (i,m,rs),n in profiles.items()],
        'interpretation':'Original state_key values are never parsed: only equality changes are used. First switches are triggered by admissible-schema complexity, indirectly contract-derived, not the recent-state-change threshold. State-change history can affect later hysteresis holds. Constant-state replay changes a signal, not official tasks or performance measurements.',
        'counterfactual_episodes':constant_state_diff}
    run.native.save(ROOT/'results/prior_decision_inspection.json',out)
    run.native.save(ROOT/'results/prior_request_decisions.json',records)
    print({k:v for k,v in out.items() if k not in ('decision_profiles','counterfactual_episodes')})


if __name__=='__main__':main()
