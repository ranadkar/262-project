"""KV7 gate G1 (REQUEST §3.6): KV7's NONE and BASE on the Mac repeat KV6's dev pilot
(KV6/results/pilot/4b_NONE_native_mps.*, 4b_BLOCK_native_mps.*) decision for decision on the 13
dev episodes. Compared: per episode the KV6 episode fields; per decision, in order, every field
KV6 logs except wall-clock times (t_prefill, t_decode, wall) and the arm name. Pass = 0 differences.
The first differing decision of each cell is reported.

    python -I -B scripts/gate_g1.py  ->  results/gates/g1.{json,txt}
"""
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv7lib as K  # noqa: E402

EP_KEYS = ["label", "goal", "error", "gate_closed_at_start", "grader", "S", "goal_completed", "graded_calls",
           "stop_reason"]
SKIP_DEC = {"t_prefill", "t_decode", "wall", "arm"}
PAIRS = [("NONE", "4b_NONE_native_mps"), ("BASE", "4b_BLOCK_native_mps")]


def load(folder, cell):
    eps = {(r["domain"], r["id"]): r for r in map(json.loads, (folder / f"{cell}.episodes.jsonl").read_text().splitlines())}
    dec = {}
    with gzip.open(folder / f"{cell}.decisions.jsonl.gz", "rt") as f:
        for line in f:
            r = json.loads(line)
            dec.setdefault((r["domain"], r["id"]), []).append(r)
    return eps, dec


def main():
    out = {"pairs": {}}
    ok_all = True
    for arm, kv6cell in PAIRS:
        e6, d6 = load(K.KV6 / "results" / "pilot", kv6cell)
        e7, d7 = load(K.KV7 / "results" / "pilot", f"4b_{arm}_native_mps")
        diffs, first = 0, None
        n_dec = 0
        for key in sorted(e6):
            if key not in e7:
                diffs += 1
                first = first or {"episode": key, "what": "missing in KV7"}
                continue
            for k in EP_KEYS:
                if e6[key].get(k) != e7[key].get(k):
                    diffs += 1
                    first = first or {"episode": key, "what": f"episode field {k}", "kv6": e6[key].get(k), "kv7": e7[key].get(k)}
            for k in e6[key]["counts"]:
                if e6[key]["counts"][k] != e7[key]["counts"].get(k):
                    diffs += 1
                    first = first or {"episode": key, "what": f"count {k}"}
            a, b = d6.get(key, []), d7.get(key, [])
            if len(a) != len(b):
                diffs += 1
                first = first or {"episode": key, "what": f"decisions {len(a)} vs {len(b)}"}
            for x, y in zip(a, b):
                n_dec += 1
                bad = [k for k in x if k not in SKIP_DEC and x[k] != y.get(k)]
                if bad:
                    diffs += 1
                    first = first or {"episode": key, "step": x["step"], "fields": bad,
                                      "kv6": {k: x[k] for k in bad}, "kv7": {k: y.get(k) for k in bad}}
        out["pairs"][arm] = {"kv6_cell": kv6cell, "episodes": len(e6), "decisions_compared": n_dec,
                             "differences": diffs, "first_difference": first,
                             "kv6_sha256": K.sha(K.KV6 / "results" / "pilot" / f"{kv6cell}.decisions.jsonl.gz")}
        ok_all &= diffs == 0
    out["PASS"] = ok_all
    gd = K.KV7 / "results" / "gates"
    gd.mkdir(parents=True, exist_ok=True)
    (gd / "g1.json").write_text(json.dumps(out, indent=1, default=str))
    lines = [f"G1 {'PASS' if ok_all else 'FAIL'}"] + [
        f"   {a}: {v['episodes']} episodes, {v['decisions_compared']} decisions, {v['differences']} differences; "
        f"first: {json.dumps(v['first_difference'], default=str)[:600]}" for a, v in out["pairs"].items()]
    (gd / "g1.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
