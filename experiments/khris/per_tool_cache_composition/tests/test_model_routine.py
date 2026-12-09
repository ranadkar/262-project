"""Small random Qwen3 verifies cache mechanics independently of evaluation accuracy."""
from types import SimpleNamespace
import torch
from transformers import Qwen3Config, Qwen3ForCausalLM
from scripts.engine import Engine, compile_layout, recompute_indices

def tiny_engine():
    torch.manual_seed(12)
    e=Engine.__new__(Engine)
    e.model=Qwen3ForCausalLM(Qwen3Config(vocab_size=32,hidden_size=32,intermediate_size=64,num_hidden_layers=2,num_attention_heads=4,num_key_value_heads=2,head_dim=8,attn_implementation='eager')).eval()
    e.device='cpu'; e.dtype=torch.float32; e.timeout=30; e.eos=0
    e.tok=SimpleNamespace(decode=lambda ids,**kwargs:','.join(map(str,ids)))
    return e

def test_tiny_full_recompute_and_true_pic_restore_expected_caches():
    e=tiny_engine(); p={'token_ids':[2,3,4,5,6,7,8,9],'segments':[0,0,1,1,2,2,3,3]}
    a=e.condition(p,'A'); plain=e.plain(p)
    assert a['token_ids']==plain['token_ids']
    assert torch.max(torch.abs(a['first_logits']-plain['first_logits']))<1e-4
    full=e.condition(p,'C',recompute=recompute_indices(p['segments'],None))
    assert full['token_ids']==a['token_ids']
    assert torch.max(torch.abs(a['first_logits']-full['first_logits']))<1e-4
    for condition in ['C','D']:
        c=e.compile(p['token_ids'],p['segments'],condition)
        independent=e.true_pic_cache(p,condition)
        for left,right in zip(c.layers,independent.layers):
            torch.testing.assert_close(left.keys,right.keys,atol=1e-5,rtol=1e-5)
            torch.testing.assert_close(left.values,right.values,atol=1e-5,rtol=1e-5)
        assert e.condition(p,condition)['token_ids']==e.true_pic(p,condition)['token_ids']

def test_teacher_forcing_replays_reference_prefix_for_divergence_logits():
    e=tiny_engine(); p={'token_ids':[2,3,4,5,6,7,8,9],'segments':[0,0,1,1,2,2,3,3]}
    forced=[12,13,14]
    native=e.plain(p,forced_prefix=forced)
    split=e.condition(p,'A',forced_prefix=forced)
    assert native['token_ids'][:len(forced)]==forced
    assert split['token_ids']==forced
    torch.testing.assert_close(native['divergence_logits'],split['divergence_logits'],atol=1e-5,rtol=1e-5)
    with torch.inference_mode():
        direct=e.model(input_ids=e.ids(p['token_ids']+forced),logits_to_keep=1).logits[0,-1].float().cpu()
    torch.testing.assert_close(native['divergence_logits'],direct,atol=1e-5,rtol=1e-5)
