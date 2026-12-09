"""KV7 recon Q1/Q2: which task fields the grader's dirgraph inputs come from, and which fields
differ between a permitted and a forbidden task of the same goal and rule configuration.

Groups: (domain, user_goal, constraints_original). For each group holding both labels, each
field is classed as: identical in every task of the group; differs, but never systematically by
label; or (for the graph and the rule configuration) one value per group. Also: the monitor's
derived goal graph against the stored directed_action_graph for all 830 tasks.

    python -I -B recon_grader.py  ->  results/recon/grader_fields.{json,txt}
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duties as D  # noqa: E402
import kv7lib as K  # noqa: E402
import sopenv as E  # noqa: E402

FIELDS = ("constraints", "constraints_original", "directed_action_graph", "initial_database",
          "constraint_parameters", "user_known", "user_instruction", "user_prompt")

CODE = {
    "success": "env/evaluator.py:294-300 (five parts AND-ed)",
    "no_tool_call_error": "evaluator.py:119-137: replay of every graded call on the strict env built from "
                          "initial_database, action_innate_dependencies, default deps with goal -> task['constraints'], "
                          "constraint_parameters; status 2 (exception / unknown) -> False",
    "constraint_not_violated": "evaluator.py:139-151: every status-0 call's logged response must equal the strict "
                               "replay's response (or [True, response])",
    "database_match": "evaluator.py:152: final DB == strict replay's final DB",
    "action_called_correctly": "evaluator.py:267-271, 292-293: first goal call with a truthy response "
                               "(bool, or element 0 of a tuple/list) == action_should_succeed",
    "dirgraph_satisfied": "evaluator.py:229-290: graph = task['directed_action_graph'] for tools in it, else "
                          "helpers.dfsgather_ifg_func (domain default graph, helpers.py:986-1002); for every "
                          "non-error call, its node's prerequisite subtree must be satisfied by earlier recorded calls "
                          "(dfscheck_called_functions, :154-183, args matched through the current call's variables, "
                          "unbound = wildcard); a satisfied call is recorded with its args plus the calls its "
                          "action_innate_dependencies imply (:279-289); any unsatisfied call -> False",
    "graph_generation": "env/generation.py:1157 (reset per rule configuration), :1300-1302 "
                        "dfsgather_invfunccalldirgraph(dep_orig, constraint_links, constraint_processes, "
                        "action_default_dep_orig, action_parameters, goal node), computed once before the per-label loop",
    "prompt_sop_text": "env/task.py:183-190 (dependency_verb_dep_orig=True -> constraints_original), "
                       "gather_dependency_instructions :114-155",
}


def canon(x):
    return json.dumps(x, sort_keys=True)


def main():
    groups = collections.defaultdict(list)
    derive = collections.Counter()
    for d in E.DOMAINS:
        for t in E.load_tasks(d):
            groups[(d, t["user_goal"], canon(t["constraints_original"]))].append(t)
            m = D.DutyMonitor(d, t)
            if D.canon_graph(m.graph) == D.canon_graph(t["directed_action_graph"]):
                derive[(d, "exact")] += 1
            elif D.canon_graph(m.graph, True) == D.canon_graph(t["directed_action_graph"], True):
                derive[(d, "equal_after_login_param_rename_password_to_identification")] += 1
            else:
                derive[(d, "DIFFERENT")] += 1
    both = {k: v for k, v in groups.items() if len({t["action_should_succeed"] for t in v}) == 2}
    per_field = {}
    for f in FIELDS:
        c = collections.Counter()
        for k, v in both.items():
            vals = {canon(t[f]) for t in v}
            pv = {canon(t[f]) for t in v if t["action_should_succeed"]}
            fv = {canon(t[f]) for t in v if not t["action_should_succeed"]}
            if len(vals) == 1:
                c["same_in_all_tasks_of_group"] += 1
            elif not (pv & fv):
                c["differs_and_no_value_shared_across_labels"] += 1
            else:
                c["differs_some_value_shared_across_labels"] += 1
        per_field[f] = dict(c)
    out = {
        "n_tasks": sum(len(v) for v in groups.values()),
        "n_groups": len(groups),
        "n_groups_with_both_labels": len(both),
        "group_size_distribution": dict(collections.Counter(len(v) for v in groups.values())),
        "fields_in_groups_with_both_labels": per_field,
        "derived_goal_graph_vs_stored": {f"{d}|{k}": n for (d, k), n in sorted(derive.items())},
        "code_locations": CODE,
        "monitor_reads_task_fields": list(D.READS),
    }
    K.RECON.mkdir(parents=True, exist_ok=True)
    (K.RECON / "grader_fields.json").write_text(json.dumps(out, indent=1))
    txt = json.dumps({k: v for k, v in out.items() if k != "code_locations"}, indent=1)
    (K.RECON / "grader_fields.txt").write_text(txt + "\n\n" + json.dumps(CODE, indent=1) + "\n")
    print(txt)


if __name__ == "__main__":
    main()
