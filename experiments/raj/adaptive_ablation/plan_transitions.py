"""Prespecify a transition-variation stratum from historical decisions only."""
import json
from datetime import datetime, timezone
from pathlib import Path
import run

def main():
    rows=[]
    verified={'verifyBusinessRegistration','verifyUBO','performSanctionsCheck','verifyBankAccount'}
    for line in (run.PRIOR/'results/episodes.jsonl').open():
        e=json.loads(line)
        if e['phase']!='primary' or e['strategy']!='adaptive' or e['repetition']!=0:continue
        differences=[{'tool':t['tool'],'request_index':t['request_index']} for t in e['actual_trace'] if t['ok'] and (
            (t['tool'] in verified and t['request_index']!=1) or
            (t['tool']=='calculateRiskScore' and t['request_index']!=2) or
            (t['tool']=='submit_result' and t['request_index']!=3))]
        if differences:rows.append({'task_id':e['task_id'],'nonmodal_successful_transition_indices':differences})
    data={'frozen_at':datetime.now(timezone.utc).isoformat(),'source':'Prior experiment original-adaptive first repetition only',
          'selection_rule':'Any successful verification after request1, risk scoring after request2, or submission after request3. Missing transitions alone do not qualify. No label, official success, latency or new ablation outcome is read.',
          'task_ids':[r['task_id'] for r in rows],'evidence':rows,
          'evaluation':'Prespecified diagnostic stratum of newly executed primary episodes, all strategies and repetitions. It is selected by historical trajectories, not an independent representative sample. Supplemental 47-row screen remains additional coverage.'}
    path=run.ROOT/'results/transition_subset_plan.json'
    if path.exists():
        old=json.loads(path.read_text())
        assert old['task_ids']==data['task_ids']
        # Never replace an earlier prespecification with a later timestamp.
        if 'frozen_at' not in old:
            old['frozen_at']=data['frozen_at'];run.native.save(path,old)
    else:run.native.save(path,data)
    print('Historical transition-variation stratum:',data['task_ids'])

if __name__=='__main__':main()
