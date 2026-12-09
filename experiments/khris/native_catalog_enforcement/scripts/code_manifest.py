"""sha256 manifest of the code the AWS box runs (scripts/, tests/, vendor/, configs/, REQUEST.md,
PLAN.md). ``write`` on the Mac before sync; ``check`` on the box after sync (exit 1 on mismatch).
    python3 -I -B scripts/code_manifest.py write|check
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "configs" / "code_manifest.json"
PARTS = ["scripts", "tests", "vendor", "configs", "REQUEST.md", "PLAN.md"]


def files():
    for p in PARTS:
        q = ROOT / p
        for f in ([q] if q.is_file() else sorted(q.rglob("*"))):
            if f.is_file() and f != OUT and "__pycache__" not in f.parts and f.name != ".DS_Store" \
                    and ".omc" not in f.parts and f.suffix != ".pyc":
                yield f


def table():
    return {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files()}


if __name__ == "__main__":
    if sys.argv[1] == "write":
        t = table()
        OUT.write_text(json.dumps(t, indent=0, sort_keys=True))
        print(f"manifest: {len(t)} files")
    else:
        want = json.loads(OUT.read_text())
        have = table()
        bad = [k for k, v in want.items() if have.get(k) != v]
        extra = [k for k in have if k not in want]
        print(f"manifest check: {len(want)} files, {len(bad)} differ/missing, {len(extra)} extra")
        for k in bad[:20]:
            print("  BAD", k)
        sys.exit(1 if bad else 0)
