"""Reuse the previous native ACORN experiment without modifying its files."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import itertools
import json
import random
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "adaptive_tool_exposure"
sys.path.insert(0, str(PRIOR))
spec = importlib.util.spec_from_file_location("reused_native_runner", PRIOR / "run.py")
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)
sys.path.remove(str(PRIOR))
from policies import Exposure, STRATEGIES, original

# Redirect output globals only. Tool, auditor, evaluator and episode functions
# are the previous source unchanged. PACK_DIR retains the official prior data.
native.ROOT = ROOT
native.Exposure = Exposure
native.STRATEGIES = STRATEGIES


class LocalModel(native.LocalModel):
    def generate(self, messages, tools, system=None):
        before = len(self.world["trace"])
        successes = sum(e["ok"] for e in self.world["trace"])
        result = super().generate(messages, tools, system)
        self.records[-1].update(tool_call_index_before_request=before,
                                successful_tool_calls_before_request=successes)
        return result


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    previous = {}
    for base in (PRIOR, ROOT.parent / "refund_benchmark"):
        for p in base.rglob("*"):
            if p.is_file() and not set(p.relative_to(base).parts) & {".venv", "vendor", "models", "__pycache__", ".pytest_cache", "slot_cache"}:
                previous[str(p)] = digest(p)
    native.save(ROOT / "results/previous_hashes.json", previous)
    for name, source in [("original_exposure.py", PRIOR/"exposure.py"), ("original_runner.py", PRIOR/"run.py")]:
        assert digest(ROOT/"snapshots"/name) == digest(source)
    chosen = json.loads((PRIOR/"results/selection.json").read_text())
    native.save(ROOT/"results/selection.json", chosen)
    old = json.loads((PRIOR/"results/schedule.json").read_text())
    mapping = {"name_masked_approx":"fixed_name_masked", "full_schema":"turn_schedule", "adaptive":"contract_adaptive"}
    schedule = [{**s, "strategy":mapping[s["strategy"]]} for s in old if s["phase"]=="primary"]
    assert len(schedule)==360
    native.save(ROOT/"results/schedule.json", schedule)
    pack = native.load_pack(native.PACK_DIR)
    remaining = sorted({r["business_id"] for r in pack.rows} - set(chosen["primary_task_ids"]) - set(chosen["pilot_task_ids"]))
    native.save(ROOT/"results/variation_plan.json", {
        "frozen_at":datetime.now(timezone.utc).isoformat(), "screen_task_ids":remaining,
        "selection_rule":"All 47 remaining official KYB rows, excluding the unchanged 40 primary and 3 integration tasks; sorted ID order. No label or correctness filtering.",
        "screen_policy":"contract_adaptive, one run per row, exact-prefix cache on",
        "eligible_if":"Exposure-mode sequence differs from names on request 0 and full thereafter, OR first fetch/verification/risk/submission occurs at different request indices from the primary transition profiles.",
        "followup":"For exposure-divergent screen tasks, execute all three policies three times in balanced order as a separate conditional diagnostic subset. This subset is selected by decision trajectories, never task success or latency. If no exposure divergence exists, no comparison subset is manufactured.",
        "ground_truth_and_contracts":"Unchanged official data and complete native KYB library"})
    def command(*args):return subprocess.check_output(args,text=True,cwd=ROOT).strip()
    native.save(ROOT/"results/environment.json",{
        "recorded_at":datetime.now(timezone.utc).isoformat(),"model":native.MODEL,"seed":native.SEED,
        "prior_environment":json.loads((PRIOR/"results/environment.json").read_text()),
        "gpu":command("nvidia-smi"),"packages":command("uv","pip","freeze"),
        "source_sha256":{str(p.relative_to(ROOT)):digest(p) for p in [ROOT/"run.py",ROOT/"policies.py",ROOT/"serve.sh",ROOT/"pyproject.toml",*sorted((ROOT/"snapshots").glob('*.py'))]},
        "shared_instrumentation":"All arms additionally compute the same fixed-policy state/schema diagnostics; these do not choose the turn schedule's mode. Native model body, episode function, loop, tools, contracts, auditors and grading are reused unchanged.",
        "settings":"Same prior temperature0/seed20261103/max_tokens768/context16384/max_steps18; single slot; cache_prompt true; cache_reuse0; erase before episodes; no symbolic execution."})
    return pack,chosen,schedule


def episode(model,pack,index,key,strategy,phase,rep,run_index):
    e=native.run_episode(model,pack,index[key],strategy,cache=True)
    e.update(phase=phase,repetition=rep,run_index=run_index,episode_id=f"{phase}:r{rep}:{key}:{strategy}")
    for r in e['requests']:
        r['tool_call_index_before_request']=sum(t['request_index']<r['logical_request_index'] for t in e['actual_trace'])
        r['successful_tool_calls_before_request']=sum(t['request_index']<r['logical_request_index'] and t['ok'] for t in e['actual_trace'])
    return e


def append(out,e):
    out.write(json.dumps(e,default=str)+'\n');out.flush()
    print(f"{e['run_index']+1:03d} {e['phase']} r{e['repetition']+1} {e['task_id']} {e['strategy']} success={e['official_success']} complete={e['workflow_complete']} calls={e['llm_calls']} wall={e['wall_s']:.3f}s prefill={e['prefill_tokens']} reused={e['cache_tokens']} switches={[(r['logical_request_index'],r['tool_call_index_before_request'],r['exposure_mode']) for r in e['requests'] if r['exposure_switched']]}",flush=True)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--pilot-only',action='store_true');ap.add_argument('--skip-pilot',action='store_true');ap.add_argument('--screen-only',action='store_true');args=ap.parse_args()
    if not args.pilot_only and not args.screen_only:assert not (ROOT/'results/episodes.jsonl').exists(),'Refusing to overwrite measured results'
    if args.screen_only:
        pack=native.load_pack(native.PACK_DIR);chosen=json.loads((ROOT/'results/selection.json').read_text());schedule=[]
    else:pack,chosen,schedule=prepare()
    index={r['business_id']:r for r in pack.rows};model=LocalModel()
    if not args.skip_pilot and not args.screen_only:
        native.validate_cache(model)
        pilots=[]
        for key in chosen['pilot_task_ids']:
            for strategy in STRATEGIES:
                e=episode(model,pack,index,key,strategy,'integration',0,len(pilots));pilots.append(e)
                native.save(ROOT/'results/integration.json',pilots)
                print('PILOT',key,strategy,e['official_success'],e['workflow_complete'],e['error'],flush=True)
        assert all(any(e['workflow_complete'] for e in pilots if e['strategy']==s) for s in STRATEGIES)
    if args.pilot_only:return
    if not args.screen_only:
        # Pilots warmed all policy paths; a repeat prefix probe warms the server
        # before --skip-pilot without becoming a measured benchmark episode.
        if args.skip_pilot:native.validate_cache(model)
        with (ROOT/'results/episodes.jsonl').open('x') as out:
            for i,s in enumerate(schedule):append(out,episode(model,pack,index,s['task_id'],s['strategy'],'primary',s['repetition'],i))
    plan=json.loads((ROOT/'results/variation_plan.json').read_text());divergent=[]
    with (ROOT/'results/variation_screen.jsonl').open('x') as out:
        for i,key in enumerate(plan['screen_task_ids']):
            e=episode(model,pack,index,key,'contract_adaptive','variation_screen',0,i);append(out,e)
            modes=[r['exposure_mode'] for r in e['requests']]
            if modes!=['names']+['full']*(len(modes)-1):divergent.append(key)
    native.save(ROOT/'results/variation_subset.json',{'selection':'Prespecified decision-divergence rule, not outcomes','task_ids':divergent})
    if divergent:
        perms=list(itertools.permutations(STRATEGIES));block=0
        with (ROOT/'results/variation_episodes.jsonl').open('x') as out:
            for rep in range(3):
                keys=list(divergent);random.Random(native.SEED+rep).shuffle(keys)
                for key in keys:
                    for strategy in perms[block%6]:append(out,episode(model,pack,index,key,strategy,'variation_followup',rep,block))
                    block+=1
    model.erase();print('Completed 360 primary episodes and',len(plan['screen_task_ids']),'official variation screens; divergent subset',divergent,flush=True)


if __name__=='__main__':main()
