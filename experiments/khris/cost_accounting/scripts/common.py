"""Paths, constants and hashing for RV2. Source folders are read only."""
from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENTS = ROOT.parent
RESULTS = ROOT / "results"
RUNTIME = ROOT / ".runtime"
TOKENIZER_4B = RUNTIME / "tokenizer_4b"

SRC = {
    "KV4": EXPERIMENTS / "KV4_distractor_scaling",
    "KV6": EXPERIMENTS / "KV6_native_catalog",
    "KV7": EXPERIMENTS / "KV7_procedure_duties",
    "KV8": EXPERIMENTS / "KV8_hint_plus_enforcement",
}

B = 5000
SEED = 20261207

ENGINE = "project HF research engine (engine.py: explicit-KV fp32 forward, eager attention, greedy, Python decode loop)"
ENGINE_CAVEAT = ("Wall clock of the project's research engine, one request at a time; not a serving latency "
                 "(the source READMEs make the same point). Shares say where this engine's time went.")

KV7_ARMS = ["NONE", "BASE", "HINT", "P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND"]
KV8_ARMS = ["BASE", "HINT", "P_BARE", "H_BARE", "P_GUIDE", "H_GUIDE", "P_HIDE", "H_HIDE", "P_MASK", "H_MASK",
            "P_APPEND", "H_APPEND"]
KV6_ARMS = ["NONE", "BLOCK", "STEP", "STABLE", "APPEND"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
