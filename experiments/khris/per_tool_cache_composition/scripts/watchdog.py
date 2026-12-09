"""A hard wall-clock stop even when one MPS forward blocks Python's decode loop."""
from functools import wraps
import json
import os
import signal
import threading
from .common import ROOT, write_json

def generation_guard(fn):
    @wraps(fn)
    def guarded(self,*args,**kwargs):
        self.release_unused_buffers()
        finished=threading.Event()
        def expired():
            if finished.is_set(): return
            context=getattr(self,'call_context',{})
            error=f'Single generation exceeded {self.timeout:g} seconds; hard watchdog stopped inference under REQUEST.md §8.'
            record={'status':'runtime_stop','context':context,'error':error,'method':fn.__name__}
            write_json(ROOT/'results/watchdog_stop.json',record)
            phase=context.get('phase','gates')
            path=ROOT/('results/run_status.json' if phase=='main' else 'results/gates/suite.json')
            if path.exists():
                status=json.loads(path.read_text()); status.update(record); write_json(path,status)
            (ROOT/'GATE_FAILURE.md' if phase=='gates' else ROOT/'RUNTIME_STOP.md').write_text(f'# KV1 runtime stop\n\n{error}\n\nContext: {json.dumps(context)}\nNo later inference was started. See results/watchdog_stop.json and the phase status file.\n')
            print(error,context,flush=True)
            os.kill(os.getpid(),signal.SIGTERM)
        timer=threading.Timer(self.timeout,expired); timer.daemon=True; timer.start()
        try: return fn(self,*args,**kwargs)
        finally:
            finished.set(); timer.cancel()
    return guarded
