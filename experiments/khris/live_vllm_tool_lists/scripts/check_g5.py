"""G5 over the finished concurrency-1 DYNAMIC/STABLE cells (exit 1 if any pair fails)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gates  # noqa: E402

raw = ROOT / "results" / "raw"
stage = sys.argv[1] if len(sys.argv) > 1 else "c1"
pols = ["DYNAMIC", "STABLE"] if stage == "c1" else ["STABLE200"]
res, ok = {}, True
for pol in pols:
    for cache in ("on", "off"):
        a, b = (raw / f"{pol}_{cache}_c1_r{r}.jsonl" for r in (1, 2))
        ra = [json.loads(x) for x in a.read_text().splitlines()]
        rb = [json.loads(x) for x in b.read_text().splitlines()]
        g = gates.g5(ra, rb)
        res[f"{pol}_{cache}_c1"] = g
        ok &= g["pass"]
(ROOT / "results" / f"g5_{stage}.json").write_text(json.dumps(res, indent=1))
print(("G5_PASS" if ok else "G5_FAIL"), json.dumps({k: round(v["rel_diff"], 4) for k, v in res.items()}))
sys.exit(0 if ok else 1)
