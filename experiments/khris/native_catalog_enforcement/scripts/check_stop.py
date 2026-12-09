"""Pilot stop rule applied to one finished cell (REQUEST §3.6, coordinator's Stage 1 brief):
any episode `error`, > 5% of decisions at the 1024-token cap, or > 5% unparseable calls. Also
checks the cell holds every id of its episode set exactly once. Exit 1 if the rule triggers.
    python -I -B scripts/check_stop.py --tag stage1 --cell 4b_NONE_native_cuda --set test
"""
import argparse
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--cell", required=True)
    ap.add_argument("--set", default="test")
    a = ap.parse_args()
    d = ROOT / "results" / a.tag
    eps = [json.loads(x) for x in (d / f"{a.cell}.episodes.jsonl").read_text().splitlines()]
    decs = [json.loads(x) for x in gzip.open(d / f"{a.cell}.decisions.jsonl.gz", "rt")]
    cfg = json.loads((ROOT / "configs" / "episodes.json").read_text())
    want = sorted(f"{dom}:{i}" for dom, labs in cfg[a.set].items() for ids in labs.values() for i in ids)
    have = sorted(f"{e['domain']}:{e['id']}" for e in eps)
    nd = max(1, len(decs))
    r = {"cell": a.cell, "episodes": len(eps), "ids_match": have == want, "errors": [e["error"] for e in eps if e["error"]],
         "decisions": len(decs), "cap_hit": sum(bool(x["cap_hit"]) for x in decs),
         "parse_error": sum(bool(x["parse_error"]) for x in decs)}
    r["cap_rate"], r["parse_rate"] = r["cap_hit"] / nd, r["parse_error"] / nd
    r["triggered"] = bool(r["errors"] or r["cap_rate"] > 0.05 or r["parse_rate"] > 0.05 or not r["ids_match"])
    (d / f"{a.cell}.stopcheck.json").write_text(json.dumps(r, indent=1))
    print(("STOP_RULE_TRIGGERED " if r["triggered"] else "STOP_RULE_OK ") + json.dumps(r))
    sys.exit(1 if r["triggered"] else 0)


if __name__ == "__main__":
    main()
