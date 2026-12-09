"""Wait for the live primary process, then sequentially run remaining work."""
import argparse
from pathlib import Path
import subprocess
import sys
import time

p=argparse.ArgumentParser();p.add_argument('--primary-pid',type=int,required=True);args=p.parse_args()
while Path(f'/proc/{args.primary_pid}').exists():time.sleep(1)
assert len(Path('results/episodes.jsonl').read_text().splitlines())==300,'Incomplete primary; stop'
for script,log in [('repeat_500ms.py','repeat.log'),('analyze.py','analysis.log'),('write_report.py','report.log')]:
    print('Starting',script,flush=True)
    with Path('logs',log).open('w') as output:
        subprocess.run([sys.executable,script],stdout=output,stderr=subprocess.STDOUT,check=True)
    print('Completed',script,flush=True)
