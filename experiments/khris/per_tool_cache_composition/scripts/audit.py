"""Audit frozen data and current gate status without running the Qwen model."""
import collections
import importlib.metadata
import json
import platform
import sys
from pathlib import Path
import bfcl_eval
import torch
from .common import ROOT, read_jsonl, write_json, sha, tokenizer
from .data import segment_prompt

def audit():
    rows=read_jsonl(ROOT/'items.jsonl')
    assert len(rows)==200
    assert len({(r['id'],r['regime']) for r in rows})==200
    assert collections.Counter(r['regime'] for r in rows)=={'random':100,'similar':100}
    for cat in ['multiple','live_multiple']:
        assert len({r['id'] for r in rows if r['category']==cat})==50
    manifest=json.loads((ROOT/'data_manifest.json').read_text())
    for source in manifest['files']: assert sha(ROOT/source['file'])==source['sha256']
    tok=tokenizer(); details=[]; variants=0
    for row in rows:
        assert len(row['tools'])==20 and len({t['function']['name'] for t in row['tools']})==20
        if row['regime']=='similar': assert all(d['gold_cosine']<.98 for d in row['distractors'])
        for condition,v in [('A',row),*row['permutations'].items()]:
            tools=row['tools'] if condition=='A' else [row['tools'][i] for i in v['order']]
            actual=segment_prompt(tok,tools,row['user'])
            for key in ['text','token_ids','segments','straddles','char_boundaries']: assert actual[key]==v[key]
            assert len(v['token_ids'])<=8000
            variants+=1
        details.append({'id':row['id'],'regime':row['regime'],'canonical_tokens':len(row['token_ids']),'straddling_tokens':len(row['straddles'])})
    gate=json.loads((ROOT/'results/gates/I0.json').read_text())
    assert gate['canonical_straddling_prompts']==sum(bool(r['straddles']) for r in rows)
    assert gate['passed'] and gate['tool_token_identity_across_permutations']
    assert gate['items_sha256']==sha(ROOT/'items.jsonl')
    assert gate['spec_sha256']==sha(ROOT/'REQUEST.md')
    runs=read_jsonl(ROOT/'results/runs.jsonl')
    if runs:
        suite=json.loads((ROOT/'results/gates/suite.json').read_text())
        assert suite['status']=='passed', 'A failed or incomplete gate must prevent the main experiment'
    env=json.loads((ROOT/'environment.json').read_text())
    checker=Path(bfcl_eval.__file__).parent/'eval_checker/ast_eval/ast_checker.py'
    env.update({'executable':str(Path(sys.executable).relative_to(ROOT)),'mps_available':torch.backends.mps.is_available(),'macos':platform.mac_ver()[0], 'scorer':{'implementation':'installed official BFCL AST checker','source':str(checker.relative_to(ROOT)),'sha256':sha(checker),'adaptation':'Replace only model_config registry import with Qwen underscore_to_dot=False; checker function bodies unchanged.'},'converter':'recursive BFCL type map preserving dotted names; see scripts/data.py'})
    assert env==json.loads((ROOT/'environment.json').read_text()), 'Environment provenance changed; investigate before using gate evidence'
    write_json(ROOT/'results/gates/preparation_audit.json',{'passed':True,'canonical_prompts':len(rows),'variants_reconstructed_and_checked':variants,'data_hashes_verified':len(manifest['files']),'main_generation_count':len(runs),'details':details})
    print(f'Preparation integrity verified: 200 canonical prompts, {variants} variants, 8 source hashes. I0 PASSED including per-tool identity across four orders; main generations: {len(runs)}.')
if __name__=='__main__': audit()
