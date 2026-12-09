"""Instrumented MLX-LM KV cache replay, real model calls, batch one."""
import argparse,json,time,random,hashlib,platform,statistics,gc
from pathlib import Path
import numpy as np
import torch
import mlx.core as mx
import mlx_lm,xgrammar as xgr
from mlx_lm.models.cache import make_prompt_cache
from mlx_lm.server import LRUPromptCache
from e5_domain import available_tools,schema,common_prefix,decode_bitmask,tool_definitions
ROOT=Path(__file__).resolve().parents[1]
WORKLOADS=[('32t_8k',32,8192),('8t_8k',8,8192),('128t_8k',128,8192),('32t_2k',32,2048)]
CONDS=['dynamic','stable_mask'];OUTPUT='{"tool":"tool_000","args":{}}'
class Engine:
 def __init__(self,model):self.model=model
 def forward(self,tokens,cache):
  t=time.perf_counter();y=self.model(mx.array(tokens)[None],cache=cache);mx.eval(y,[c.state for c in cache]);return y,time.perf_counter()-t
 def prefill(self,tokens,cache):
  lengths=[];seconds=0.;logits=None
  for i in range(0,len(tokens),512):
   chunk=tokens[i:i+512];logits,dt=self.forward(chunk,cache);seconds+=dt;lengths.append(len(chunk))
  return logits,seconds,lengths

def fixture(tok,n,k,cond,round_id=None):
 allnames=[f'tool_{i:03}' for i in range(n)]
 names=allnames if cond=='stable_mask' else available_tools(n,0 if round_id is None else 1)
 defs=json.dumps(tool_definitions(names),separators=(',',':'))
 # A common token-aligned history block. Exact token count is checked separately.
 unit='Historical ledger note: balance reconciled, lookup completed, no pending changes.\n'
 block=tok.encode(unit*max(k//8,1),add_special_tokens=False)[:k];assert len(block)==k
 history=tok.decode(block);assert len(tok.encode(history,add_special_tokens=False))==k
 system='You are a ledger assistant. Return one canonical JSON tool call with keys tool and args.\nTool definitions:\n'+defs+'\nCommon history:\n'+history
 msgs=[{'role':'system','content':system},{'role':'user','content':'Look up the ledger using tool_000.'}]
 if round_id is not None:
  msgs.extend([{'role':'assistant','content':OUTPUT},{'role':'user','content':f'Tool return: {{"ok":true}}. Look up the ledger again using tool_000. Replay nonce {round_id:03d}.'}])
 text=tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
 return tok.encode(text,add_special_tokens=False),text

def compile_one(info,n):
 t=time.perf_counter();compiler=xgr.GrammarCompiler(info,max_threads=1)
 compiled=compiler.compile_json_schema(json.dumps(schema(available_tools(n,1))),any_whitespace=False,separators=(',',':'))
 return compiler,compiled,time.perf_counter()-t

def measurement(engine,tok,info,n,k,cond,kind,trial,primer,primercache,compiled_warm):
 # Snapshot insertion is warm preparation, outside timed request processing.
 lru=LRUPromptCache(max_size=1)
 if kind=='warm':lru.insert_cache('qwen4b',primer,primercache)
 assert (len(lru)>0)==(kind=='warm')
 request_start=time.perf_counter();p,ttext=fixture(tok,n,k,cond,trial)
 tokenize_seconds=time.perf_counter()-request_start
 t=time.perf_counter()
 if kind=='cold':compiler,compiled,compile_seconds=compile_one(info,n);grammar_hit=False
 else:compiled=compiled_warm;compiler=None;compile_seconds=0.;grammar_hit=True
 grammar_lookup_seconds=time.perf_counter()-t
 t=time.perf_counter();cache,suffix=lru.fetch_nearest_cache('qwen4b',p);fetch_seconds=time.perf_counter()-t
 if cache is None:cache=make_prompt_cache(engine.model)
 before=[c.offset for c in cache];reused=before[0];assert len(set(before))==1 and reused==len(p)-len(suffix)
 assert reused==0 if kind=='cold' else reused>0
 matcher=xgr.GrammarMatcher(compiled);bitmask=xgr.allocate_token_bitmask(1,info.vocab_size)
 output=tok.encode(OUTPUT,add_special_tokens=False);mask_seconds=0.;decode_seconds=0.;calls=[];valid=[]
 t=time.perf_counter();logits,prefill_seconds,call_lengths=engine.prefill(suffix,cache);calls.extend(call_lengths)
 first_model_seconds=time.perf_counter()-t
 ttft=None
 for i,token in enumerate(output):
  t=time.perf_counter();matcher.fill_next_token_bitmask(bitmask)
  allowed=decode_bitmask(bitmask[0].tolist(),info.vocab_size);assert token in allowed
  # Materialize the actual token mask on Metal and select the fixed replay token.
  mask=np.full(info.vocab_size,-np.inf,dtype=np.float32);mask[allowed]=0.
  masked=logits[:,-1,:]+mx.array(mask)[None];selected=masked[0,token];mx.eval(selected);assert bool(mx.isfinite(selected))
  assert matcher.accept_token(token);valid.append(len(allowed));mask_seconds+=time.perf_counter()-t
  if i==0:ttft=time.perf_counter()-request_start
  if i+1<len(output):logits,dt=engine.forward([token],cache);decode_seconds+=dt;calls.append(1)
 assert matcher.is_completed()
 elapsed=time.perf_counter()-request_start
 after=[c.offset for c in cache];assert len(set(after))==1 and after[0]==len(p)+len(output)-1
 # The actual prefill model-call inputs must account for exactly the uncached suffix.
 assert sum(call_lengths)==len(suffix)
 row=dict(workload=f'{n}t_{k//1024}k',condition=cond,cache_kind=kind,trial=trial,prompt_tokens=len(p),common_history_tokens=k,
  previous_prompt_tokens=len(primer),token_prefix_agreement=common_prefix(primer,p),cached_input_tokens=reused,prefill_input_tokens=len(suffix),
  cache_offsets_before=before,cache_offsets_after=after,cache_entries_at_fetch=len(lru),cache_bytes_at_fetch=lru.nbytes,
  model_call_input_lengths=calls,output_tokens=output,output_text=OUTPUT,grammar_valid=True,allowed_token_counts=valid,
  grammar_cache_hit=grammar_hit,grammar_compile_seconds=compile_seconds,grammar_lookup_seconds=grammar_lookup_seconds,
  tokenize_fixture_seconds=tokenize_seconds,cache_fetch_seconds=fetch_seconds,prefill_seconds=prefill_seconds,
  first_model_seconds=first_model_seconds,ttft_seconds=ttft,decode_seconds=decode_seconds,mask_seconds=mask_seconds,e2e_seconds=elapsed,
  prompt_sha256=hashlib.sha256(bytes(np.asarray(p,dtype=np.int32))).hexdigest(),peak_memory_gb=mx.get_peak_memory()/1e9)
 del cache,lru,logits,masked;gc.collect();mx.clear_cache()
 return row

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--smoke',action='store_true');args=parser.parse_args()
 assert (ROOT.parent/'E4_2026-10-05/completion.json').exists()
 print('Loading native MLX Qwen3-4B checkpoint',flush=True);model,tok,config=mlx_lm.load('/tmp/ucb-qwen3-4b',return_config=True);mx.eval(model.parameters())
 engine=Engine(model);info=xgr.TokenizerInfo.from_huggingface(tok._tokenizer,vocab_size=config['vocab_size'])
 environment=dict(python=platform.python_version(),platform=platform.platform(),model='Qwen/Qwen3-4B-Instruct-2507',revision='cdbee75f17c01a7cc42f958dc650907174af0554',weights_dtype=str(model.layers[0].self_attn.q_proj.weight.dtype),hardware='Apple M5 Max 40 GPU cores, 48GB RAM',mlx='0.32.3',mlx_lm='0.32.0',xgrammar='0.2.8',batch=1,prefill_chunk=512,kv_quantization=None,model_config=config)
 (ROOT/'environment.json').write_text(json.dumps(environment,indent=2))
 (ROOT/'configs/protocol.json').write_text(json.dumps(dict(workloads=WORKLOADS,conditions=CONDS,cold_per_condition=20,warm_per_condition=100,output=OUTPUT,seed=20261005,cache_scope='independent previous-round snapshots; batch 1'),indent=2))
 workloads=[('8t_2k',8,2048)] if args.smoke else WORKLOADS
 file=ROOT/'results'/('smoke.jsonl' if args.smoke else 'requests.jsonl');file.write_text('');rng=random.Random(20261005)
 for wid,n,k in workloads:
  warm_compiler,compiled,prepcompile=compile_one(info,n)
  primers={};caches={}
  for cond in CONDS:
   primer,text=fixture(tok,n,k,cond);cache=make_prompt_cache(model)
   _,dt,lengths=engine.prefill(primer,cache);primers[cond]=primer;caches[cond]=cache
   assert all(c.offset==len(primer) for c in cache)
   (ROOT/'configs'/f'{wid}_{cond}_primer.json').write_text(json.dumps(dict(tokens=primer,prompt=text,offsets=[c.offset for c in cache],prefill_seconds=dt,grammar_prepare_seconds=prepcompile),indent=2))
   print(f'{wid} {cond} primed {len(primer)} tokens in {dt:.3f}s',flush=True)
  for kind,count in [('cold',1 if args.smoke else 20),('warm',2 if args.smoke else 100)]:
   for trial in range(count):
    order=CONDS.copy();rng.shuffle(order)
    for cond in order:
     row=measurement(engine,tok,info,n,k,cond,kind,trial,primers[cond],caches[cond],compiled)
     with file.open('a') as f:f.write(json.dumps(row)+'\n')
     if trial%10==0:print(f'{wid} {kind} {trial:03} {cond}: cached {row["cached_input_tokens"]}/{row["prompt_tokens"]}; prefill {row["prefill_seconds"]:.3f}s; e2e {row["e2e_seconds"]:.3f}s',flush=True)
  del caches,primers;gc.collect();mx.clear_cache()
 print(f'Finished {file}',flush=True)
if __name__=='__main__':main()
