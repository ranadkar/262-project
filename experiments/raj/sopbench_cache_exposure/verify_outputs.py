"""Final artifact, count, source-preservation and PNG checks; no inference."""
from pathlib import Path
import csv
import hashlib
import json
from PIL import Image
from run import ROOT,RESULTS,preserve,save

required=['README.md','report.md','meeting.md','results/episodes.jsonl','results/request_metrics.csv',
    'results/episode_metrics.csv','results/summary.csv','results/prompt_comparison.json',
    'plots/latency.png','plots/prefill_and_reuse.png','plots/success_compliance.png','plots/tool_exposure.png']
for name in required:
    p=ROOT/name
    assert p.is_file() and p.stat().st_size>0,name
    if p.suffix=='.png':
        with Image.open(p) as image:image.verify()
counts={name:sum(1 for _ in (RESULTS/name).open()) for name in ['episodes.jsonl','control.jsonl','pilot.jsonl']}
assert counts=={'episodes.jsonl':180,'control.jsonl':30,'pilot.jsonl':9},counts
primary=json.loads((RESULTS/'measurement_validation.json').read_text())
control=json.loads((RESULTS/'control_validation.json').read_text())
for d in [primary,control]:assert d['ok']
with (RESULTS/'request_metrics.csv').open() as f:requests=sum(1 for _ in csv.DictReader(f))
with (RESULTS/'episode_metrics.csv').open() as f:episodes=sum(1 for _ in csv.DictReader(f))
assert requests==1342==primary['checks']['requests'] and episodes==180
env=json.loads((RESULTS/'environment.json').read_text())
for name,digest in env['source_sha256'].items():
    assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,name+' changed since primary metadata'
for name in ['official_source_verification.json','framework_source_verification.json']:
    d=json.loads((RESULTS/name).read_text())
    if 'ok' in d:assert d['ok']
    else:assert all(v['matches_official_commit'] for v in d.values())
preserve()
save(RESULTS/'final_validation.json',{'ok':True,'episode_counts':counts,'primary_model_requests':requests,
    'control_model_requests':control['checks']['requests'],'official_tasks':30,'required_deliverables':required,
    'tests':(ROOT/'logs/tests.log').read_text().strip().splitlines()[-1],
    'actor_sources_unchanged_since_primary':True,'prior_files_unchanged':True})
files=[ROOT/n for n in required]+[ROOT/n for n in ['run.py','integration.py','exposure.py','reused_model.py',
    'analyze.py','write_report.py','cache_disabled_control.py','verify_outputs.py','serve.sh','pyproject.toml','uv.lock',
    'tests/test_integration.py','results/control.jsonl','results/paired_estimates.csv','results/control_summary.csv']]
save(RESULTS/'final_artifact_manifest.json',{str(p.relative_to(ROOT)):{'bytes':p.stat().st_size,
    'sha256':hashlib.file_digest(p.open('rb'),'sha256').hexdigest()} for p in files})
print(json.dumps(json.loads((RESULTS/'final_validation.json').read_text()),indent=2))
