"""Audit actual engine counters and aggregate paired system-cost measurements."""
from pathlib import Path
import json,hashlib,statistics,random,sys
import numpy as np
from transformers import AutoTokenizer
from e5_domain import common_prefix
ROOT=Path(__file__).resolve().parents[1]
rows=[json.loads(x) for x in (ROOT/'results/requests.jsonl').read_text().splitlines()]
protocol=json.loads((ROOT/'configs/protocol.json').read_text());tok=AutoTokenizer.from_pretrained('/tmp/ucb-qwen3-4b')
# Import fixture only after the run is finished, so no model is loaded by this audit.
from run_e5 import fixture
checks=dict(unique_960_requests=len(rows)==960==len({(r['workload'],r['condition'],r['cache_kind'],r['trial']) for r in rows}),
 exact_group_counts=True,cold_caches_empty=True,warm_caches_evaluated=True,actual_offsets_match_prefill=True,actual_model_calls_match=True,
 prompt_fixture_hashes_match=True,paired_output_identical=True,all_grammar_valid=True,finite_positive_timings=True,run_sources_unchanged=True)
for path,digest in json.loads((ROOT/'results/run_source_manifest.json').read_text()).items():checks['run_sources_unchanged'] &= hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest
for wid,n,k in protocol['workloads']:
 for c in protocol['conditions']:
  primer=json.loads((ROOT/'configs'/f'{wid}_{c}_primer.json').read_text())
  for kind,count in [('cold',20),('warm',100)]:
   rr=[r for r in rows if (r['workload'],r['condition'],r['cache_kind'])==(wid,c,kind)]
   checks['exact_group_counts'] &= len(rr)==count and {r['trial'] for r in rr}==set(range(count))
   for r in rr:
    p,_=fixture(tok,n,k,c,r['trial']);cached=r['cached_input_tokens'];suf=r['prefill_input_tokens'];output=r['output_tokens']
    prefix=common_prefix(primer['tokens'],p)
    checks['prompt_fixture_hashes_match'] &= r['prompt_sha256']==hashlib.sha256(bytes(np.asarray(p,dtype=np.int32))).hexdigest() and r['token_prefix_agreement']==prefix and len(p)==r['prompt_tokens']
    checks['cold_caches_empty'] &= kind!='cold' or (cached==0 and r['cache_entries_at_fetch']==0 and not r['grammar_cache_hit'])
    checks['warm_caches_evaluated'] &= kind!='warm' or (cached==prefix>0 and r['cache_entries_at_fetch']==1 and r['cache_bytes_at_fetch']>0 and r['grammar_cache_hit'])
    checks['actual_offsets_match_prefill'] &= r['cache_offsets_before']==[cached]*36 and r['cache_offsets_after']==[len(p)+len(output)-1]*36 and cached+suf==len(p)
    checks['actual_model_calls_match'] &= sum(r['model_call_input_lengths'])==suf+len(output)-1 and r['model_call_input_lengths'][-len(output)+1:]==[1]*(len(output)-1)
    checks['paired_output_identical'] &= r['output_text']=='{"tool":"tool_000","args":{}}' and tok.decode(output)==r['output_text']
    checks['all_grammar_valid'] &= r['grammar_valid'] and all(v>0 for v in r['allowed_token_counts'])
    checks['finite_positive_timings'] &= all(np.isfinite(r[t]) and r[t]>0 for t in ('ttft_seconds','prefill_seconds','e2e_seconds','mask_seconds','decode_seconds'))
def metrics(rr):
 result={'n':len(rr)}
 for field in ('prompt_tokens','cached_input_tokens','prefill_input_tokens','token_prefix_agreement','cache_bytes_at_fetch','prefill_seconds','ttft_seconds','e2e_seconds','mask_seconds','decode_seconds','grammar_compile_seconds','cache_fetch_seconds','tokenize_fixture_seconds'):
  vv=[r[field] for r in rr];result[field]=dict(mean=statistics.mean(vv),median=statistics.median(vv),p95=float(np.percentile(vv,95)))
 result['grammar_hits']=sum(r['grammar_cache_hit'] for r in rr)
 return result
summary={};paired={};rng=np.random.default_rng(20261005)
for wid,n,k in protocol['workloads']:
 summary[wid]={c:{kind:metrics([r for r in rows if (r['workload'],r['condition'],r['cache_kind'])==(wid,c,kind)]) for kind in ('cold','warm')} for c in protocol['conditions']}
 paired[wid]={}
 for kind,count in [('cold',20),('warm',100)]:
  paired[wid][kind]={}
  for field in ('ttft_seconds','prefill_seconds','e2e_seconds'):
   dd={r['trial']:r[field] for r in rows if (r['workload'],r['condition'],r['cache_kind'])==(wid,'dynamic',kind)}
   ss={r['trial']:r[field] for r in rows if (r['workload'],r['condition'],r['cache_kind'])==(wid,'stable_mask',kind)}
   d=np.array([dd[i] for i in range(count)]);s=np.array([ss[i] for i in range(count)]);idx=rng.integers(0,count,size=(5000,count))
   delta=d-s;bs=np.mean(delta[idx],axis=1)
   paired[wid][kind][field]=dict(mean_dynamic_minus_stable=float(delta.mean()),ci95_ms=(np.percentile(bs,[2.5,97.5])*1000).tolist(),mean_speedup=float(d.mean()/s.mean()),median_speedup=float(np.median(d)/np.median(s)))
result=dict(checks=checks,requests=len(rows),model_input_tokens=sum(sum(r['model_call_input_lengths']) for r in rows),peak_memory_gb=max(r['peak_memory_gb'] for r in rows))
(ROOT/'results/audit.json').write_text(json.dumps(result,indent=2));(ROOT/'results/summary.json').write_text(json.dumps(dict(summary=summary,paired=paired,acceptance=checks),indent=2));print(json.dumps(result,indent=2));assert all(checks.values())
