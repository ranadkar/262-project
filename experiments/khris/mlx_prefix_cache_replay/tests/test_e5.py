import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import mlx.core as mx
from mlx_lm.models.cache import KVCache
from mlx_lm.server import LRUPromptCache
from e5_domain import available_tools,schema,common_prefix,decode_bitmask

def test_availability_balanced_and_common_call():
 for n in (8,32,128):
  a=available_tools(n,0);b=available_tools(n,1)
  assert 'tool_000' in a and 'tool_000' in b
  assert set(a)|set(b)=={f'tool_{i:03}' for i in range(n)}
  assert set(a)&set(b)=={'tool_000'}

def test_schema_excludes_disallowed_names():
 s=schema(available_tools(8,1))
 assert [r['properties']['tool']['const'] for r in s['oneOf']]==['tool_000','tool_001','tool_003','tool_005','tool_007']
 assert all(r['additionalProperties'] is False for r in s['oneOf'])

def test_prefix_token_boundary():
 assert common_prefix([1,2,3],[1,2,4])==2
 assert common_prefix([1],[1,2])==1
 assert common_prefix([],[])==0

def test_bitmask_signed_words_and_padding():
 assert decode_bitmask([1,-2147483648,-1],65)==[0,63,64]

def test_native_engine_cache_trim_and_empty():
 lru=LRUPromptCache(max_size=1)
 assert lru.fetch_nearest_cache('m',[1,2,4])==(None,[1,2,4])
 kv=KVCache();kv.update_and_fetch(mx.zeros((1,1,3,2)),mx.zeros((1,1,3,2)));mx.eval(kv.state)
 lru.insert_cache('m',[1,2,3],[kv])
 got,suffix=lru.fetch_nearest_cache('m',[1,2,4,5])
 assert suffix==[4,5] and got[0].offset==2
 assert kv.offset==3  # Fetch clones the snapshot rather than corrupting it.
 lru.trim_to(n_sequences=0)
 assert len(lru)==0 and lru.nbytes==0


def test_real_tokenizer_accepts_compact_replay():
 import xgrammar as x,json
 from transformers import AutoTokenizer
 t=AutoTokenizer.from_pretrained('/tmp/ucb-qwen3-4b')
 info=x.TokenizerInfo.from_huggingface(t,vocab_size=151936)
 c=x.GrammarCompiler(info,max_threads=1)
 g=c.compile_json_schema(json.dumps(schema(available_tools(8,1))),any_whitespace=False,separators=(',',':'))
 m=x.GrammarMatcher(g);b=x.allocate_token_bitmask(1,151936)
 for token in t.encode('{"tool":"tool_000","args":{}}',add_special_tokens=False):
  m.fill_next_token_bitmask(b);assert token in decode_bitmask(b[0].tolist(),151936);assert m.accept_token(token)
 assert m.is_completed()
