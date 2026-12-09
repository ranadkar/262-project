"""KV8 paths and small helpers. (kv7lib.py, copied unmodified, names this folder ``KV7`` because it
computes the root from its own location; new KV8 code uses the names below.)"""
from __future__ import annotations

import hashlib
from pathlib import Path

import kv7lib as _K7

KV8 = Path(__file__).resolve().parents[1]
KV7 = KV8.parent / "KV7_procedure_duties"
KV6 = KV8.parent / "KV6_native_catalog"
assert _K7.KV6 == KV6 and _K7.KV7 == KV8

eligible = _K7.eligible


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
