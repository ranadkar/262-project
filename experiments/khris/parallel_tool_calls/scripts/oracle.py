"""Part C: oracle schedules on the reference calls of the 60/60 cells (REQUEST §4).

    python scripts/oracle.py

Reads results/replay/<reference cell>.jsonl (run replay.py first). Writes results/oracle.jsonl
and results/g2.json (gate G2).
"""

from __future__ import annotations

import json

from common import RESULTS, check_vendor, config, read_jsonl
from harness import oracle_episode

ORDERS = {"SEQ": ["fwd"], "PAR": ["fwd", "rev", "shuffle1", "shuffle2"], "PAR-C": ["fwd", "rev", "shuffle1", "shuffle2"]}


def main():
    check_vendor()
    g1 = json.loads((RESULTS / "g1.json").read_text())
    rows, gate = [], {}
    for ref_cell in config()["reference_cells"]:
        if not g1.get(ref_cell, {}).get("pass"):
            raise SystemExit(f"reference cell {ref_cell} did not pass G1")
        eps = read_jsonl(RESULTS / "replay" / f"{ref_cell}.jsonl")
        bad = []
        for ep in eps:
            for policy, orders in ORDERS.items():
                runs = [oracle_episode(ep["domain"], ep["key"], ep["reference_calls"], policy, order=o)
                        for o in orders]
                for r in runs:
                    r["ref_cell"] = ref_cell
                    r["ref_ok"] = ep["record"]["ok"]
                    rows.append(r)
                same = len({(r["rounds"], r["n"]) for r in runs}) == 1
                if not all(r["valid"] for r in runs) or not same:
                    bad.append({"domain": ep["domain"], "key": ep["key"], "policy": policy,
                                "valid": [r["valid"] for r in runs], "rounds": [r["rounds"] for r in runs],
                                "detail": [{k: r[k] for k in ("ok", "status", "blocked", "left", "proc_clean")}
                                           for r in runs if not r["valid"]][:1]})
        gate[ref_cell] = {"episodes": len(eps), "invalid_or_order_dependent": len(bad), "pass": not bad,
                          "first": bad[:8]}
        print(f"{ref_cell}: {len(eps)} episodes, {len(bad)} failing policy runs", flush=True)
    with open(RESULTS / "oracle.jsonl", "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    (RESULTS / "g2.json").write_text(json.dumps(gate, indent=1))
    print("G2", "PASS" if all(g["pass"] for g in gate.values()) else "FAIL")


if __name__ == "__main__":
    main()
