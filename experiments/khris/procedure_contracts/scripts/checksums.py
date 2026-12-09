"""SHA-256 of KV7's scripts, tests, configs and recon outputs -> checksums.json."""
import hashlib
import json
from pathlib import Path

KV7 = Path(__file__).resolve().parents[1]
out = {}
for sub in ("scripts", "tests", "configs", "results/recon", "results/tests", "results/gates", "results/pilot", "results/cells", "results/analysis"):
    for p in sorted((KV7 / sub).rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            out[str(p.relative_to(KV7))] = hashlib.sha256(p.read_bytes()).hexdigest()
(KV7 / "checksums.json").write_text(json.dumps(out, indent=1))
print(len(out), "files")
