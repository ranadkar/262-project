"""Thirty cache-off episodes, same runner, ten prespecified matched official tasks."""
import itertools
import json
from run import ROOT,RESULTS,STRATEGIES,Model,selection,run_episode,save,preserve


def main():
    assert json.loads((RESULTS/'pilot_validation.json').read_text())['ok']
    assert len((RESULTS/'episodes.jsonl').read_text().splitlines())==180
    file=RESULTS/'control.jsonl'
    assert not file.exists(),'Refusing to overwrite cache-disabled control'
    tasks=selection()['control_indices']
    orders=list(itertools.permutations(STRATEGIES))
    # Six permutations (2 in every position), then three rotations (1 in every
    # position), then one final order. Position counts are exactly 4/3/3.
    orders += [orders[0],orders[3],orders[4],orders[0]]
    plan=[(index,s) for index,order in zip(tasks,orders) for s in order]
    save(RESULTS/'control_schedule.json',[{'task_id':str(i),'strategy':s,'repetition':0} for i,s in plan])
    model=Model();model.cache_enabled=False
    model._post({'model':model.model,'temperature':0,'messages':[{'role':'user','content':'Reply only OK.'}]})
    model.erase()
    with file.open('x') as out:
        for j,(index,strategy) in enumerate(plan):
            e=run_episode(model,index,strategy,cache=False)
            e.update(phase='control',repetition=0,run_index=j,episode_id=f'control:r0:{index}:{strategy}')
            out.write(json.dumps(e,separators=(',',':'),default=str)+'\n');out.flush()
            print(f'{j+1:02d}/30 {e["account_id"]} {strategy} success={e["official_success"]} complete={e["workflow_complete"]} calls={e["llm_calls"]} wall={e["wall_s"]:.3f}s prefill={e["prefill_tokens"]}',flush=True)
    model.erase();preserve()
    print('Completed 30 cache-disabled control episodes',flush=True)


if __name__=='__main__':main()
