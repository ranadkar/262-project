"""KV4 gate checks (REQUEST §6). Writes results/gates_kv4.json.

    python scripts/gates_kv4.py g2 --cells results/cells/g2_4b_STABLE.jsonl
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from common import KV2_RESULTS, RESULTS

GATES = RESULTS / "gates_kv4.json"


def compare_g2(new: list[dict], ref: list[dict]) -> dict:
    """G2: every decision text, prompt length and outcome equal KV2's STABLE episode."""
    refs = {(r["domain"], r["key"]): r for r in ref}
    diffs = []
    for r in new:
        k = (r["domain"], r["key"])
        if k not in refs:
            diffs.append({"key": k, "what": "no KV2 reference"})
            continue
        a, b = r["decisions"], refs[k]["decisions"]
        if r.get("ok") != refs[k].get("ok"):
            diffs.append({"key": k, "what": "outcome", "new": r.get("ok"), "kv2": refs[k].get("ok")})
        if len(a) != len(b):
            diffs.append({"key": k, "what": "n_decisions", "new": len(a), "kv2": len(b)})
        for i, (x, y) in enumerate(zip(a, b)):
            if x["text"] != y["text"] or x["n_prompt"] != y["n_prompt"]:
                diffs.append({"key": k, "i": i, "what": "decision", "new": x["text"][:200], "kv2": y["text"][:200],
                              "n_prompt": [x["n_prompt"], y["n_prompt"]]})
    return {"pass": not diffs and bool(new), "episodes": len(new), "diffs": diffs}


MARGIN_TIE = 0.01


def first_divergence(a: list[int], b: list[int]) -> int | None:
    for j, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return j
    return None if len(a) == len(b) else min(len(a), len(b))


def compare_g3(rows: list[dict], margins: dict) -> dict:
    """G3: the CUDA engine's greedy output equals the Mac's on every KV2 Phase A decision,
    except where the Mac's top-2 logit margin at the first divergent token is < 0.01; and
    prefix reuse reproduces full prefill on the GPU everywhere."""
    bad, ties = [], []
    for r in rows:
        k = (r["domain"], r["key"], r["i"])
        if not r["reuse_match"]:
            bad.append({"key": k, "what": "prefix reuse != full prefill"})
        if r["div"] is not None:
            m = margins.get(k)
            if m is None or m >= MARGIN_TIE:
                bad.append({"key": k, "what": "divergence", "token": r["div"], "mac_margin": m})
            else:
                ties.append({"key": k, "token": r["div"], "mac_margin": m})
    return {"pass": not bad and bool(rows), "decisions": len(rows), "near_ties": ties, "failures": bad}


def _save(name, result):
    g = json.loads(GATES.read_text()) if GATES.exists() else {}
    g[name] = result
    GATES.write_text(json.dumps(g, indent=1))
    print(name, "PASS" if result["pass"] else "FAIL", json.dumps(result)[:600])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gate", choices=["g2", "g3"])
    ap.add_argument("--cells", help="g2: KV4 STABLE cell file")
    ap.add_argument("--rows", default=str(RESULTS / "g3_cuda.jsonl"), help="g3: GPU replay rows")
    ap.add_argument("--margins", default=str(RESULTS / "g3_margins_mps.json"), help="g3: Mac margins")
    args = ap.parse_args()
    if args.gate == "g2":
        new = [json.loads(line) for line in open(args.cells)]
        ref = [json.loads(line) for line in open(KV2_RESULTS / "phaseC_STABLE.jsonl")]
        _save("G2", compare_g2(new, ref))
    else:
        rows = [json.loads(line) for line in open(args.rows)]
        m = json.loads(open(args.margins).read()) if Path(args.margins).exists() else []
        _save("G3", compare_g3(rows, {(x["domain"], x["key"], x["i"]): x["margin"] for x in m}))


if __name__ == "__main__":
    main()
