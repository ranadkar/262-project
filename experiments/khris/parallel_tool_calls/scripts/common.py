"""P1 shared paths, the cell list and call parsing. No torch, no model: P1 never runs an LLM.

``parse_calls`` and ``check_vendor`` are copied from KV5 (`../KV5_fastforward_ablation/scripts/
common.py`) so replayed turns are parsed exactly as the logged ones were.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime"
SOPBENCH = RUNTIME / "sopbench"
VENDOR = ROOT / "vendor"
RESULTS = ROOT / "results"
CONFIGS = ROOT / "configs"
INPUTS = {  # read-only inputs
    "KV4": ROOT.parent / "KV4_distractor_scaling" / "results",
    "KV5": ROOT.parent / "KV5_fastforward_ablation" / "results",
}
SEED = 20261116
SUBMIT = "submit_result"
FF = {"on": "acorn", "off": "mask"}  # ACORN condition

DOMAINS = [
    "aircraft_inspection",
    "content_flagging",
    "customer_service",
    "patient_intake",
    "warehouse_package_inspection",
]

for p in (VENDOR / "ACORN", VENDOR / "ContrAgent"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def check_vendor():
    """Raise unless acorn, benchmarks and contragent import from this folder's vendor/."""
    import acorn
    import benchmarks.amazon_sopbench.pack as pack
    import contragent

    for mod in (acorn, pack, contragent):
        if not Path(mod.__file__).resolve().is_relative_to(VENDOR.resolve()):
            raise RuntimeError(f"{mod.__name__} imported from {mod.__file__}, not {VENDOR}")


def config() -> dict:
    return json.loads((CONFIGS / "cells.json").read_text())


def load_cells() -> list[dict]:
    return config()["cells"]


def cell_path(cell: dict) -> Path:
    return INPUTS[cell["exp"]] / "cells" / f"{cell['id']}.jsonl"


def granularity(cell: dict) -> str:
    return "hint" if cell["cond"] == "HINT" else "step"


def read_jsonl(path) -> list[dict]:
    return [json.loads(line) for line in open(path) if line.strip()]


_CALL = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.S)


def parse_calls(text: str) -> tuple[list[dict], str | None, bool]:
    """Returns (calls, plain_text, parse_error)."""
    calls, err = [], False
    for blob in _CALL.findall(text):
        try:
            obj = json.loads(blob)
            calls.append({"name": obj["name"], "args": obj.get("arguments", {}) or {}})
        except (ValueError, KeyError, TypeError):
            err = True
    if "<tool_call>" in text and not calls:
        err = True
    plain = _CALL.sub("", text).replace("<tool_call>", "").strip() or None
    return calls, plain, err


def canon(call: dict) -> str:
    return json.dumps([call["name"], call["args"]], sort_keys=True, ensure_ascii=False, default=str)
