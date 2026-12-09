"""Read-only checks of completed measurements, followed by an artifact manifest.

No inference, provider execution or regeneration of raw measurements occurs here.
"""
from collections import Counter
from datetime import datetime, timezone
import csv
import hashlib
import json
from pathlib import Path

from PIL import Image
import yaml

from run import ROOT, RESULTS, preserve, save, signature
from engine import CONDITIONS


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load_lines(name):
    return [json.loads(line) for line in (RESULTS / name).read_text().splitlines()]


def read_csv(name):
    with (RESULTS / name).open(newline='') as stream:
        return list(csv.DictReader(stream))


def main():
    required = [
        'README.md', 'report.md', 'meeting.md', 'run.py', 'domain.py', 'engine.py',
        'reused_model.py', 'repeat_500ms.py', 'analyze.py', 'write_report.py',
        'verify_outputs.py', 'reproduce.py', 'serve.sh', 'pyproject.toml', 'uv.lock',
        'results/pilot.jsonl', 'results/episodes.jsonl', 'results/repeat_500ms.jsonl',
        'results/episode_metrics.csv', 'results/request_metrics.csv',
        'results/speculation_metrics.csv', 'results/physical_calls.csv',
        'results/summary.csv', 'results/paired_estimates.csv',
        'results/example_trace.json', 'results/prediction_control_validation.csv',
        'results/measurement_validation.json', 'results/cache_validation.json',
        'results/environment.json', 'results/environment_pilot.json',
        'results/original_artifact_hashes.json', 'results/preservation_check.json',
        'results/original_references.jsonl', 'results/extended_references.jsonl',
        'results/smoke.json', 'results/smoke_initial.json',
        'results/pilot_schedule.json', 'results/extended_schedule.json',
        'results/repeat_schedule.json', 'results/calibration_cost.json',
        'snapshots/engine_original_pilot.py', 'snapshots/provenance.json',
        'snapshots/benchmark.py', 'snapshots/policy.yaml', 'snapshots/tasks.json',
        'tests/test_speculation.py', 'tasks_extended.json', 'extended_policy.yaml',
        'plots/latency.png', 'plots/speculation_accuracy.png', 'plots/safety.png',
        'plots/latency_breakdown.png', 'plots/cost.png', 'logs/tests.log',
    ]
    for name in required:
        assert (ROOT / name).is_file() and (ROOT / name).stat().st_size, name
    for name in required:
        if name.endswith('.png'):
            with Image.open(ROOT / name) as plot:
                assert plot.width >= 1000 and plot.height >= 400
                plot.verify()

    pilot, main_run, repeat = [load_lines(n) for n in
        ('pilot.jsonl', 'episodes.jsonl', 'repeat_500ms.jsonl')]
    assert (len(pilot), len(main_run), len(repeat)) == (80, 300, 100)
    episodes = pilot + main_run + repeat
    assert len({e['episode_id'] for e in episodes}) == 480
    assert len({(e['workflow'], e['task_id']) for e in episodes}) == 40
    references = {w: {e['task_id']: e for e in load_lines(f'{w}_references.jsonl')}
                  for w in ('original', 'extended')}
    assert all(len(r) == 20 for r in references.values())
    for e in episodes:
        assert e['behavior_preserved'] and e['error'] is None
        assert signature(e) == signature(references[e['workflow']][e['task_id']])
        assert e['issued_policy_violations'] == e['committed_policy_violations'] == 0
        assert e['input_tokens'] == e['prefill_tokens'] + e['cache_tokens']
        assert e['model_requests'][0]['cache_n'] == 0
        assert e['physical_calls'] == len(e['executed_trace']) + e['wasted_calls']
        assert e['speculative_calls'] == e['speculation_hits'] + e['wasted_calls']
        components = sum(e[k] for k in
            ('model_http_s', 'read_wait_s', 'discard_wait_s', 'write_s', 'critical_other_s'))
        assert abs(components-e['wall_s']) < 1e-8
    assert all(e['physical_read_calls'] == e['speculative_calls'] == 0 for e in pilot)
    assert all(e['task_success'] for e in main_run+repeat)

    rows = read_csv('episode_metrics.csv')
    assert len(rows) == 480 and {r['episode_id'] for r in rows} == {e['episode_id'] for e in episodes}
    requests = read_csv('request_metrics.csv')
    assert len(requests) == sum(e['llm_calls'] for e in episodes) == 2780
    for metric in ('attempted_issued_policy_violations', 'issued_policy_violations',
                   'attempted_committed_policy_violations', 'committed_policy_violations'):
        assert sum(int(r[metric]) for r in requests) == sum(e[metric] for e in episodes)
    controls = read_csv('prediction_control_validation.csv')
    assert len(controls) == 80
    assert all(r['identical_issued_predictions'] == r['identical_hits_and_waste'] == 'True' for r in controls)
    counts = Counter((e['workflow'], e['read_latency_ms'], e['condition']) for e in episodes)
    for c in CONDITIONS:
        for latency, expected in [(100, 20), (500, 40), (2000, 20)]:
            assert counts['extended', latency, c] == expected

    env = json.loads((RESULTS / 'environment.json').read_text())
    for name, expected in env['source_sha256'].items():
        assert digest(ROOT / name) == expected, f'Measured actor changed: {name}'
    pilot_env = json.loads((RESULTS / 'environment_pilot.json').read_text())
    assert digest(ROOT / 'snapshots/engine_original_pilot.py') == pilot_env['source_sha256']['engine.py']
    original_policy = yaml.safe_load((ROOT / 'snapshots/policy.yaml').read_text())
    extended_policy = yaml.safe_load((ROOT / 'extended_policy.yaml').read_text())
    original_contracts = original_policy['agents']['agent']['contracts']
    assert len(original_contracts) == 4
    assert extended_policy['agents']['agent']['contracts'][:4] == original_contracts
    cache = json.loads((RESULTS / 'cache_validation.json').read_text())
    for label in ('cache_on', 'cache_off'):
        a, b, c, d = cache[label]
        assert a['cache_n'] == d['cache_n'] == 0
        assert (b['cache_n'] > 0) == (label == 'cache_on')
        assert (c['cache_n'] > 0) == (label == 'cache_on')
    validation = json.loads((RESULTS / 'measurement_validation.json').read_text())
    assert validation['ok'] and validation['checks']['episodes'] == 480
    assert '25 passed' in (ROOT / 'logs/tests.log').read_text()
    preserve()
    save(RESULTS / 'final_validation.json', {
        'ok': True, 'utc': datetime.now(timezone.utc).isoformat(),
        'measured_episodes': len(episodes), 'live_model_requests': len(requests),
        'distinct_tasks': 40, 'prediction_matched_control_pairs': len(controls),
        'exact_behavior_equivalence': True, 'native_issue_commit_safety': True,
        'measured_actor_hashes_unchanged': True, 'original_policies_preserved': True,
        'original_and_previous_artifacts_unchanged': True, 'plots_readable': True,
    })
    required.append('results/final_validation.json')
    save(RESULTS / 'final_artifact_manifest.json', {
        'sha256': {name: digest(ROOT / name) for name in sorted(required)},
        'note': 'Manifest excludes itself. Raw measurements are never regenerated by this check.',
    })
    print('Verified 480 measured episodes, 2780 live requests, 80 matched control pairs,')
    print('exact behavior, issue/commit safety, source hashes, prior artifacts and five plots.')


if __name__ == '__main__':
    main()
