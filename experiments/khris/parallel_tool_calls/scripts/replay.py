"""Part B: replay every logged episode of every cell through ACORN (REQUEST §4).

    python scripts/replay.py            # all cells in configs/cells.json
    python scripts/replay.py --cell 4b_STABLE_native_far_cuda

Writes results/replay/<cell>.jsonl (one record per episode) and results/g1.json (gate G1).
No LLM, no GPU; about a second per cell.
"""

from __future__ import annotations

import argparse
import json
import time

from common import RESULTS, cell_path, check_vendor, load_cells, read_jsonl
from harness import replay_episode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cell", default=None)
    args = ap.parse_args()
    check_vendor()
    out_dir = RESULTS / "replay"
    out_dir.mkdir(parents=True, exist_ok=True)
    gate_path = RESULTS / "g1.json"
    gate = json.loads(gate_path.read_text()) if gate_path.exists() and args.cell else {}
    for cell in load_cells():
        if args.cell and cell["id"] != args.cell:
            continue
        t0 = time.time()
        rows = read_jsonl(cell_path(cell))
        outs, skipped = [], 0
        for rec in rows:
            if "decisions" not in rec or rec.get("error"):
                skipped += 1
                continue
            outs.append(replay_episode(cell, rec))
        with open(out_dir / f"{cell['id']}.jsonl", "w") as fh:
            for o in outs:
                fh.write(json.dumps(o, ensure_ascii=False, default=str) + "\n")
        bad = [o for o in outs if not o["identity"]["ok"]]
        side = [o for o in outs if not o["identity"].get("classify_pass_identical", False)]
        gate[cell["id"]] = {
            "episodes": len(outs),
            "skipped_error_records": skipped,
            "identical": len(outs) - len(bad),
            "classify_pass_identical": len(outs) - len(side),
            "pass": not bad and not side and skipped == 0 and len(outs) == 60,
            "first_diffs": [{"domain": o["domain"], "key": o["key"], "diffs": o["identity"]["diffs"][:3]}
                            for o in bad[:5]],
        }
        print(f"{cell['id']}: {len(outs)} episodes, identical {len(outs) - len(bad)}, "
              f"classify-pass identical {len(outs) - len(side)}, {time.time() - t0:.1f}s", flush=True)
    gate_path.write_text(json.dumps(gate, indent=1))
    print("G1", "PASS" if all(g["pass"] for g in gate.values()) else "FAIL")


if __name__ == "__main__":
    main()
