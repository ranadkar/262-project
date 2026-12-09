"""On-box watchdog (KV6 REQUEST G6; copied from KV5, which copied KV4; code unchanged). Shuts the machine down (on-demand → stopped, Spot →
terminated) when this machine's run would exceed the remaining budget, or when the job ends.
Results are synced to S3 first.

    nohup python watchdog.py --cap-remaining 40 --rate 1.86 --pid <job pid> --sync "<cmd>" &
"""

from __future__ import annotations

import argparse
import os
import subprocess
import time

MARGIN_USD = 1.0


def should_stop(elapsed_h: float, rate: float, cap_remaining: float, job_alive: bool) -> bool:
    return (not job_alive) or elapsed_h * rate >= cap_remaining - MARGIN_USD


def _alive(pid: int) -> bool:
    """True if ``pid`` exists (owned by anyone). ``pid`` 0 = no job to watch: budget limit only."""
    if pid == 0:
        return True
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:  # exists, owned by another user (e.g. pid 1)
        return True
    except ProcessLookupError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap-remaining", type=float, required=True, help="USD left for this machine's run")
    ap.add_argument("--rate", type=float, required=True, help="USD per hour (instance + disk)")
    ap.add_argument("--pid", type=int, required=True, help="job pid; 0 = budget limit only")
    ap.add_argument("--sync", default="", help="shell command that copies results to S3")
    ap.add_argument("--every", type=int, default=60)
    args = ap.parse_args()
    t0 = time.time()
    while True:
        alive = _alive(args.pid)
        if should_stop((time.time() - t0) / 3600, args.rate, args.cap_remaining, alive):
            reason = "job finished" if not alive else "budget limit reached"
            print(f"watchdog: {reason}; syncing and shutting down", flush=True)
            if args.sync:
                subprocess.run(args.sync, shell=True, check=False)
            subprocess.run(["sudo", "shutdown", "-h", "now"], check=False)
            return
        time.sleep(args.every)


if __name__ == "__main__":
    main()
