"""Complete all six order permutations for the single divergent screen case.

The first three planned repetitions are preserved. Three further repetitions
cover the missing permutations; no policy or task is changed. These remain
repeated measurements of ONE task, not six independent benchmark tasks.
"""
import itertools
import json
from datetime import datetime, timezone
import run
from policies import STRATEGIES


def main():
    root=run.ROOT
    first=[json.loads(line) for line in (root/'results/variation_episodes.jsonl').open()]
    assert len(first)==9,'Wait for the planned followup to finish'
    tasks=json.loads((root/'results/variation_subset.json').read_text())['task_ids']
    assert len(tasks)==1
    permutations=list(itertools.permutations(STRATEGIES))
    plan={'frozen_at':datetime.now(timezone.utc).isoformat(),'task_ids':tasks,
          'reason':'With one selected task, the first three permutations are not position-balanced. Preserve all original nine measurements and execute the remaining three permutations to balance each policy across positions. No selection based on correctness or latency; no policy changes.',
          'permutations':[list(p) for p in permutations[3:]],'repetitions':[3,4,5],
          'interpretation':'Six repeated measurements of one trajectory-selected official task; no task-population uncertainty interval or completed-task benefit claim from a failed workflow.'}
    run.native.save(root/'results/variation_balance_plan.json',plan)
    pack=run.native.load_pack(run.native.PACK_DIR);index={r['business_id']:r for r in pack.rows};model=run.LocalModel()
    with (root/'results/variation_balance.jsonl').open('x') as out:
        for rep,order in enumerate(permutations[3:],3):
            for strategy in order:
                e=run.episode(model,pack,index,tasks[0],strategy,'variation_balance',rep,rep)
                run.append(out,e)
    model.erase()


if __name__=='__main__':main()
