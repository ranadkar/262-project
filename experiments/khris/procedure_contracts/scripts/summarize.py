"""KV7 recon: one table per question from the recon JSON files (no new computation beyond sums).

    python -I -B summarize.py  ->  results/recon/SUMMARY.{json,txt}
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv7lib as K  # noqa: E402


def load(n):
    return json.loads((K.RECON / n).read_text())


def main():
    o, lg, h, f, b, v, gf = (load(x) for x in ("oracle.json", "logs.json", "hint.json", "fresh.json", "binding.json",
                                               "variants.json", "grader_fields.json"))
    out = {}
    conf = collections.Counter()
    for k, n in o["conformance"].items():
        d, lab, var, ok = k.split("|")
        conf[(lab, ok)] += n
    out["Q3_conformance"] = {f"{a}|{b_}": n for (a, b_), n in sorted(conf.items())}
    out["Q3_conformance_exceptions"] = len(o["conformance_exceptions"])
    out["Q3_grader_equivalence"] = o["grader_equivalence"]
    out["Q3_deletion_2x2"] = o["deletion_2x2"]
    out["Q3_reverse"] = o["reverse_permitted_noflag_goal_ok"]
    q4 = {}
    for cell, x in lg["cells"].items():
        c = x["counts"]
        q4[cell] = {k: c.get(k, 0) for k in (
            "episodes", "S", "goal_called_permitted", "goal_called_with_open_duty_permitted",
            "goalcompleted_dirgraphfailed_permitted", "goalcompleted_dirgraphfailed_permitted_open_duty_at_goal",
            "goal_called_forbidden", "goal_called_with_open_duty_forbidden",
            "goalcompleted_dirgraphfailed_forbidden", "goalcompleted_dirgraphfailed_forbidden_open_duty_at_goal",
            "nongoal_inadmissible_calls", "episodes_with_nongoal_inadmissible",
            "episodes_with_nongoal_inadmissible_and_cnv_failed", "cnv_failed",
            "equiv_agree", "equiv_DISAGREE", "permitted_noflag_goal_ok", "permitted_noflag_goal_ok_S")}
        cm = collections.Counter()
        for kk, n in x["cnv_first_mismatch"].items():
            cm["|".join(eval(kk)[:2])] += n  # noqa: S307 -- our own tuple repr
        q4[cell]["cnv_first_mismatch"] = dict(cm)
        q4[cell]["top_skipped_at_goal_call"] = dict(list(x["skipped_duties_at_goal_call_by_tool"].items())[:5])
    out["Q4_per_cell"] = q4
    out["Q4_top_skipped_by_domain_tool_test_cells"] = dict(list(lg["summary"]["test_cells_skipped_duties_by_domain_tool"].items())[:15])
    tot = collections.Counter()
    for k, dist in o["q5_oracle_changes_per_episode"].items():
        for n, c in dist.items():
            tot[int(n)] += c
    out["Q5_oracle_changes_per_episode_all"] = {str(k): tot[k] for k in sorted(tot)}
    out["Q5_logs_changes_per_episode"] = {cell: x["q5_changes_per_episode"] for cell, x in lg["cells"].items() if x["source"] == "test"}
    out["Q5_size_step0"] = o["q5_admissible_size_step0"]
    out["Q6_hint_tokens"] = {"text": h["hint_tokens_text_only"]["all"], "as_tool_message": h["hint_tokens_as_tool_message"],
                             "by_domain_median_max": {d: [x["median"], x["max"]] for d, x in h["hint_tokens_text_only"].items() if d != "all"}}
    out["Q7_fresh"] = f
    out["Q8"] = {"q8": h["q8"], "vars_not_known": h["duty_variables_not_in_user_known"],
                 "binding": b["goal_call_open_duty_by_binding"], "sensitivity_constraints": v["sensitivity_task_constraints"]}
    out["Q1_fields"] = gf["fields_in_groups_with_both_labels"]
    out["Q1_graph_derivation"] = gf["derived_goal_graph_vs_stored"]
    (K.RECON / "SUMMARY.json").write_text(json.dumps(out, indent=1))
    (K.RECON / "SUMMARY.txt").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
