"""Exact compile / link / greedy decode with explicit global-index masks."""
import time
import gc
from .watchdog import generation_guard
import torch
from transformers import AutoModelForCausalLM, DynamicCache
from .common import ROOT, MODEL, SEED
import json

class RuntimeStop(RuntimeError): pass

def compile_layout(segments,condition,dtype,device):
    seg=torch.tensor(segments,device=device)
    end=int((seg==seg.max()).nonzero()[0].item())
    seg=seg[:end]; indices=torch.arange(end,device=device)
    allowed=indices[None,:]<=indices[:,None]
    if condition not in ['A','B1','B2','B3']:
        allowed &= (seg[None,:]==0)|(seg[None,:]==seg[:,None])
    mask=torch.zeros((end,end),dtype=dtype,device=device).masked_fill(~allowed,float('-inf'))[None,None]
    pos=indices.clone()
    if condition=='D':
        prefix=int((seg==0).sum())
        for label in seg.unique().tolist():
            if label:
                ix=(seg==label).nonzero().flatten(); pos[ix]=torch.arange(len(ix),device=device)+prefix
    return mask,pos

def recompute_indices(segments,k):
    last=max(segments)
    if k is None: return [i for i,s in enumerate(segments) if 0<s<last]
    result=[]
    for label in range(2,last): result.extend([i for i,s in enumerate(segments) if s==label][:k])
    return result

def link_layout(segments,R,dtype,device):
    end=segments.index(max(segments)); total=len(segments)
    new=list(R)+list(range(end,total))
    old=torch.arange(end,device=device)
    p=torch.tensor(new,device=device)
    stale=torch.zeros(end,dtype=torch.bool,device=device)
    if R: stale[R]=True
    allowed_old=(old[None,:]<p[:,None]) & ~stale[None,:]
    allowed_new=p[None,:]<=p[:,None]
    allowed=torch.cat([allowed_old,allowed_new],dim=-1)
    mask=torch.zeros(allowed.shape,dtype=dtype,device=device).masked_fill(~allowed,float('-inf'))[None,None]
    blocked=torch.cat([stale,torch.zeros(len(new),dtype=torch.bool,device=device)])
    return mask,blocked,new

class Engine:
    def __init__(self,tok,dtype=torch.float32,device='mps',timeout=90):
        env=json.loads((ROOT/'environment.json').read_text())
        torch.manual_seed(SEED)
        self.tok=tok; self.dtype=dtype; self.device=device; self.timeout=timeout
        self.model=AutoModelForCausalLM.from_pretrained(MODEL,revision=env['models'][MODEL],cache_dir=ROOT/'.runtime/hf',dtype=dtype,attn_implementation='eager').to(device).eval()
        self.eos=tok.convert_tokens_to_ids('<|im_end|>')
    def release_unused_buffers(self):
        if self.device=="mps":
            torch.mps.synchronize()
            gc.collect()
            torch.mps.empty_cache()
    def check_time(self,start):
        if time.monotonic()-start>self.timeout:
            raise RuntimeStop(f'Single generation exceeded REQUEST.md §8 limit of {self.timeout:g} seconds. Inference stopped under the request runtime limit.')
    def ids(self,ids): return torch.tensor([ids],device=self.device,dtype=torch.long)
    @torch.inference_mode()
    def compile(self,ids,segments,condition):
        mask,pos=compile_layout(segments,condition,self.dtype,self.device)
        length=mask.shape[-1]
        return self.model(input_ids=self.ids(ids[:length]),attention_mask=mask,position_ids=pos[None],use_cache=True,logits_to_keep=1).past_key_values
    @torch.inference_mode()
    def run(self,prompt_tokens,segments,compile_mask,compile_positions,recompute_set,cache=None,start=None,forced_prefix=None):
        start=time.monotonic() if start is None else start
        end=segments.index(max(segments))
        if cache is None:
            cache=self.model(input_ids=self.ids(prompt_tokens[:end]),attention_mask=compile_mask,position_ids=compile_positions[None],use_cache=True,logits_to_keep=1).past_key_values
        self.check_time(start)
        mask,blocked,new=link_layout(segments,recompute_set,self.dtype,self.device)
        output=self.model(input_ids=self.ids([prompt_tokens[i] for i in new]),attention_mask=mask,position_ids=self.ids(new),past_key_values=cache,use_cache=True,logits_to_keep=1)
        first=output.logits[0,-1].float().cpu(); generated=[]
        if forced_prefix is not None:
            for step,token in enumerate(forced_prefix):
                self.check_time(start)
                mask=torch.zeros((1,1,1,len(blocked)+1),dtype=self.dtype,device=self.device)
                mask[0,0,0,:len(blocked)].masked_fill_(blocked,float('-inf'))
                output=self.model(input_ids=self.ids([token]),attention_mask=mask,position_ids=self.ids([len(prompt_tokens)+step]),past_key_values=output.past_key_values,use_cache=True,logits_to_keep=1)
                blocked=torch.cat([blocked,torch.zeros(1,dtype=torch.bool,device=self.device)])
            divergence=output.logits[0,-1].float().cpu()
            self.check_time(start)
            return {'text':self.tok.decode(forced_prefix,skip_special_tokens=False),'token_ids':list(forced_prefix),'first_logits':first,'divergence_logits':divergence,'over_length':False}
        for step in range(256):
            self.check_time(start)
            token=int(output.logits[0,-1].argmax().item()); generated.append(token)
            if token==self.eos: break
            if step==255: break
            mask=torch.zeros((1,1,1,len(blocked)+1),dtype=self.dtype,device=self.device)
            mask[0,0,0,:len(blocked)].masked_fill_(blocked,float('-inf'))
            output=self.model(input_ids=self.ids([token]),attention_mask=mask,position_ids=self.ids([len(prompt_tokens)+step]),past_key_values=output.past_key_values,use_cache=True,logits_to_keep=1)
            blocked=torch.cat([blocked,torch.zeros(1,dtype=torch.bool,device=self.device)])
        self.check_time(start)
        return {'text':self.tok.decode(generated,skip_special_tokens=False),'token_ids':generated,'first_logits':first,'over_length':len(generated)==256 and generated[-1]!=self.eos}
    @generation_guard
    def condition(self,prompt,condition,recompute=None,forced_prefix=None):
        mask,pos=compile_layout(prompt['segments'],condition,self.dtype,self.device)
        R=recompute if recompute is not None else recompute_indices(prompt['segments'],int(condition[1:])) if condition.startswith('E') else []
        return self.run(prompt['token_ids'],prompt['segments'],mask,pos,R,forced_prefix=forced_prefix)
    @generation_guard
    @torch.inference_mode()
    def plain(self,prompt,forced_prefix=None):
        start=time.monotonic()
        # StoppingCriteria enforces the stop rule during HF reference decoding.
        from transformers import StoppingCriteria, StoppingCriteriaList
        engine=self
        class Deadline(StoppingCriteria):
            def __call__(self,input_ids,scores,**kwargs):
                engine.check_time(start)
                return False
        ids=self.ids(prompt['token_ids'])
        kwargs={}
        if forced_prefix is not None:
            from transformers import LogitsProcessor, LogitsProcessorList
            class ForcePrefix(LogitsProcessor):
                def __call__(self,input_ids,scores):
                    step=input_ids.shape[-1]-ids.shape[-1]
                    if step>=len(forced_prefix): return scores
                    result=torch.full_like(scores,float('-inf'))
                    result[:,forced_prefix[step]]=scores[:,forced_prefix[step]]
                    return result
            kwargs['logits_processor']=LogitsProcessorList([ForcePrefix()])
        out=self.model.generate(input_ids=ids,attention_mask=torch.ones_like(ids),do_sample=False,max_new_tokens=256 if forced_prefix is None else len(forced_prefix)+1,eos_token_id=self.eos,pad_token_id=self.eos,return_dict_in_generate=True,output_logits=True,stopping_criteria=StoppingCriteriaList([Deadline()]),**kwargs)
        self.check_time(start)
        gen=out.sequences[0,len(prompt['token_ids']):].tolist()
        result={'text':self.tok.decode(gen,skip_special_tokens=False),'token_ids':gen,'first_logits':out.logits[0][0].float().cpu(),'over_length':len(gen)==256 and gen[-1]!=self.eos}
        if forced_prefix is not None:
            assert gen[:len(forced_prefix)]==list(forced_prefix)
            result['divergence_logits']=out.logits[-1][0].float().cpu()
        return result
    @torch.inference_mode()
    def true_pic_cache(self,prompt,condition):
        ids=prompt['token_ids']; seg=prompt['segments']; prefix=[i for i,s in enumerate(seg) if s==0]
        _,positions=compile_layout(seg,condition,self.dtype,self.device)
        chunks=[]
        for label in range(1,max(seg)):
            indices=prefix+[i for i,s in enumerate(seg) if s==label]
            out=self.model(input_ids=self.ids([ids[i] for i in indices]),position_ids=positions[indices][None],use_cache=True,logits_to_keep=1)
            chunks.append(out.past_key_values)
        cache=DynamicCache(config=self.model.config)
        for layer in range(len(chunks[0].layers)):
            keys=[chunks[0].layers[layer].keys]; values=[chunks[0].layers[layer].values]
            for chunk in chunks[1:]:
                keys.append(chunk.layers[layer].keys[:,:,len(prefix):,:])
                values.append(chunk.layers[layer].values[:,:,len(prefix):,:])
            cache.update(torch.cat(keys,dim=-2),torch.cat(values,dim=-2),layer)
        return cache
    @generation_guard
    def true_pic(self,prompt,condition,forced_prefix=None):
        start=time.monotonic(); cache=self.true_pic_cache(prompt,condition)
        mask,pos=compile_layout(prompt['segments'],condition,self.dtype,self.device)
        return self.run(prompt['token_ids'],prompt['segments'],mask,pos,[],cache=cache,start=start,forced_prefix=forced_prefix)
