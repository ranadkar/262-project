"""Official BFCL checker; avoid importing unrelated API-provider SDKs.

Only its model registry import is replaced with the exact Qwen name policy:
underscore_to_dot=False (Qwen's JSON template supports dotted names directly).
All official checker functions execute unchanged from the installed source.
"""
import ast
import json
import re
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
import bfcl_eval
from bfcl_eval.constants.enums import Language

@lru_cache(None)
def checker():
    path=Path(bfcl_eval.__file__).parent/'eval_checker/ast_eval/ast_checker.py'
    tree=ast.parse(path.read_text())
    tree.body=[n for n in tree.body if not (isinstance(n,ast.ImportFrom) and n.module=='bfcl_eval.constants.model_config')]
    namespace={'MODEL_CONFIG_MAPPING': {'Qwen/Qwen3-4B-Instruct-2507':SimpleNamespace(underscore_to_dot=False)}}
    exec(compile(tree,str(path),'exec'),namespace)
    return namespace['ast_checker']

def parse_calls(raw):
    if '<tool_call>' not in raw:
        return [], 'no_call'
    blocks=re.findall(r'<tool_call>\s*(.*?)\s*</tool_call>',raw,re.S)
    if raw.count('<tool_call>')!=len(blocks):
        return [], 'parse_error'
    calls=[]
    try:
        for b in blocks:
            c=json.loads(b)
            if not isinstance(c,dict) or not isinstance(c.get('name'),str) or not isinstance(c.get('arguments'),dict):
                return [],'parse_error'
            calls.append({'name':c['name'],'arguments':c['arguments']})
    except (ValueError,TypeError):
        return [], 'parse_error'
    return calls,None

def concrete_gold(gold):
    name,args=next(iter(gold[0].items()))
    def choose(values):
        value=next(v for v in values if v!='')
        return {k:choose(v) for k,v in value.items() if '' not in v} if isinstance(value,dict) else value
    return {'name':name,'arguments':{k:choose(values) for k,values in args.items() if '' not in values}}

def score(item,raw):
    calls,failure=parse_calls(raw)
    names={t['function']['name'] for t in item['tools']}
    gold_names=set(item['gold'][0])
    if not failure and any(c['name'] not in names for c in calls): failure='hallucinated_name'
    if not failure and any(c['name'] not in gold_names for c in calls): failure='wrong_function'
    detail=None
    if not failure:
        detail=checker()(item['functions'],[{c['name']:c['arguments']} for c in calls],item['gold'],Language.PYTHON,item['category'],'Qwen/Qwen3-4B-Instruct-2507')
        if not detail['valid']: failure='wrong_args'
    return {'parsed_calls':calls,'correct':failure is None,'failure_type':failure,'scorer_detail':detail}
