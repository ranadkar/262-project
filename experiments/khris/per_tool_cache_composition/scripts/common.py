import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SEED = 20261019
MODEL = 'Qwen/Qwen3-4B-Instruct-2507'
EMBED = 'BAAI/bge-small-en-v1.5'
CONDITIONS = ['A','B1','B2','B3','C','D','E16']
def read_jsonl(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines() if s.strip()]
def write_json(path, obj):
    Path(path).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
def append_jsonl(path,obj):
    with Path(path).open('a') as f:
        f.write(json.dumps(obj,ensure_ascii=False)+'\n'); f.flush()
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def derived_seed(*parts):
    return int(hashlib.sha256((':'.join(map(str,(SEED,*parts)))).encode()).hexdigest()[:15],16)
def tokenizer():
    from transformers import AutoTokenizer
    env=json.loads((ROOT/'environment.json').read_text())
    return AutoTokenizer.from_pretrained(MODEL,revision=env['models'][MODEL],cache_dir=ROOT/'.runtime/hf')

def source_hash():
    files=sorted([*ROOT.glob('scripts/*.py'),*ROOT.glob('tests/*.py')])
    manifest='\n'.join(str(p.relative_to(ROOT))+':'+sha(p) for p in files)
    return hashlib.sha256(manifest.encode()).hexdigest()

def current_hashes():
    return {'items_sha256':sha(ROOT/'items.jsonl'),'spec_sha256':sha(ROOT/'REQUEST.md'),'engine_sha256':sha(ROOT/'scripts/engine.py'),'environment_sha256':sha(ROOT/'environment.json'),'source_sha256':source_hash(),'requirements_sha256':sha(ROOT/'requirements.lock')}
