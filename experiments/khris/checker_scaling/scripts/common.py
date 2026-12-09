"""RV1 shared paths and the import guard.

KV2's venv (shared through .runtime/venv) carries editable installs of KV2's vendor, so this
module puts RV1's own vendor copies first on sys.path and ``check_vendor`` raises unless
``acorn``, ``contragent`` and ContrAgent's SOPBench ``live`` harness import from RV1/vendor.
Run every script with ``python -I -B`` so nothing is written into vendor/ or other folders.
"""
from __future__ import annotations

import json
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor"
ACORN = VENDOR / "ACORN"
CONTRAGENT = VENDOR / "ContrAgent"
CA_EVAL = CONTRAGENT / "benchmarks" / "SOPBench" / "contragent_eval"
RESULTS = ROOT / "results"
CONFIGS = ROOT / "configs"
EXPERIMENTS = ROOT.parent

ACORN_COMMIT = "416bf9918025e98470d99da3180fe91b3cd37ee3"
CONTRAGENT_COMMIT = "e517b35963bb405923fc627a8c3e49a8084011af"


def use_rv1_vendor() -> None:
    for p in (str(CA_EVAL), str(ACORN), str(CONTRAGENT)):
        if p in sys.path:
            sys.path.remove(p)
        sys.path.insert(0, p)


def check_vendor() -> None:
    import acorn
    import contragent
    import live.enforce as enf

    for mod in (acorn, contragent, enf):
        if not Path(mod.__file__).resolve().is_relative_to(VENDOR.resolve()):
            raise RuntimeError(f"{mod.__name__} imported from {mod.__file__}, not {VENDOR}")


def machine() -> dict:
    import subprocess

    def sysctl(k):
        try:
            return subprocess.run(["sysctl", "-n", k], capture_output=True, text=True).stdout.strip()
        except OSError:
            return None

    return {"cpu": sysctl("machdep.cpu.brand_string"), "ncpu": sysctl("hw.ncpu"),
            "memsize": sysctl("hw.memsize"), "macos": platform.mac_ver()[0],
            "python": platform.python_version(), "implementation": platform.python_implementation(),
            "executable": sys.executable}


def config(name: str) -> dict:
    return json.loads((CONFIGS / name).read_text())
