"""KV6 AWS spend ledger (REQUEST G6). Copied from KV5's aws_cost.py (itself KV4's); KV6 changes:
the ledger file is KV6's own (results/aws_ledger.jsonl), cap $20 for Stage 1 (report at $15),
and the docstring. The student role cannot read billing, so spend is estimated from our own
launch/start/stop/terminate events at on-demand rates plus EBS. Machines that already exist are
logged as ``adopt``: KV6 charges their running hours only, their disks stay on KV4's ledger.

    python scripts/aws_cost.py status                 # total, per instance, reconcile with AWS
    python scripts/aws_cost.py check g6e.xlarge 3     # exit 1 unless a 3 h run fits the rules
    python scripts/aws_cost.py log start i-0abc g6e.xlarge [--ts ISO]
    python scripts/aws_cost.py fix                    # log stops AWS did itself (idle auto-stop, watchdog)
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

LEDGER = Path(__file__).resolve().parents[1] / "results" / "aws_ledger.jsonl"
PROFILE, REGION, OWNER = "contragent", "us-west-2", "khris"
# $/h on-demand, from the sandbox guide (2026-10-28)
RATES = {"t3.large": 0.08, "g6e.xlarge": 1.86, "g6e.2xlarge": 2.24, "p5.4xlarge": 6.88, "g6e.12xlarge": 10.49}
DISK_GB, EBS_GB_MONTH = 200, 0.08
DISK_RATE_H = DISK_GB * EBS_GB_MONTH / 730
CAP, WARN = 39.0, 15.0  # KV6 total cap after A2 (Stage 1 $20, Stage 1 + Stage 2 $39)


def _t(s: str) -> datetime:
    return datetime.fromisoformat(s)


def _h(a: datetime, b: datetime) -> float:
    return max(0.0, (b - a).total_seconds() / 3600)


def _state(events: list[dict]):
    """Per instance: (type, open running-since or None, open disk-since or None)."""
    st = {}
    for e in sorted(events, key=lambda e: e["ts"]):
        typ, run, disk = st.get(e["id"], (e["type"], None, None))
        t = _t(e["ts"])
        if e["event"] == "launch":
            run, disk = t, t
        elif e["event"] == "adopt":
            disk = disk or t  # exists in AWS; its disk is charged on KV4's ledger
        elif e["event"] == "start":
            run = run or t
        elif e["event"] in ("stop", "terminate"):
            run = None
            if e["event"] == "terminate":
                disk = None
        st[e["id"]] = (typ, run, disk)
    return st


def spent_by_instance(events: list[dict], now: datetime) -> dict[str, float]:
    out = defaultdict(float)
    run, disk = {}, {}
    for e in sorted(events, key=lambda e: e["ts"]):
        i, t, rate = e["id"], _t(e["ts"]), RATES[e["type"]]
        if e["event"] == "launch":
            run[i], disk[i] = t, t
        elif e["event"] == "start":
            run.setdefault(i, t)
        elif e["event"] in ("stop", "terminate"):
            if i in run:
                out[i] += _h(run.pop(i), t) * rate
            if e["event"] == "terminate" and i in disk:
                out[i] += _h(disk.pop(i), t) * DISK_RATE_H
    types = {e["id"]: e["type"] for e in events}
    for i, t in run.items():
        out[i] += _h(t, now) * RATES[types[i]]
    for i, t in disk.items():
        out[i] += _h(t, now) * DISK_RATE_H
    return dict(out)


def spent(events: list[dict], now: datetime) -> float:
    return sum(spent_by_instance(events, now).values())


def project(type_: str, hours: float) -> float:
    return hours * (RATES[type_] + DISK_RATE_H)


def reconcile(events: list[dict], aws_rows: list[dict]) -> list[str]:
    """Differences between the ledger and AWS (rows: {id, state, type})."""
    st = _state(events)
    problems = []
    live = {r["id"]: r for r in aws_rows}
    for i, r in live.items():
        if i not in st or st[i][2] is None:
            problems.append(f"{i} ({r['type']}, {r['state']}) exists in AWS but not in the ledger")
        elif r["state"] in ("pending", "running") and st[i][1] is None:
            problems.append(f"{i} is {r['state']} in AWS but stopped in the ledger")
        elif r["state"] in ("stopping", "stopped") and st[i][1] is not None:
            problems.append(f"{i} is {r['state']} in AWS but running in the ledger (run `fix`)")
    for i, (_, _, disk) in st.items():
        if disk is not None and i not in live:
            problems.append(f"{i} is in the ledger but not in AWS (terminated outside the wrapper?)")
    return problems


def can_start(events, type_, hours, now, aws_rows=None, user_ok=False) -> tuple[bool, str]:
    if aws_rows is not None:
        problems = reconcile(events, aws_rows)
        if problems:
            return False, "ledger out of sync: " + "; ".join(problems)
    s = spent(events, now)
    p = project(type_, hours)
    if s + p > CAP:
        return False, f"cap: spent ${s:.2f} + projected ${p:.2f} > ${CAP:.0f}"
    if s >= WARN and not user_ok:
        return False, f"spent ${s:.2f} ≥ ${WARN:.0f}: report to user first (then --user-ok)"
    return True, f"ok: spent ${s:.2f} + projected ${p:.2f} ≤ ${CAP:.0f}"


def parse_transition_time(reason: str) -> datetime | None:
    m = re.search(r"\((\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) GMT\)", reason or "")
    return datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc) if m else None


def load(path=LEDGER) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def append(event: dict, path=LEDGER):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as fh:
        fh.write(json.dumps(event) + "\n")


def aws_rows() -> list[dict]:
    out = subprocess.run(
        ["aws", "ec2", "describe-instances", "--profile", PROFILE, "--region", REGION, "--filters",
         f"Name=tag:Owner,Values={OWNER}", "Name=instance-state-name,Values=pending,running,stopping,stopped",
         "--query", "Reservations[].Instances[].[InstanceId,State.Name,InstanceType,StateTransitionReason]",
         "--output", "json"], capture_output=True, text=True, check=True).stdout
    return [{"id": i, "state": s, "type": t, "reason": r} for i, s, t, r in json.loads(out)]


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    c = sub.add_parser("check")
    c.add_argument("type", choices=list(RATES))
    c.add_argument("hours", type=float)
    c.add_argument("--user-ok", action="store_true")
    lg = sub.add_parser("log")
    lg.add_argument("event", choices=["launch", "adopt", "start", "stop", "terminate"])
    lg.add_argument("id")
    lg.add_argument("type", choices=list(RATES))
    lg.add_argument("--spot", action="store_true")
    lg.add_argument("--ts", default=None)
    sub.add_parser("fix")
    to = sub.add_parser("type-of")
    to.add_argument("id")
    args = ap.parse_args()
    now = datetime.now(timezone.utc)
    events = load()

    if args.cmd == "log":
        append({"ts": args.ts or now.isoformat(), "event": args.event, "id": args.id, "type": args.type, "spot": args.spot})
        print(f"logged {args.event} {args.id}; spent now ${spent(load(), now):.2f}")
    elif args.cmd == "type-of":
        print(next(e["type"] for e in reversed(events) if e["id"] == args.id))
    elif args.cmd == "check":
        ok, msg = can_start(events, args.type, args.hours, now, aws_rows=aws_rows(), user_ok=args.user_ok)
        print(msg)
        sys.exit(0 if ok else 1)
    elif args.cmd == "fix":
        st = _state(events)
        for r in aws_rows():
            if r["state"] in ("stopping", "stopped") and r["id"] in st and st[r["id"]][1] is not None:
                t = parse_transition_time(r["reason"]) or now
                append({"ts": t.isoformat(), "event": "stop", "id": r["id"], "type": r["type"], "spot": False,
                        "note": "stopped outside the wrapper: " + (r["reason"] or "")})
                print(f"logged stop {r['id']} at {t.isoformat()}")
    else:
        rows = aws_rows()
        for i, v in spent_by_instance(events, now).items():
            print(f"  {i}: ${v:.2f}")
        print(f"KV6 spent: ${spent(events, now):.2f} of ${CAP:.0f} (report at ${WARN:.0f})")
        for p in reconcile(events, rows) or ["ledger matches AWS"]:
            print("  " + p)


if __name__ == "__main__":
    main()
