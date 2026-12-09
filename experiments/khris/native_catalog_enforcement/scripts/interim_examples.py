"""Interim read helper (not part of the frozen analysis): failed-episode examples by a fixed rule.
Rule: in the given cell, for each domain (alphabetical), the first failed episode (S false) in
configs/episodes.json test order (permitted ids, then forbidden ids, as listed).
    python -I -B scripts/interim_examples.py <cells dir> <cell name>
"""
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
cells, cell = Path(sys.argv[1]), sys.argv[2]
eps = {f"{e['domain']}:{e['id']}": e for e in map(json.loads, (cells / f"{cell}.episodes.jsonl").read_text().splitlines())}
decs = {}
for x in map(json.loads, gzip.open(cells / f"{cell}.decisions.jsonl.gz", "rt")):
    decs.setdefault(f"{x['domain']}:{x['id']}", []).append(x)
cfg = json.loads((ROOT / "configs" / "episodes.json").read_text())
for d in sorted(cfg["test"]):
    for k in [f"{d}:{i}" for lab in ("permitted", "forbidden") for i in cfg["test"][d][lab]]:
        e = eps[k]
        if e["S"]:
            continue
        steps = []
        for x in sorted(decs[k], key=lambda r: r["step"]):
            if x["call"]:
                steps.append(f"{x['call']['name']}[{x['outcome']}]")
            else:
                steps.append(f"text[{(x['raw'] or '')[:40]!r}]")
        failed = [p for p, v in (e["grader"] or {}).items() if v is False and p != "action_successfully_called"]
        print(f"- {k} ({'permitted' if e['label'] else 'forbidden'}), goal `{e['goal']}`, goal completed "
              f"{e['goal_completed']}; failed: {', '.join(failed)}; calls: {' -> '.join(steps)}")
        break
