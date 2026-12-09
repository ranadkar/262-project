"""Session helper: await the current primary process, then run remaining phases."""
import argparse
from pathlib import Path
import subprocess
import sys
import time

p=argparse.ArgumentParser();p.add_argument('--primary-pid',type=int,required=True);args=p.parse_args()
while Path(f'/proc/{args.primary_pid}').exists():time.sleep(1)
assert len(Path('results/episodes.jsonl').read_text().splitlines())==180,'Primary incomplete; control not started'
for script,log in [('cache_disabled_control.py','control.log'),('analyze.py','analysis.log'),('write_report.py','report.log')]:
    print('Starting',script,flush=True)
    with Path('logs',log).open('w') as out:
        subprocess.run([sys.executable,script],stdout=out,stderr=subprocess.STDOUT,check=True)
    print('Completed',script,flush=True)
