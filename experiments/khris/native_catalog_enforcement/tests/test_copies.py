"""Provenance of the modules copied from KV5 (configs/provenance.json)."""
import hashlib
import json
from pathlib import Path

KV6 = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def test_provenance_recorded_and_engine_byte_identical():
    prov = json.loads((KV6 / "configs" / "provenance.json").read_text())
    eng = prov["scripts/engine.py"]
    assert eng["copy"] == "verbatim"
    assert sha(KV6 / "scripts" / "engine.py") == eng["source_sha256"] == eng["kv6_sha256"]
    for f in ("scripts/common.py", "scripts/stats.py"):
        assert prov[f]["source_sha256"] and prov[f]["functions"]
        assert sha(KV6 / f) == prov[f]["kv6_sha256"]


def test_copied_functions_are_verbatim():
    import ast

    prov = json.loads((KV6 / "configs" / "provenance.json").read_text())
    for f in ("scripts/common.py", "scripts/stats.py"):
        if not Path(prov[f]["source_path"]).exists():  # e.g. on the AWS box: the KV5 folder is not there
            import pytest

            pytest.skip("KV5 source folder not on this machine; hashes are checked by the other test")
        src = Path(prov[f]["source_path"]).read_text()
        mine = (KV6 / f).read_text()
        s_defs = {n.name: ast.get_source_segment(src, n) for n in ast.parse(src).body
                  if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        m_defs = {n.name: ast.get_source_segment(mine, n) for n in ast.parse(mine).body
                  if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        for name in prov[f]["functions"]:
            assert m_defs[name] == s_defs[name], (f, name)
