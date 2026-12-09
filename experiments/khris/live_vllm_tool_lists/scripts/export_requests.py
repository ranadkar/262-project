"""Post-hoc export (added after the frozen analysis, no new statistics): one tidy row per timed
request, for poster figures (e.g. TTFT against uncached prompt tokens). Smoke cells excluded.
    python scripts/export_requests.py [results_dir]  -> <results>/analysis/csv/requests.csv
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
d = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results"
out = d / "analysis" / "csv" / "requests.csv"
out.parent.mkdir(parents=True, exist_ok=True)
cols = ["cell", "policy", "cache", "concurrency", "rep", "domain", "key", "ep_index", "i", "client", "prompt_tokens",
        "cached_tokens", "uncached_tokens", "completion_tokens", "ttft_s", "total_s", "decode_s", "ms_per_out_token", "t_send"]
n = 0
with open(out, "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(cols)
    for mp in sorted((d / "raw").glob("*.meta.json")):
        m = json.loads(mp.read_text())
        if m.get("smoke"):
            continue
        for line in mp.with_name(mp.name.replace(".meta.json", ".jsonl")).read_text().splitlines():
            r = json.loads(line)
            dec = r["total_s"] - r["ttft_s"]
            w.writerow([m["cell_id"], m["policy"], m["cache"], m["concurrency"], m["rep"], r["domain"], r["key"],
                        r["ep_index"], r["i"], r["client"], r["prompt_tokens"], r["cached_tokens"],
                        r["prompt_tokens"] - (r["cached_tokens"] or 0), r["completion_tokens"], r["ttft_s"], r["total_s"],
                        dec, 1000 * dec / max(1, r["completion_tokens"] - 1), r["t_send"]])
            n += 1
print(n, "requests ->", out)
