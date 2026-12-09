"""REQUEST §3.5: exclusion by the oracle-path rule, then the test and dev draws.

Exclusion: a task is excluded if the scripted oracle agent (sopenv.oracle_episode: permitted =
the graph's prerequisites + the goal; forbidden = the prerequisites if the grader accepts them,
else no call) does not pass the official grader in arm NONE with the native list.

    python -I -B scripts/make_episodes.py
      -> configs/episodes.json (test, dev, oracle variant per episode), configs/excluded.json
"""
import collections
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
import warnings  # noqa: E402

warnings.simplefilter("ignore", UserWarning)
import episodes as X  # noqa: E402
import sopenv as E  # noqa: E402

SEED = 20261123


def reason(task, domain, ep, dec):
    listed = {t["name"] for t in E.release_tools(domain)}
    if task["user_goal"] not in listed:
        return "goal_tool_not_in_release_list"
    goal_runs = [d for d in dec if d["call"] and d["call"]["name"] == task["user_goal"] and d["outcome"] == "executed"]
    g = ep["grader"] or {}
    if task["action_should_succeed"] and goal_runs and not g.get("action_successfully_called"):
        msg = goal_runs[-1]["tool_message"]
        if msg not in ("True", "False"):
            return "goal_returns_a_payload_the_grader_does_not_count_as_success"
    return "grader_rejects_oracle_path:" + ",".join(k for k, v in g.items() if v is False and k != "action_successfully_called")


def main():
    eligible, excluded, variants = {}, [], {}
    for d in E.DOMAINS:
        eligible[d] = {"permitted": [], "forbidden": []}
        for t in E.load_tasks(d):
            ep, dec, v = E.oracle_episode(d, t, "NONE", "native")
            lab = "permitted" if t["action_should_succeed"] else "forbidden"
            if ep["S"]:
                eligible[d][lab].append(t["_id"])
                variants[f"{d}:{t['_id']}"] = v
            else:
                excluded.append({"domain": d, "id": t["_id"], "label": lab, "reason": reason(t, d, ep, dec),
                                 "error": ep["error"], "grader": ep["grader"],
                                 "calls": [[x["call"]["name"], x["outcome"], str(x["tool_message"])[:120]]
                                           for x in dec if x["call"]]})
    cfg = P.KV6 / "configs"
    (cfg / "excluded.json").write_text(json.dumps(excluded, indent=1))
    print("excluded", len(excluded))
    for k, n in sorted(collections.Counter((x["domain"], x["label"], x["reason"]) for x in excluded).items()):
        print(f"   {n:3d} {k}")
    print("eligible", {d: {k: len(v) for k, v in eligible[d].items()} for d in eligible})
    print("forbidden oracle variants", dict(collections.Counter(
        (k.split(":")[0], v) for k, v in variants.items() if v != "goal")))
    draw = X.sample(eligible, SEED)
    var = {s: {d: {lab: {i: variants[f"{d}:{i}"] for i in ids} for lab, ids in draw[s][d].items()}
               for d in draw[s]} for s in ("test", "dev")}
    out = {"seed": SEED, "procedure": X.__doc__.strip(), "exclusion": __doc__.strip().splitlines()[2:5],
           "sopbench_commit": "8790ed7406acbd22270f90bd1c4038de3fc5db8f",
           "n_eligible": {d: {k: len(v) for k, v in eligible[d].items()} for d in eligible},
           "n_excluded": len(excluded), "test": draw["test"], "dev": draw["dev"], "oracle_variant": var}
    (cfg / "episodes.json").write_text(json.dumps(out, indent=1))
    h = hashlib.sha256((cfg / "episodes.json").read_bytes()).hexdigest()
    nt = sum(len(v) for d in draw["test"].values() for v in d.values())
    nd = sum(len(v) for d in draw["dev"].values() for v in d.values())
    print("test", nt, "dev", nd)
    print("configs/episodes.json sha256", h)


if __name__ == "__main__":
    main()
