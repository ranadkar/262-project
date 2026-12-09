"""Run the complete experiment in a fresh sibling directory, preserving this run."""
import argparse
import json
from pathlib import Path
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination', type=Path,
                        default=ROOT.with_name('contract_guided_speculation_reproduction'))
    args = parser.parse_args()
    destination = args.destination.expanduser().resolve()
    if destination.parent != ROOT.parent:
        parser.error('Destination must be a fresh sibling to keep the collection layout.')
    if destination.exists():
        parser.error('Destination already exists; choose a new path. Nothing was overwritten.')
    with socket.socket() as sock:
        if sock.connect_ex(('127.0.0.1', 8091)) == 0:
            parser.error('Port 8091 is occupied. Stop its inference workload before reproduction.')
    destination.mkdir()
    for source in ROOT.iterdir():
        if source.is_file() and source.suffix in {'.py', '.md', '.toml', '.lock', '.sh', '.yaml'}:
            shutil.copy2(source, destination / source.name)
    for name in ('snapshots', 'tests'):
        shutil.copytree(ROOT / name, destination / name, ignore=shutil.ignore_patterns(
            '__pycache__', '.pytest_cache', '.venv', '.git', 'build', '*.egg-info'))
    shutil.copy2(ROOT / 'tasks_extended.json', destination / 'tasks_extended.json')
    for name in ('results', 'logs', 'plots', 'slot_cache'):
        (destination / name).mkdir()
    shutil.copy2(ROOT / 'results/original_artifact_hashes.json',
                 destination / 'results/original_artifact_hashes.json')

    def command(argv, log):
        print('Running', ' '.join(argv), 'in', destination, flush=True)
        with (destination / 'logs' / log).open('w') as output:
            subprocess.run(argv, cwd=destination, stdout=output,
                           stderr=subprocess.STDOUT, check=True)

    command(['uv', 'sync', '--frozen'], 'sync.log')
    with (destination / 'logs/server.log').open('w') as output:
        server = subprocess.Popen(['bash', 'serve.sh'], cwd=destination,
                                  stdout=output, stderr=subprocess.STDOUT)
    (destination / 'logs/server.pid').write_text(str(server.pid)+'\n')
    try:
        deadline = time.monotonic()+120
        while True:
            if server.poll() is not None:
                raise RuntimeError('Server exited; inspect logs/server.log')
            try:
                with urllib.request.urlopen('http://127.0.0.1:8091/health', timeout=2) as response:
                    healthy = json.load(response).get('status') == 'ok'
                if healthy:
                    break
            except (OSError, urllib.error.URLError):
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError('Server did not become healthy within 120 seconds')
            time.sleep(.25)
        command(['uv', 'run', 'python', 'run.py', '--phase', 'smoke'], 'smoke_final.log')
        shutil.copy2(destination / 'results/smoke.json', destination / 'results/smoke_initial.json')
        command(['uv', 'run', 'pytest', '-q'], 'tests.log')
        command(['uv', 'run', 'python', 'run.py', '--phase', 'pilot'], 'pilot.log')
        shutil.copy2(destination / 'results/environment.json', destination / 'results/environment_pilot.json')
        shutil.copy2(destination / 'engine.py', destination / 'snapshots/engine_original_pilot.py')
        for script, log in [('run.py', 'extended.log'), ('repeat_500ms.py', 'repeat.log'),
                            ('analyze.py', 'analysis.log'), ('write_report.py', 'report.log'),
                            ('verify_outputs.py', 'validation.log')]:
            argv = ['uv', 'run', 'python', script]
            if script == 'run.py':
                argv += ['--phase', 'extended']
            command(argv, log)
        print('Completed and verified 480 fresh measured episodes in', destination)
    finally:
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == '__main__':
    main()
