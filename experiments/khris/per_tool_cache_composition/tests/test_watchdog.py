import json
import subprocess
import sys
from pathlib import Path

def test_hard_watchdog_stops_blocked_call_before_later_work(tmp_path):
    code=f'''
from pathlib import Path
from types import SimpleNamespace
import time
import scripts.watchdog as watchdog
watchdog.ROOT=Path({str(tmp_path)!r})
(watchdog.ROOT/'results').mkdir()
@watchdog.generation_guard
def blocked(self):
    time.sleep(2)
    (watchdog.ROOT/'continued').write_text('unexpected')
blocked(SimpleNamespace(timeout=.05,release_unused_buffers=lambda:None,call_context={{'phase':'gates','gate':'test'}}))
'''
    result=subprocess.run([sys.executable,'-c',code],cwd=Path(__file__).resolve().parents[1],capture_output=True,text=True,timeout=5)
    assert result.returncode==-15
    assert not (tmp_path/'continued').exists()
    assert json.loads((tmp_path/'results/watchdog_stop.json').read_text())['status']=='runtime_stop'
    assert 'hard watchdog' in (tmp_path/'GATE_FAILURE.md').read_text()
