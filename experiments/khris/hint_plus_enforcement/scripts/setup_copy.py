"""KV8 setup: copy KV7's harness (scripts), KV7's test suite and both vendor trees unmodified and
record SHA-256 provenance in configs/provenance.json. KV7's folder is only read.

- scripts: the modules KV8 runs unchanged. KV7's analysis.py is kept as analysis_kv7.py (same
  bytes; KV8's own analysis.py is new) because KV7's test suite tests it.
- tests/kv7/: KV7's four test files, byte for byte (run with tests/kv7/conftest.py, a KV8 file).
- vendor/ContrAgent, vendor/ACORN: every file except __pycache__.

    python3 -I -B scripts/setup_copy.py
"""
import hashlib
import json
import shutil
from pathlib import Path

KV8 = Path(__file__).resolve().parents[1]
KV7 = KV8.parent / "KV7_procedure_duties"

SCRIPTS = ["arms.py", "catalog.py", "common.py", "decoding.py", "duties.py", "engine.py", "gate.py",
           "kv6paths.py", "kv7lib.py", "kv7loop.py", "loop.py", "sopenv.py", "stats.py", "texts.py",
           "checksums.py"]
RENAMED = {"analysis.py": "analysis_kv7.py"}
TESTS = ["test_analysis.py", "test_duties.py", "test_kv7loop.py", "test_texts.py"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def copy(src: Path, dst: Path) -> dict:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    a, b = sha(src), sha(dst)
    return {"source": str(src), "sha256": a, "copy_sha256": b, "identical": a == b}


def main():
    out = {"written": "2026-11-30", "note": "Copied from KV7 unmodified; KV7 is read-only for KV8.",
           "scripts": {}, "tests": {}, "vendor": {}}
    for f in SCRIPTS:
        out["scripts"][f"scripts/{f}"] = copy(KV7 / "scripts" / f, KV8 / "scripts" / f)
    for f, g in RENAMED.items():
        out["scripts"][f"scripts/{g}"] = dict(copy(KV7 / "scripts" / f, KV8 / "scripts" / g),
                                              note=f"KV7 scripts/{f}, same bytes, renamed")
    for f in TESTS:
        out["tests"][f"tests/kv7/{f}"] = copy(KV7 / "tests" / f, KV8 / "tests" / "kv7" / f)
    mism = 0
    for tree in ("ContrAgent", "ACORN"):
        n = 0
        files = {}
        for src in sorted((KV7 / "vendor" / tree).rglob("*")):
            if src.is_dir() or "__pycache__" in src.parts:
                continue
            rel = src.relative_to(KV7)
            r = copy(src, KV8 / rel)
            mism += int(not r["identical"])
            files[str(rel)] = r["sha256"]
            n += 1
        out["vendor"][tree] = {"files": n, "sha256": files}
    out["mismatches"] = mism + sum(not v["identical"] for v in out["scripts"].values()) + \
        sum(not v["identical"] for v in out["tests"].values())
    (KV8 / "configs" / "provenance.json").write_text(json.dumps(out, indent=1))
    print("scripts", len(out["scripts"]), "tests", len(out["tests"]),
          {t: v["files"] for t, v in out["vendor"].items()}, "mismatches", out["mismatches"])


if __name__ == "__main__":
    main()
