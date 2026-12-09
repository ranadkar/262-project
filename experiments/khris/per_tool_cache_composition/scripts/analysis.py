"""Paired accuracy analysis; pooled bootstrap clusters both regimes by base item."""
from collections import Counter
import json
import numpy as np
from scipy.special import logsumexp
from scipy.stats import binomtest
from .common import ROOT, SEED, CONDITIONS, derived_seed, read_jsonl, write_json

FAILURES=['no_call','parse_error','hallucinated_name','wrong_function','wrong_args']

def paired(a,x):
    a=np.asarray(a,dtype=bool); x=np.asarray(x,dtype=bool)
    base=int(a.sum()); losses=int((a & ~x).sum()); rescues=int((~a & x).sum())
    return {'base_n':base,'retention':float(x[a].mean()) if base else None,'rescues':rescues,'losses':losses,'accuracy':float(x.mean()),'mcnemar_p':float(binomtest(losses,losses+rescues,.5).pvalue) if losses+rescues else 1.0}

def bootstrap_retention(values,groups=None,seed=SEED):
    if not len(values): return [None,None]
    groups=list(range(len(values))) if groups is None else groups
    labels=sorted(set(groups)); counts=[]; correct=[]
    for label in labels:
        v=[bool(value) for value,g in zip(values,groups) if g==label]
        counts.append(len(v)); correct.append(sum(v))
    rng=np.random.default_rng(seed)
    draws=rng.integers(len(labels),size=(10000,len(labels)))
    estimates=np.asarray(correct)[draws].sum(1)/np.asarray(counts)[draws].sum(1)
    return [float(v) for v in np.percentile(estimates,[2.5,97.5])]

def fidelity(a,x):
    p=np.asarray([e['logprob'] for e in a['first_top20']],dtype=float)
    q=np.asarray(x['logprobs_on_A_top20'],dtype=float)
    assert len(p)==len(q) and np.isfinite(p).all() and np.isfinite(q).all()
    p-=logsumexp(p); q-=logsumexp(q)
    kl=float(np.sum(np.exp(p)*(p-q)))
    return a['first_top1']==x['first_top1'],max(0.0,kl)

def summarize(rows,conditions,scope):
    lookup={(r['id'],r['regime'],r['condition']):r for r in rows}
    keys=sorted({(r['id'],r['regime']) for r in rows})
    a=[lookup[(*k,'A')]['correct'] for k in keys]
    out={'n':len(keys),'base_n':sum(a),'base_items':[{'id':k[0],'regime':k[1]} for k,b in zip(keys,a) if b],'conditions':{}}
    for condition in conditions:
        xrows=[lookup[(*k,condition)] for k in keys]; x=[r['correct'] for r in xrows]
        entry=paired(a,x)
        entry['retention_ci95']=bootstrap_retention([b for b,base in zip(x,a) if base],[k[0] for k,base in zip(keys,a) if base],derived_seed(scope,condition,'bootstrap'))
        entry['failures_on_base']={f:sum(base and not r['correct'] and r['failure_type']==f for base,r in zip(a,xrows)) for f in FAILURES}
        assert sum(entry['failures_on_base'].values())==entry['losses']
        metrics=[fidelity(lookup[(*k,'A')],r) for k,r in zip(keys,xrows)]
        entry['first_top1_agreement']=float(np.mean([m[0] for m in metrics]))
        entry['first_top20_mean_KL_A_to_X']=float(np.mean([m[1] for m in metrics]))
        entry['category_retention']={}
        for category in ['multiple','live_multiple']:
            sub=[(base,r) for base,r in zip(a,xrows) if r['category']==category]
            entry['category_retention'][category]=paired([v[0] for v in sub],[v[1]['correct'] for v in sub])
        out['conditions'][condition]=entry
    order=[out['conditions'][b]['retention'] for b in ['B1','B2','B3']]
    noise={'B_retention_mean':float(np.mean(order)) if all(v is not None for v in order) else None,'B_retention_range':[min(order),max(order)] if all(v is not None for v in order) else [None,None]}
    noise['B_loss_range']=[1-noise['B_retention_range'][1],1-noise['B_retention_range'][0]] if noise['B_retention_mean'] is not None else [None,None]
    out['noise_floor']=noise
    for entry in out['conditions'].values():
        lo,hi=noise['B_retention_range']; r=entry['retention']
        entry['within_B_noise_range']=lo<=r<=hi if lo is not None and r is not None else None
    return out

def display_rate(entry):
    value=entry['retention']; lo,hi=entry['retention_ci95']
    return 'undefined (Base=0)' if value is None else f'{100*value:.1f}% [{100*lo:.1f}, {100*hi:.1f}]'

def answer_sentences(summary):
    # Numerical descriptions avoid inferring causality from an untested difference.
    p=summary['pooled']['conditions']; random=summary['random']['conditions']; similar=summary['similar']['conditions']
    def rate(c): return 'undefined' if p[c]['retention'] is None else f"{100*p[c]['retention']:.1f}%"
    size=f"Naive global-position PIC retained {rate('C')} of A-correct prompts in the pooled set. Its retention interval was {display_rate(p['C'])}. The B order-control retention range was {summary['pooled']['noise_floor']['B_retention_range']}, and C's within-range flag was {p['C']['within_B_noise_range']}."
    cause=f"C retained {rate('C')} with global positions, while D retained {rate('D')} with local positions. Their difference describes the additional position-reset effect under the specified attention pattern. C versus A describes the cross-tool attention effect; these paired observations alone do not establish a broader mechanism."
    failures={c:p[c]['failures_on_base'] for c in ['C','D']}
    where=f"C and D failure counts among A-correct prompts were {json.dumps(failures)}. C retention was {display_rate(random['C'])} for random distractors and {display_rate(similar['C'])} for similar distractors. The full failure and category breakdowns are in results/summary.json; rates are conditional on A being correct."
    repair=f"LegoLink-16 retained {rate('E16')} compared with C's {rate('C')}. Its paired exact McNemar p-value versus A was {p['E16']['mcnemar_p']:.6g}. Rescues from A-incorrect prompts are reported separately, so they do not offset losses on Base."
    return size,cause,where,repair

def analyze():
    rows=read_jsonl(ROOT/'results/runs.jsonl'); items=read_jsonl(ROOT/'items.jsonl')
    from .runner import authorize_results
    from .common import current_hashes
    authorize_results(rows,json.loads((ROOT/'results/gates/suite.json').read_text()),current_hashes())
    conditions=CONDITIONS+(['E4'] if any(r['condition']=='E4' for r in rows) else [])
    expected={(i['id'],i['regime'],c) for i in items for c in conditions}
    keys=[(r['id'],r['regime'],r['condition']) for r in rows]
    assert len(keys)==len(set(keys)) and set(keys)==expected, 'Analysis requires a complete, duplicate-free run'
    summary={'status':'complete','generations':len(rows),'bootstrap_resamples':10000,'bootstrap_unit':'base item; pooled draws retain paired-regime rows together','KL_support':'A top-20 token IDs, renormalized independently for A and X on that common support','pooled_mcnemar_note':'Unadjusted exact test across prompt/regime rows; repeated base items across regimes violate the independence approximation, so regime-specific tests are primary.'}
    for scope in ['random','similar','pooled']:
        summary[scope]=summarize([r for r in rows if scope=='pooled' or r['regime']==scope],conditions,scope)
    write_json(ROOT/'results/summary.json',summary)
    text=['# KV1 tool PIC pilot','',f"Completed {len(rows)} greedy generations after validation gates passed. Base sizes: random {summary['random']['base_n']}, similar {summary['similar']['base_n']}, pooled {summary['pooled']['base_n']}.",'','| Condition | Random retention [95% CI] | Similar retention [95% CI] | Pooled retention [95% CI] | Rescues R/S/P | McNemar p R/S/P | Dominant failure R/S/P |','|---|---|---|---|---|---|---|']
    for c in conditions:
        v=[summary[s]['conditions'][c] for s in ['random','similar','pooled']]
        rescues='/'.join(str(e['rescues']) for e in v); ps='/'.join(f"{e['mcnemar_p']:.4g}" for e in v)
        dominant='/'.join(max(e['failures_on_base'],key=e['failures_on_base'].get) if e['losses'] else 'none' for e in v)
        text.append('| '+ ' | '.join([c,*[display_rate(e) for e in v],rescues,ps,dominant])+' |')
    text+=['','Order-noise controls:']
    for s in ['random','similar','pooled']: text.append(f"- {s}: {json.dumps(summary[s]['noise_floor'])}")
    text+=['',*sum(([paragraph,''] for paragraph in answer_sentences(summary)),[]),'Limitations:','','- One frozen model, one seed, N=20, and a small BFCL sample; no speed or TTFT claims.','- Retention is conditional on A-correct prompts; compare Base sizes when comparing regimes.','- Pooled bootstrap clusters by base item, but pooled McNemar p-values are unadjusted for repeated items; use regime-specific p-values for inference.','- Top-20 KL uses A\'s top-20 token IDs, with A and X renormalized on that shared support; this is not full-vocabulary KL.','- The user approved revised JSON-line-plus-following-newline segment boundaries; see BOUNDARY_AMENDMENT.md.','','Reproduce with `./reproduce.sh verify`, `./reproduce.sh gates`, `./reproduce.sh run`, and `./reproduce.sh analyze`. Exact versions and revisions are recorded in environment.json and requirements.lock; official source hashes and drops are in data_manifest.json.']
    (ROOT/'README.md').write_text('\n'.join(text)+'\n')
    print('Complete paired analysis saved to results/summary.json and README.md')
if __name__=='__main__': analyze()
