"""Check a native warm KV replay against fresh-model logits, outside measurements."""
from pathlib import Path
import json,numpy as np,mlx.core as mx,mlx_lm
from mlx_lm.models.cache import make_prompt_cache
from mlx_lm.server import LRUPromptCache
from run_e5 import Engine,fixture
ROOT=Path(__file__).resolve().parents[1]
model,tok=mlx_lm.load('/tmp/ucb-qwen3-4b');mx.eval(model.parameters());engine=Engine(model);results=[]
for cond in ('dynamic','stable_mask'):
 primer,_=fixture(tok,32,8192,cond);prompt,_=fixture(tok,32,8192,cond,999)
 pc=make_prompt_cache(model);engine.prefill(primer,pc)
 lru=LRUPromptCache(max_size=1);lru.insert_cache('m',primer,pc)
 wc,suffix=lru.fetch_nearest_cache('m',prompt)
 yl,_,_=engine.prefill(suffix,wc);warm=np.array(yl[0,-1,:].astype(mx.float32))
 cc=make_prompt_cache(model);yl,_,_=engine.prefill(prompt,cc);cold=np.array(yl[0,-1,:].astype(mx.float32))
 rms=float(np.sqrt(np.mean((warm-cold)**2)));scale=float(np.sqrt(np.mean(cold**2)));relative=rms/scale
 row=dict(condition=cond,cached_tokens=len(prompt)-len(suffix),max_absolute_logit_difference=float(np.max(np.abs(warm-cold))),rms_difference=rms,relative_rms=relative,argmax_match=int(np.argmax(warm))==int(np.argmax(cold)),snapshot_offsets_unchanged=all(c.offset==len(primer) for c in pc))
 # bfloat16 and different prefill chunk boundaries can cause small rounding differences.
 # Diagnostic only: align chunk ends to absolute positions used by the fresh path.
 ac,aligned_suffix=lru.fetch_nearest_cache('m',prompt)
 lengths=[];pos=0;ay=None
 while pos<len(aligned_suffix):
  take=min(512-ac[0].offset%512,len(aligned_suffix)-pos)
  ay,_=engine.forward(aligned_suffix[pos:pos+take],ac);lengths.append(take);pos+=take
 aligned=np.array(ay[0,-1,:].astype(mx.float32))
 ar=float(np.sqrt(np.mean((aligned-cold)**2)))/scale
 prefix_diffs=[]
 for old,new in zip(pc,cc):
  n=len(prompt)-len(suffix)
  kd=np.array(old.keys[...,:n,:].astype(mx.float32))-np.array(new.keys[...,:n,:].astype(mx.float32))
  vd=np.array(old.values[...,:n,:].astype(mx.float32))-np.array(new.values[...,:n,:].astype(mx.float32))
  prefix_diffs.append(float(max(np.max(np.abs(kd)),np.max(np.abs(vd)))))
 row.update(aligned_relative_rms=ar,aligned_max_abs=float(np.max(np.abs(aligned-cold))),aligned_argmax_match=int(np.argmax(aligned))==int(np.argmax(cold)),aligned_chunk_lengths=lengths,prefix_kv_max_abs_by_layer=prefix_diffs)
 row['passed']=ar<.01 and row['argmax_match'] and row['aligned_argmax_match'] and row['snapshot_offsets_unchanged'] and max(prefix_diffs)==0
 results.append(row)
 del ac,ay
 del pc,wc,cc,lru,yl;mx.clear_cache()
(ROOT/'results/cache_logit_validation.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2));assert all(r['passed'] for r in results)
