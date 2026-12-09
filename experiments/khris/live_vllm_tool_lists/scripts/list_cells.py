"""Print run_cell.py argument lines for the cells of the given stages (configs/cells.json order)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
stages = sys.argv[1].split(",")
for c in json.loads((ROOT / "configs" / "cells.json").read_text())["cells"]:
    if c["stage"] in stages:
        a = f"--cell-id {c['cell_id']} --policy {c['policy']} --cache {c['cache']} --concurrency {c['concurrency']} --rep {c['rep']}"
        if c.get("smoke"):
            a += f" --smoke --limit {c['limit']}"
        print(a)
