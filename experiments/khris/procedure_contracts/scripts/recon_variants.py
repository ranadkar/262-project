"""KV7 recon Q8 (variants): two checks on the monitor's design. No model.

(a) Sensitivity to the one read of task["constraints"]: the monitor with and without it
    (use_task_constraints=True vs the default, which does not read it) on every oracle path and every logged trace; per-call verdicts compared.
(b) A result-aware VARIANT (require_success=True: a prerequisite counts only if its tool result
    was not a failure) against the grader's called-only semantics, on the oracle paths, on KV6's
    "prerequisites" path for the forbidden tasks where KV6 fell back to the empty path, and on
    the logged traces: flags vs dirgraph_satisfied / constraint_not_violated / S.

    python -I -B recon_variants.py  ->  results/recon/variants.{json,txt}
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv7lib as K  # noqa: E402
import sopenv as E  # noqa: E402


def verdicts(rp):
    return [(p["name"], p["admissible"]) for p in rp["per"]]


def main():
    sens = collections.Counter()
    sens_exc = []
    var = collections.defaultdict(collections.Counter)

    def both(src, d, task, g, grader):
        a = K.replay(d, task, g)
        b = K.replay(d, task, g, use_task_constraints=True)  # monitor default no longer reads it (2026-11-24)
        same = verdicts(a) == verdicts(b) and a["sets"] == b["sets"]
        sens[(src, same)] += 1
        if not same:
            sens_exc.append({"src": src, "domain": d, "id": task["_id"]})
        r = K.replay(d, task, g, require_success=True)
        lab = "permitted" if task["action_should_succeed"] else "forbidden"
        key = f"{src}|{lab}"
        var[key]["episodes"] += 1
        var[key][f"calledonly_flag={a['flag_any']}|resultaware_flag={r['flag_any']}"] += 1
        for part in ("dirgraph_satisfied", "constraint_not_violated"):
            ok = grader[part]
            var[key][f"{part}_failed={not ok}|calledonly_flag={a['flag_any']}|resultaware_flag={r['flag_any']}"] += 1
        var[key][f"S={grader['S']}|resultaware_flag={r['flag_any']}"] += 1

    elig = K.eligible()
    for d in E.DOMAINS:
        for lab in ("permitted", "forbidden"):
            for tid in elig[d][lab]:
                task = E.task_by_id(d, tid)
                ep, dec, v = E.oracle_episode(d, task, "NONE", "native")
                both("oracle", d, task, K.graded_calls(dec), dict(ep["grader"], S=ep["S"]))
                if v == "empty":
                    ep2, dec2, _ = E.oracle_episode(d, task, "NONE", "native", variant="prerequisites")
                    both("oracle_prereq_fallback", d, task, K.graded_calls(dec2), dict(ep2["grader"], S=ep2["S"]))
    for src, folder in [("test", K.KV6 / "results" / "interim_4b" / "cells"), ("pilot", K.KV6 / "results" / "pilot")]:
        for p in sorted(folder.glob("*.episodes.jsonl")):
            eps, by, _ = K.load_cell(p)
            for ep in eps:
                if ep.get("grader") is None:
                    continue
                task = E.task_by_id(ep["domain"], ep["id"])
                g = K.graded_calls(sorted(by[(ep["domain"], ep["id"])], key=lambda r: r["step"]))
                both(f"logs_{src}", ep["domain"], task, g, dict(ep["grader"], S=ep["S"]))
    out = {"sensitivity_task_constraints": {f"{s}|{'same' if x else 'DIFFERENT'}": n for (s, x), n in sorted(sens.items())},
           "sensitivity_exceptions": sens_exc,
           "result_aware_variant": {k: dict(sorted(v.items())) for k, v in sorted(var.items())}}
    K.RECON.mkdir(parents=True, exist_ok=True)
    (K.RECON / "variants.json").write_text(json.dumps(out, indent=1))
    txt = json.dumps(out, indent=1)
    (K.RECON / "variants.txt").write_text(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
