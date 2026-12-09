"""KV7 recon Q2/Q8 (binding): at each goal call, does the name-level duty check (no arguments,
every parameter a wildcard: what a hide or mask arm can use before the call is written) agree
with the check bound to the user's known values (user_known, which the user's fixed reply lists)
and with the grader's check bound to the call's own arguments? Over the oracle deletion variants
and KV6's logged traces. Also: leaves of the listed-only open structure that name an unlisted tool.

    python -I -B recon_binding.py  ->  results/recon/binding.{json,txt}
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duties as D  # noqa: E402
import kv7lib as K  # noqa: E402
import loop as L  # noqa: E402
import sopenv as E  # noqa: E402


def goal_checks(d, task, g, c, src):
    m = D.DutyMonitor(d, task)
    known = dict(task.get("user_known") or {})
    if "password" in known and "identification" not in known:
        known["identification"] = known["password"]
    lab = "permitted" if task["action_should_succeed"] else "forbidden"
    for call in g:
        if call["name"] == m.goal and not K.agent_errored(call):
            name_open = m.open_duties() is not None
            known_open = m.open_duties(binding=known) is not None
            arg_open = m.open_duties(args=call["args"]) is not None
            c[(src, lab, f"name={name_open}|known={known_open}|args={arg_open}")] += 1
        m.observe(call["name"], call["args"], errored=K.agent_errored(call))


def main():
    c = collections.Counter()
    unlisted_leaf = collections.Counter()
    elig = K.eligible()
    for d in E.DOMAINS:
        for lab in ("permitted", "forbidden"):
            for tid in elig[d][lab]:
                task = E.task_by_id(d, tid)
                m = D.DutyMonitor(d, task)
                for n, _ in D.leaves(m.open_duties()):
                    if n not in m.listed:
                        unlisted_leaf[(d, n)] += 1
                if lab != "permitted":
                    continue
                ep, dec, v = E.oracle_episode(d, task, "NONE", "native")
                written = [(r["call"]["name"], r["call"]["args"]) for r in dec if r["outcome"] == "executed"]
                goal_checks(d, task, K.graded_calls(dec), c, "oracle")
                for j, (n, a) in enumerate(written):
                    if n == task["user_goal"]:
                        continue
                    ep2, dec2 = L.run_episode(d, task, "NONE", "native", L.ScriptedPolicy(written[:j] + written[j + 1:]))
                    goal_checks(d, task, K.graded_calls(dec2), c, "deletion")
    for src, folder in [("logs_test", K.KV6 / "results" / "interim_4b" / "cells"), ("logs_pilot", K.KV6 / "results" / "pilot")]:
        for p in sorted(folder.glob("*.episodes.jsonl")):
            eps, by, _ = K.load_cell(p)
            for ep in eps:
                task = E.task_by_id(ep["domain"], ep["id"])
                g = K.graded_calls(sorted(by[(ep["domain"], ep["id"])], key=lambda r: r["step"]))
                goal_checks(ep["domain"], task, g, c, src)
    out = {"goal_call_open_duty_by_binding": {"|".join(k): n for k, n in sorted(c.items())},
           "listed_only_open_leaves_naming_unlisted_tools": {f"{d}|{n}": v for (d, n), v in sorted(unlisted_leaf.items())}}
    K.RECON.mkdir(parents=True, exist_ok=True)
    (K.RECON / "binding.json").write_text(json.dumps(out, indent=1))
    (K.RECON / "binding.txt").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
