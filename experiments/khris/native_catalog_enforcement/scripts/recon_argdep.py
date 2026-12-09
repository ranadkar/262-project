"""KV6 recon (task 3d, counts): which contract atoms depend on the arguments the model
writes, and how the contracts' verdict on the goal call relates to the task label.

For every task of every domain, with ContrAgent's own LiveEnforcer grounding
(benchmarks/SOPBench/contragent_eval/live/enforce.py, unmodified):
  * ground the goal call twice, with EMPTY model arguments and with the ORACLE arguments
    (the directed_action_graph's goal node, parameter -> user_known value); atoms whose
    value differs are "argument-derived" (e.g. bank state_dest_user_exists, amount_dollars);
  * at an empty trace, evaluate all contracts on the oracle goal call "as if it succeeded"
    and split the fired rules into soft (LiveEnforcer._is_soft: login / admin /
    "must precede") and hard (everything else, which LiveEnforcer latches).
A contract is argument-dependent if it reads a schema argument of its tool or an
argument-derived atom. The hard-verdict-at-start vs action_should_succeed table shows how
much of the label the contracts compute from task data before the model does anything.

    python -I -B recon_argdep.py  ->  results/recon/argdep.{json,txt}
"""
import collections
import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
warnings.simplefilter("ignore", UserWarning)

from live import env_loader  # noqa: E402
from live.enforce import LiveEnforcer  # noqa: E402


def oracle_args(task):
    node = task["directed_action_graph"]["nodes"][0]
    uk = task.get("user_known") or {}
    return {p: uk[k] for p, k in (node[1] or {}).items() if k in uk}


def main():
    inv = json.loads((P.RECON / "contracts_inventory.json").read_text())
    out, lines = {}, []
    for d in P.DOMAINS:
        schema = {a["name"]: set((a.get("parameters") or {}).get("properties", {})) for a in P.sop_actions(d)}
        argderived = collections.defaultdict(set)  # goal -> atoms
        table = collections.Counter()
        errors = 0
        for t in P.load_tasks(d):
            try:
                env = env_loader.build_env(d, t)
                enf = LiveEnforcer(d, t, env)
                goal = enf.goal
                oa = oracle_args(t)
                g0 = enf._ground_event(goal, {}, succeeded=True)["args"]
                g1 = enf._ground_event(goal, oa, succeeded=True)["args"]
                for k, v in g1.items():
                    if k in oa:
                        continue
                    if k not in g0 or g0[k] != v:
                        argderived[goal].add(k)
                for k in g0:
                    if k not in g1:
                        argderived[goal].add(k)
                fired = enf._violations_on([enf._ground_event(goal, oa, succeeded=True)])
                hard = [f for f in fired if not enf._is_soft(f)]
                table[(t["action_should_succeed"], "hard" if hard else ("soft_only" if fired else "none"))] += 1
            except Exception as e:  # noqa: BLE001
                errors += 1
                table[("error", type(e).__name__)] += 1
        rows = inv[d]["rows"]
        dep = 0
        dep_rows = []
        for r in rows:
            reads = [a.split(".", 1) for a in r["attrs"]]
            if any(k in schema.get(tl, set()) or k in argderived.get(tl, set()) for tl, k in reads):
                dep += 1
                dep_rows.append(r["desc"])
        out[d] = {
            "n_contracts": len(rows),
            "n_argument_dependent": dep,
            "argument_derived_atoms": {g: sorted(s) for g, s in argderived.items()},
            "label_vs_start_verdict": {f"{k[0]}|{k[1]}": v for k, v in sorted(table.items(), key=str)},
            "errors": errors,
            "argument_dependent_descs": dep_rows,
        }
        lines.append(f"{d:14s} contracts={len(rows):3d} argument_dependent={dep:3d} errors={errors} "
                     f"label|verdict_at_start={out[d]['label_vs_start_verdict']}")
        lines.append(f"{'':14s} arg-derived atoms: { {g: sorted(s) for g, s in argderived.items() if s} }")
    (P.RECON / "argdep.json").write_text(json.dumps(out, indent=1))
    (P.RECON / "argdep.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
