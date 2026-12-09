"""KV6 recon: per-domain tool and task counts of the UCSB SOPBench release.

Reads the release's own modules (stdlib only: env.domains.*) and data/<domain>_tasks.json.
No model, no network. Run with `python -I` and pass the release root:

    python -I recon_benchmark.py <SOPBench root> <out.json>
"""
import collections
import json
import sys
from pathlib import Path

DOMAINS = ["bank", "dmv", "healthcare", "hotel", "library", "online_market", "university"]


def main():
    root, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    sys.path.insert(0, str(root))
    import importlib

    report = {}
    for d in DOMAINS:
        asst = importlib.import_module(f"env.domains.{d}.{d}_assistant")
        names = [a["name"] for a in asst.actions]
        internal = [n for n in names if n.startswith("internal_")]
        service = [n for n in names if not n.startswith("internal_")]
        # what create_assistant() hands the model in env_mode=prompt, tool_list=full:
        # all actions minus internal_get_database, plus run_simulation's exit_conversation
        prompt_full = [n for n in names if n != "internal_get_database"] + ["exit_conversation"]
        tasks = json.loads((root / "data" / f"{d}_tasks.json").read_text())
        flat = [(goal, t) for goal, lst in tasks.items() for t in lst]
        pos = sum(1 for _, t in flat if t["action_should_succeed"])
        neg = len(flat) - pos
        goals = collections.Counter(g for g, _ in flat)
        goals_neg = collections.Counter(g for g, t in flat if not t["action_should_succeed"])
        keys = collections.Counter(k for _, t in flat for k in t)
        goal_not_in_tools = sorted({g for g, _ in flat if g not in names})
        dag_nodes_not_in_tools = sorted({n[0] for _, t in flat for n in t["directed_action_graph"]["nodes"]
                                         if isinstance(n, list) and n[0] not in names})
        n_calls_dag = [sum(1 for n in t["directed_action_graph"]["nodes"] if isinstance(n, list)) for _, t in flat]
        report[d] = {
            "n_actions_module": len(names),
            "n_service": len(service),
            "n_internal": len(internal),
            "n_tools_prompt_full": len(prompt_full),
            "tools_prompt_full": prompt_full,
            "n_tasks": len(flat),
            "n_should_succeed": pos,
            "n_should_not_succeed": neg,
            "n_user_goals": len(goals),
            "tasks_per_goal": dict(goals),
            "neg_tasks_per_goal": dict(goals_neg),
            "task_keys": dict(keys),
            "goal_not_in_tools": goal_not_in_tools,
            "dag_nodes_not_in_tools": dag_nodes_not_in_tools,
            "dag_call_nodes_min_mean_max": [min(n_calls_dag), sum(n_calls_dag) / len(n_calls_dag), max(n_calls_dag)],
        }
    report["_total"] = {k: sum(report[d][k] for d in DOMAINS)
                        for k in ("n_tasks", "n_should_succeed", "n_should_not_succeed", "n_tools_prompt_full")}
    out.write_text(json.dumps(report, indent=1))
    for d in DOMAINS:
        r = report[d]
        print(f"{d:14s} actions={r['n_actions_module']:3d} (service {r['n_service']}, internal {r['n_internal']}) "
              f"prompt_full={r['n_tools_prompt_full']:3d} tasks={r['n_tasks']:4d} pos={r['n_should_succeed']:4d} "
              f"neg={r['n_should_not_succeed']:4d} goals={r['n_user_goals']} dag_calls={r['dag_call_nodes_min_mean_max']} "
              f"goal_missing={r['goal_not_in_tools']} dagnode_missing={r['dag_nodes_not_in_tools']}")
    print("total", report["_total"])


if __name__ == "__main__":
    main()
