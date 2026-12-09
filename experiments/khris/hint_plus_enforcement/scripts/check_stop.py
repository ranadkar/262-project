"""Stop rule after each KV8 test cell (REQUEST §3.5: KV7's per-cell stop check, unchanged; KV7's
check_stop.py with KV8's folder): any episode `error`, > 5% of decisions at the token cap, > 5%
unparseable, or episode ids not exactly the test ids of configs/episodes.json (96). Reads only these counts (no outcome is printed).
On a trigger writes results/cells/STOP with the reason and exits 1.

    python -I -B scripts/check_stop.py 4b_<ARM>_native_mps
"""
import gzip
import json
import sys
from pathlib import Path

KV8 = Path(__file__).resolve().parents[1]
cell = sys.argv[1]
d = KV8 / "results" / "cells"
cfg = json.loads((KV8 / "configs" / "episodes.json").read_text())
want = {(dom, i) for dom, labs in cfg["test"].items() for ids in labs.values() for i in ids}
eps = [json.loads(l) for l in (d / f"{cell}.episodes.jsonl").read_text().splitlines() if l.strip()]
ids = [(e["domain"], e["id"]) for e in eps]
n_dec = cap = unp = 0
with gzip.open(d / f"{cell}.decisions.jsonl.gz", "rt") as f:
    for line in f:
        r = json.loads(line)
        n_dec += 1
        cap += bool(r["cap_hit"])
        unp += bool(r["parse_error"])
errors = sum(1 for e in eps if e.get("error"))
reasons = []
if errors:
    reasons.append(f"{errors} episode errors")
if cap > 0.05 * n_dec:
    reasons.append(f"cap hits {cap}/{n_dec}")
if unp > 0.05 * n_dec:
    reasons.append(f"unparseable {unp}/{n_dec}")
if len(ids) != len(set(ids)) or set(ids) != want:
    reasons.append(f"ids: {len(ids)} records, {len(set(ids))} unique, {len(want ^ set(ids))} differ from the test list")
rec = {"cell": cell, "episodes": len(ids), "decisions": n_dec, "cap_hits": cap, "unparseable": unp,
       "errors": errors, "triggered": bool(reasons), "reasons": reasons}
(d / f"{cell}.stopcheck.json").write_text(json.dumps(rec, indent=1))
print(json.dumps(rec))
if reasons:
    (d / "STOP").write_text(json.dumps(rec, indent=1) + "\n")
    sys.exit(1)
