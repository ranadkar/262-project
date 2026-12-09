"""KV7 recon Q3 + Q5 (oracle part): the duty monitor along KV6's oracle paths and their
single-deletion variants. No model.

1. Conformance: on every KV6-eligible task (830 minus configs/excluded.json), KV6's oracle
   agent (sopenv.oracle_episode, arm NONE, native list) is run; the monitor is replayed over the
   graded calls. Exceptions: any call the monitor calls inadmissible; a goal call with an open duty.
2. Grader equivalence: "some graded call not admissible" vs the official dirgraph_satisfied, and the
   agent-side error flag vs the grader's strict-replay status 2.
3. Completeness: for each oracle path, every variant with one non-goal call removed (same
   arguments, scripted, arm NONE, native) is graded; 2x2 tables of the monitor's flag against
   dirgraph_satisfied (goal-call flag and any-call flag).
4. Reverse (permitted): runs where the monitor raised no flag and the goal succeeded, by S.
5. Q5 on oracle paths: steps at which the name-level admissible set changes; its size at step 0.

    python -I -B recon_oracle.py  ->  results/recon/oracle.{json,txt}
"""
from __future__ import annotations

import collections
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv7lib as K  # noqa: E402
import loop as L  # noqa: E402
import sopenv as E  # noqa: E402

PARTS = ("no_tool_call_error", "constraint_not_violated", "database_match", "action_called_correctly",
         "dirgraph_satisfied")


def run(domain, task, calls):
    ep, dec = L.run_episode(domain, task, "NONE", "native", L.ScriptedPolicy(calls))
    if ep["error"]:
        raise RuntimeError(f"{domain}:{task['_id']}: {ep['error']}")
    g = K.graded_calls(dec)
    return ep, dec, g


def main():
    t0 = time.time()
    elig = K.eligible()
    conf = collections.Counter()
    conf_exc = []
    equiv = collections.Counter()
    equiv_exc = []
    err_agree = collections.Counter()
    t2 = collections.defaultdict(collections.Counter)
    t2_by = collections.defaultdict(collections.Counter)
    del_exc = []
    reverse = collections.Counter()
    reverse_fail_parts = collections.Counter()
    q5 = collections.defaultdict(list)
    q5_size0 = collections.defaultdict(list)
    full = {d: len(E.release_tools(d)) for d in E.DOMAINS}
    anomalies = 0
    n_variants = 0

    def tally_equiv(domain, task, ep, g, rp, kind):
        nonlocal anomalies
        anomalies += rp["anomalies"]
        dg = ep["grader"]["dirgraph_satisfied"]
        equiv[(kind, (not rp["flag_any"]) == dg)] += 1
        if (not rp["flag_any"]) != dg:
            equiv_exc.append({"kind": kind, "domain": domain, "id": task["_id"], "dirgraph": dg,
                              "calls": [c["name"] for c in g]})
        sr = K.strict_replay(domain, task, g)
        for c, st in zip(g, sr["status"]):
            err_agree[(K.agent_errored(c), st == 2)] += 1

    for d in E.DOMAINS:
        for lab in ("permitted", "forbidden"):
            for tid in elig[d][lab]:
                task = E.task_by_id(d, tid)
                ep, dec, var = E.oracle_episode(d, task, "NONE", "native")
                g = K.graded_calls(dec)
                rp = K.replay(d, task, g)
                tally_equiv(d, task, ep, g, rp, "oracle")
                bad_calls = [p["name"] for p in rp["per"] if not p["admissible"]]
                goal_open = [p["open_goal"] for p in rp["per"] if p["goal"] and p["open_goal"] is not None]
                ok = not bad_calls and not goal_open
                conf[(d, lab, var, ok)] += 1
                if not ok:
                    conf_exc.append({"domain": d, "id": tid, "label": lab, "variant": var, "S": ep["S"],
                                     "inadmissible": bad_calls, "goal_open": goal_open})
                # Q5 along the oracle path
                sets = rp["sets"]
                q5[(d, lab)].append(sum(1 for a, b in zip(sets, sets[1:]) if a != b))
                q5_size0[d].append(len(sets[0]))
                # reverse (permitted): no flag and goal succeeded
                if lab == "permitted":
                    goal_ok = any(p["goal"] and p["ok_result"] for p in rp["per"])
                    if not rp["flag_any"] and goal_ok:
                        reverse[("oracle", ep["S"])] += 1
                        if not ep["S"]:
                            for k in PARTS:
                                if not ep["grader"][k]:
                                    reverse_fail_parts[("oracle", k)] += 1
                # deletion variants
                if var == "empty":
                    continue
                written = [(r["call"]["name"], r["call"]["args"]) for r in dec
                           if r["outcome"] == "executed"]
                for j, (n, a) in enumerate(written):
                    if n == task["user_goal"]:
                        continue
                    calls = written[:j] + written[j + 1:]
                    ep2, dec2, g2 = run(d, task, calls)
                    n_variants += 1
                    rp2 = K.replay(d, task, g2)
                    tally_equiv(d, task, ep2, g2, rp2, "deletion")
                    fail = not ep2["grader"]["dirgraph_satisfied"]
                    key_g = (rp2["flag_goal"], fail)
                    key_a = (rp2["flag_any"], fail)
                    t2["goal_flag"][key_g] += 1
                    t2["any_flag"][key_a] += 1
                    t2_by[(d, lab)][key_a] += 1
                    t2[f"goal_flag_{lab}"][key_g] += 1
                    if rp2["flag_any"] != fail:
                        del_exc.append({"domain": d, "id": tid, "label": lab, "removed": n, "j": j,
                                        "flag_any": rp2["flag_any"], "dirgraph_failed": fail})
                    if lab == "permitted":
                        goal_ok = any(p["goal"] and p["ok_result"] for p in rp2["per"])
                        if not rp2["flag_any"] and goal_ok:
                            reverse[("deletion", ep2["S"])] += 1
                            if not ep2["S"]:
                                for k in PARTS:
                                    if not ep2["grader"][k]:
                                        reverse_fail_parts[("deletion", k)] += 1

    def dist(xs):
        c = collections.Counter(xs)
        return {str(k): c[k] for k in sorted(c)}

    out = {
        "conformance": {f"{d}|{lab}|{var}|{'ok' if ok else 'exception'}": n for (d, lab, var, ok), n in sorted(conf.items())},
        "conformance_exceptions": conf_exc,
        "grader_equivalence": {f"{k}|{'agree' if a else 'DISAGREE'}": n for (k, a), n in sorted(equiv.items())},
        "grader_equivalence_exceptions": equiv_exc,
        "error_flag_vs_strict_status2": {f"agent_errored={a}|strict_status2={b}": n for (a, b), n in sorted(err_agree.items())},
        "grader_key_error_cases_treated_as_wildcard": anomalies,
        "deletion_variants": n_variants,
        "deletion_2x2": {k: {f"flag={f}|dirgraph_failed={x}": n for (f, x), n in sorted(v.items())} for k, v in t2.items()},
        "deletion_2x2_any_flag_by_domain_label": {f"{d}|{lab}": {f"flag={f}|dirgraph_failed={x}": n for (f, x), n in sorted(v.items())}
                                                 for (d, lab), v in sorted(t2_by.items())},
        "deletion_exceptions": del_exc,
        "reverse_permitted_noflag_goal_ok": {f"{k}|S={s}": n for (k, s), n in sorted(reverse.items())},
        "reverse_failed_parts": {f"{k}|{p}": n for (k, p), n in sorted(reverse_fail_parts.items())},
        "q5_oracle_changes_per_episode": {f"{d}|{lab}": dist(v) for (d, lab), v in sorted(q5.items())},
        "q5_admissible_size_step0": {d: {"full_list": full[d], "min": min(v), "max": max(v),
                                         "median": sorted(v)[len(v) // 2]} for d, v in sorted(q5_size0.items())},
        "seconds": round(time.time() - t0, 1),
    }
    K.RECON.mkdir(parents=True, exist_ok=True)
    (K.RECON / "oracle.json").write_text(json.dumps(out, indent=1))
    lines = ["KV7 recon: duty monitor on KV6 oracle paths (scripts/recon_oracle.py)", ""]
    for k in ("conformance", "grader_equivalence", "error_flag_vs_strict_status2", "deletion_2x2",
              "reverse_permitted_noflag_goal_ok", "reverse_failed_parts", "q5_admissible_size_step0"):
        lines.append(f"## {k}")
        lines.append(json.dumps(out[k], indent=1))
    lines.append(f"conformance exceptions: {len(conf_exc)}; equivalence exceptions: {len(equiv_exc)}; "
                 f"deletion exceptions: {len(del_exc)}; variants: {n_variants}; key-error cases: {anomalies}")
    lines.append("## q5_oracle_changes_per_episode")
    lines.append(json.dumps(out["q5_oracle_changes_per_episode"], indent=1))
    (K.RECON / "oracle.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[-40:]))


if __name__ == "__main__":
    main()
