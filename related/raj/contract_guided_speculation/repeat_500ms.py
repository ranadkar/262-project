"""One prespecified repeated measurement at the middle latency; no new tasks."""
from copy import deepcopy
import json
import random
from run import ROOT,RESULTS,Model,save,run_episode,references,preserve
from engine import CONDITIONS
import domain


def main():
    mainfile=RESULTS/'episodes.jsonl'
    assert len(mainfile.read_text().splitlines())==300,'Finish the three-latency comparison first'
    file=RESULTS/'repeat_500ms.jsonl';assert not file.exists(),'Refusing to overwrite repeat'
    model=Model();_,tasks=domain.prepare();refs=references(model,'extended',tasks)
    random.Random(20261117).shuffle(tasks)
    plan=[]
    for j,task in enumerate(tasks):
        order=[CONDITIONS[(k+j)%5] for k in [0,1,4,2,3]]
        if (j//5)%2:order.reverse()
        plan.extend((task,c) for c in order)
    save(RESULTS/'repeat_schedule.json',[{'task_id':t['id'],'condition':c,'read_latency_s':.5} for t,c in plan])
    with file.open('x') as out:
        for j,(task,c) in enumerate(plan):
            e=run_episode(model,task,'extended',c,.5,.1,refs[task['id']])
            e.update(phase='repeat',run_index=j,repetition=1,episode_id=f'extended:{task["id"]}:{c}:500:r1')
            out.write(json.dumps(e,separators=(',',':'))+'\n');out.flush()
            print(f'{j+1:03d}/100 {task["id"]} {c} success={e["task_success"]} same={e["behavior_preserved"]} wall={e["wall_s"]:.3f}s',flush=True)
            assert e['error'] is None and e['behavior_preserved'],e['error']
    model.erase();preserve();print('Completed 100 repeated measurements at 500 ms',flush=True)


if __name__=='__main__':main()
