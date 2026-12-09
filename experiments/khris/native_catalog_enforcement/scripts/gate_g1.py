"""Gate G1 (REQUEST §3.6): grader identity.

Our grading call (sopenv.release_func_calls + sopenv.grade) is fed the release's own saved
trajectories (first interaction of each record) for released models on all seven domains and
must reproduce the release's stored per-task success flag. Pass = 0 differences for the primary
model (gpt-4.1, fc, full tool list, the release's current code path); a second model
(qwen3.5-4b, fc) is checked the same way as a cross-check.

    python -I -B scripts/gate_g1.py  ->  results/gates/g1.json, g1.txt
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
import warnings  # noqa: E402

warnings.simplefilter("ignore")
import sopenv as E  # noqa: E402

MODELS = {"gpt-4.1": "ast_gpt-4.1-mode_fc-dep_full-fmt_structured-tool_full-shuffle_False.json",
          "qwen3.5-4b": "ast_qwen3.5-4b-mode_fc-dep_full-fmt_structured-tool_full-shuffle_False.json"}
PRIMARY = "gpt-4.1"


def main():
    out, lines = {}, []
    for m, fn in MODELS.items():
        res = {"n": 0, "diff": [], "errors": [], "per_domain": {}}
        for d in E.DOMAINS:
            recs = json.loads((P.SOPBENCH / "output" / d / fn).read_text())
            nd = sameS = 0
            for k, r in enumerate(recs):
                inter = r["interactions"][0]
                try:
                    ev = E.grade(r["domain"], r["task"], E.release_func_calls(inter["interaction"]),
                                 inter["database"], log_msgs=inter["interaction"])
                except Exception as e:  # noqa: BLE001
                    res["errors"].append([d, k, f"{type(e).__name__}: {e}"])
                    continue
                stored = r["evaluations"][0]["success"]
                nd += 1
                sameS += int(ev["success"] == stored)
                if ev["success"] != stored:
                    res["diff"].append([d, k, stored, ev["success"]])
            res["per_domain"][d] = {"n": nd, "same": sameS}
            res["n"] += nd
        out[m] = res
        lines.append(f"{m:12s} records={res['n']} differences={len(res['diff'])} errors={len(res['errors'])} "
                     + " ".join(f"{d}:{v['same']}/{v['n']}" for d, v in res["per_domain"].items()))
    ok = not out[PRIMARY]["diff"] and not out[PRIMARY]["errors"]
    out["PASS"] = ok
    lines.append(f"G1 {'PASS' if ok else 'FAIL'} (primary {PRIMARY}: 0 differences required)")
    (P.KV6 / "results" / "gates" / "g1.json").write_text(json.dumps(out, indent=1))
    (P.KV6 / "results" / "gates" / "g1.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
