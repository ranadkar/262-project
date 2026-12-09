"""Write checksums.json: sha256 of every file in the folder except .runtime, caches and checksums.json itself."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
out = {}
for p in sorted(ROOT.rglob("*")):
    rel = p.relative_to(ROOT).as_posix()
    if p.is_dir() or rel.startswith(".runtime") or "__pycache__" in rel or rel.endswith(".DS_Store") or rel == "checksums.json":
        continue
    out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
(ROOT / "checksums.json").write_text(json.dumps(out, indent=1) + "\n")
print(len(out), "files")
