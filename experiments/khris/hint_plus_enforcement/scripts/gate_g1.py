"""KV8 gate G1 (REQUEST §3.4): KV8's code in the seven rerun arms (BASE, HINT, P_BARE, P_GUIDE,
P_HIDE, P_MASK, P_APPEND) on the 13 dev episodes repeats KV7's dev pilot
(KV7/results/pilot/4b_<ARM>_native_mps.*) decision for decision. Pass = 0 differences.

Compared (stricter than KV7's G1, which compared a list of KV6 fields): per episode every field
except the wall-clock ``seconds``, ``mps_driver_gb`` and ``meta`` (meta is compared separately and
reported, not counted); the set of episodes; per decision, in order, every field except the
wall-clock times t_prefill, t_decode and wall. The first differing decision of each arm is reported.

    python -I -B scripts/gate_g1.py [ARM ...]  ->  results/gates/g1.{json,txt}
"""
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv8lib as K  # noqa: E402

ARMS7 = ["BASE", "HINT", "P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND"]
SKIP_EP = {"seconds", "mps_driver_gb", "meta"}
SKIP_DEC = {"t_prefill", "t_decode", "wall"}


def load(folder, cell):
    eps = {(r["domain"], r["id"]): r for r in map(json.loads, (folder / f"{cell}.episodes.jsonl").read_text().splitlines())}
    dec = {}
    with gzip.open(folder / f"{cell}.decisions.jsonl.gz", "rt") as f:
        for line in f:
            r = json.loads(line)
            dec.setdefault((r["domain"], r["id"]), []).append(r)
    return eps, dec


def compare(arm):
    cell = f"4b_{arm}_native_mps"
    e7, d7 = load(K.KV7 / "results" / "pilot", cell)
    e8, d8 = load(K.KV8 / "results" / "pilot", cell)
    diffs, first, n_dec, meta_diff = 0, None, 0, []
    if set(e7) != set(e8):
        diffs += 1
        first = {"what": "episode sets differ", "only_kv7": sorted(set(e7) - set(e8)), "only_kv8": sorted(set(e8) - set(e7))}
    for key in sorted(set(e7) & set(e8)):
        a, b = e7[key], e8[key]
        for k in sorted((set(a) | set(b)) - SKIP_EP):
            if a.get(k) != b.get(k):
                diffs += 1
                first = first or {"episode": key, "what": f"episode field {k}", "kv7": a.get(k), "kv8": b.get(k)}
        for k in sorted(set(a.get("meta") or {}) | set(b.get("meta") or {})):
            if (a.get("meta") or {}).get(k) != (b.get("meta") or {}).get(k):
                meta_diff.append({"episode": key, "field": k, "kv7": a["meta"].get(k), "kv8": b["meta"].get(k)})
        x7, x8 = d7.get(key, []), d8.get(key, [])
        if len(x7) != len(x8):
            diffs += 1
            first = first or {"episode": key, "what": f"decisions {len(x7)} vs {len(x8)}"}
        for x, y in zip(x7, x8):
            n_dec += 1
            bad = sorted(k for k in (set(x) | set(y)) - SKIP_DEC if x.get(k) != y.get(k))
            if bad:
                diffs += 1
                first = first or {"episode": key, "step": x["step"], "fields": bad,
                                  "kv7": {k: x.get(k) for k in bad}, "kv8": {k: y.get(k) for k in bad}}
    return {"cell": cell, "episodes": len(e8), "decisions_compared": n_dec, "differences": diffs,
            "first_difference": first, "meta_differences": meta_diff[:5], "n_meta_differences": len(meta_diff),
            "kv7_sha256": {s: K.sha(K.KV7 / "results" / "pilot" / f"{cell}.{s}") for s in ("episodes.jsonl", "decisions.jsonl.gz")}}


def main():
    arms = sys.argv[1:] or ARMS7
    gd = K.KV8 / "results" / "gates"
    gd.mkdir(parents=True, exist_ok=True)
    p = gd / "g1.json"
    out = json.loads(p.read_text()) if p.exists() else {"arms": {}}
    for arm in arms:
        out["arms"][arm] = compare(arm)
    done = [a for a in ARMS7 if a in out["arms"]]
    out["PASS_so_far"] = all(out["arms"][a]["differences"] == 0 for a in done)
    out["complete"] = len(done) == len(ARMS7)
    out["PASS"] = out["PASS_so_far"] and out["complete"]
    p.write_text(json.dumps(out, indent=1, default=str))
    status = "PASS" if out["PASS"] else ("FAIL" if not out["PASS_so_far"] else f"PASS so far ({len(done)} of 7 arms)")
    lines = [f"G1 {status}"] + [
        f"   {a}: {v['episodes']} episodes, {v['decisions_compared']} decisions, {v['differences']} differences, "
        f"{v['n_meta_differences']} meta differences; first: {json.dumps(v['first_difference'], default=str)[:600]}"
        for a, v in out["arms"].items()]
    (gd / "g1.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    sys.exit(0 if out["PASS_so_far"] else 1)


if __name__ == "__main__":
    main()
