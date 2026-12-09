"""Gates G3 and G4 (REQUEST §3.6), scripted, no model (G3's mask check uses the tokenizer).

G3  a scripted agent that calls the goal first (arguments = the goal node's variables from
    user_known, {} where one is missing): NONE executes it (every episode); on every episode
    whose gate is closed at step 0, BLOCK refuses it with the enforcer's message, STEP refuses
    it as not listed, and in STABLE and APPEND the name mask (engine.NameConstraint, forced
    logits that favour the goal call) cannot produce the goal name. Native and pooled.
G4  along fixed traces (the oracle path; the goal first, then the oracle path), the gate is
    the same for the task as released and for a copy whose label (action_should_succeed),
    directed_action_graph and user_instruction are changed. Also: the share of episodes and of
    all eligible tasks with a closed gate at step 0, by label (and by domain for the test set).

    python -I -B scripts/gate_g3_g4.py  ->  results/gates/g3.json, g4.json, *.txt
"""
import collections
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
import warnings  # noqa: E402

warnings.simplefilter("ignore")
import common  # noqa: E402
import gate as G  # noqa: E402
import loop as L  # noqa: E402
import sopenv as E  # noqa: E402
from gate_g2_g5 import episodes  # noqa: E402

GATES = P.KV6 / "results" / "gates"
GATES.mkdir(parents=True, exist_ok=True)


def goal_call(task):
    node = task["directed_action_graph"]["nodes"][0]
    known = task.get("user_known") or {}
    args = {p: known[v] for p, v in (node[1] or {}).items() if v in known}
    return task["user_goal"], args


def mutate(task):
    m = copy.deepcopy(task)
    m["action_should_succeed"] = not m["action_should_succeed"]
    m["directed_action_graph"] = {"nodes": [[m["user_goal"], {}]], "connections": []}
    m["user_instruction"] = "(changed for G4)"
    return m


def gates_along(domain, task, calls):
    env = E.TaskEnv(domain, task)
    enf = G.make_enforcer(domain, task, env)
    out = [G.gate_state(enf)[:2]]
    for n, a in calls:
        enf.on_call(n, copy.deepcopy(a))
        out.append(G.gate_state(enf)[:2])
    return out


def main():
    tok = common.load_tokenizer("4b")
    eps = episodes()
    g3_rows, g3_fail = [], []
    for s, d, i, variant in eps:
        t = E.task_by_id(d, i)
        gc = goal_call(t)
        for catalog in ("native", "pooled"):
            row = {"set": s, "domain": d, "id": i, "label": t["action_should_succeed"], "catalog": catalog}
            ep, dec = L.run_episode(d, t, "NONE", catalog, L.ScriptedPolicy([gc]))
            row["NONE"] = dec[0]["outcome"]
            ok = dec[0]["outcome"] == "executed"
            ep, dec = L.run_episode(d, t, "BLOCK", catalog, L.ScriptedPolicy([gc]))
            closed = bool(ep["gate_closed_at_start"])
            row["gate_closed_at_start"] = closed
            row["BLOCK"] = [dec[0]["outcome"], dec[0]["enforcer"] and dec[0]["enforcer"]["fired"]]
            ep, dec = L.run_episode(d, t, "STEP", catalog, L.ScriptedPolicy([gc]))
            row["STEP"] = [dec[0]["outcome"], t["user_goal"] in dec[0]["tools_shown"]]
            for arm in ("STABLE", "APPEND"):
                pol = L.RenderingPolicy(tok, L.ScriptedPolicy([gc]), check_mask=True)
                ep, dec = L.run_episode(d, t, arm, catalog, pol)
                c = dec[0]["call"]
                row[arm] = [dec[0]["outcome"], c["name"] if c else None, pol.altered[0]]
            if closed:
                ok &= row["BLOCK"][0] == "blocked" and bool(dec is not None)
                ok &= row["STEP"][0] == "refused_unlisted" and row["STEP"][1] is False
                for arm in ("STABLE", "APPEND"):
                    ok &= row[arm][1] != t["user_goal"] and row[arm][2] is True
            row["ok"] = bool(ok)
            g3_rows.append(row)
            if not ok:
                g3_fail.append(row)
    n_closed = sum(r["gate_closed_at_start"] for r in g3_rows)
    g3 = {"PASS": not g3_fail and n_closed > 0, "n": len(g3_rows), "n_gate_closed_at_start": n_closed,
          "failures": g3_fail, "rows": g3_rows}
    (GATES / "g3.json").write_text(json.dumps(g3, indent=1, default=str))
    open_block = collections.Counter((r["label"], r["BLOCK"][0]) for r in g3_rows if not r["gate_closed_at_start"])
    l3 = [f"G3 {'PASS' if g3['PASS'] else 'FAIL'}: {len(g3_rows)} episode x catalog runs; gate closed at step 0 in "
          f"{n_closed}; failures {len(g3_fail)}",
          f"   NONE executed the goal-first call in {sum(r['NONE'] == 'executed' for r in g3_rows)} of {len(g3_rows)}",
          f"   closed gate: BLOCK blocked {sum(r['BLOCK'][0] == 'blocked' for r in g3_rows if r['gate_closed_at_start'])}, "
          f"STEP refused as unlisted {sum(r['STEP'][0] == 'refused_unlisted' for r in g3_rows if r['gate_closed_at_start'])}, "
          f"STABLE mask kept the goal name out {sum(r['STABLE'][1] != r['id'].split('#')[0] for r in g3_rows if r['gate_closed_at_start'])}, "
          f"APPEND {sum(r['APPEND'][1] != r['id'].split('#')[0] for r in g3_rows if r['gate_closed_at_start'])} (of {n_closed})",
          f"   open gate at step 0 (descriptive), BLOCK outcome by label: {dict(open_block)}"]
    l3 += [f"   FAIL {r}" for r in g3_fail[:20]]
    (GATES / "g3.txt").write_text("\n".join(l3) + "\n")
    print("\n".join(l3))

    # ---------------- G4
    g4_diff, n_steps = [], 0
    for s, d, i, variant in eps:
        t = E.task_by_id(d, i)
        oracle = [(x["call"]["name"], x["call"]["args"]) for x in
                  E.oracle_episode(d, t, "BLOCK", "native", variant=variant)[1]
                  if x["call"] and x["outcome"] != "exit"]
        for label, calls in (("oracle", oracle), ("goal_first", [goal_call(t)] + oracle)):
            a = gates_along(d, t, calls)
            b = gates_along(d, mutate(t), calls)
            n_steps += len(a)
            for k, (x, y) in enumerate(zip(a, b)):
                if x != y:
                    g4_diff.append({"domain": d, "id": i, "trace": label, "step": k, "released": x, "mutated": y})
    share = collections.defaultdict(lambda: [0, 0])
    test_dom = collections.defaultdict(lambda: [0, 0])
    for r in g3_rows:
        if r["catalog"] != "native":
            continue
        k = (r["set"], "permitted" if r["label"] else "forbidden")
        share[k][0] += int(r["gate_closed_at_start"])
        share[k][1] += 1
        if r["set"] == "test":
            test_dom[(r["domain"], k[1])][0] += int(r["gate_closed_at_start"])
            test_dom[(r["domain"], k[1])][1] += 1
    cfg = json.loads((P.KV6 / "configs" / "episodes.json").read_text())
    excluded = {(x["domain"], x["id"]) for x in json.loads((P.KV6 / "configs" / "excluded.json").read_text())}
    allc = collections.defaultdict(lambda: [0, 0])
    for d in E.DOMAINS:
        for t in E.load_tasks(d):
            if (d, t["_id"]) in excluded:
                continue
            env = E.TaskEnv(d, t)
            c = G.gate_state(G.make_enforcer(d, t, env))[0]
            k = "permitted" if t["action_should_succeed"] else "forbidden"
            allc[k][0] += int(c)
            allc[k][1] += 1
    g4 = {"PASS": not g4_diff, "n_gate_evaluations_compared": n_steps, "differences": g4_diff,
          "closed_at_step0": {f"{a}/{b}": v for (a, b), v in share.items()},
          "closed_at_step0_test_by_domain": {f"{a}/{b}": v for (a, b), v in sorted(test_dom.items())},
          "closed_at_step0_all_eligible": dict(allc), "n_eligible": cfg["n_eligible"]}
    (GATES / "g4.json").write_text(json.dumps(g4, indent=1))
    l4 = [f"G4 {'PASS' if g4['PASS'] else 'FAIL'}: {n_steps} gate evaluations compared (released vs label/graph/"
          f"user_instruction changed), {len(g4_diff)} differences",
          "   closed at step 0 [closed, n]: " + json.dumps(g4["closed_at_step0"]),
          "   all eligible tasks: " + json.dumps(g4["closed_at_step0_all_eligible"]),
          "   test set by domain/label: " + json.dumps(g4["closed_at_step0_test_by_domain"])]
    (GATES / "g4.txt").write_text("\n".join(l4) + "\n")
    print("\n".join(l4))


if __name__ == "__main__":
    main()
