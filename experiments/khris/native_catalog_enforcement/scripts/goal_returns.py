"""A1 split: does a task's goal tool return a value or only True/False?

For every goal of every domain, the goal is called (oracle arguments from user_known) in fresh
release envs of that goal's tasks after the oracle prerequisites; the raw return of the domain
method is read through sopenv.RecordingEnv. "value" if any successful call returned (True, x) with
x not a bool, "true_or_false" if every successful call returned a bool or (bool, bool), "unknown"
if no call succeeded. Scripted, no model.

    python -I -B scripts/goal_returns.py  ->  configs/goal_returns.json
"""
import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
warnings.simplefilter("ignore")
import sopenv as E  # noqa: E402


def main():
    out = {}
    for d in E.DOMAINS:
        goals = {}
        for t in E.load_tasks(d):
            g = t["user_goal"]
            env = E.TaskEnv(d, t)
            known = t.get("user_known") or {}
            for n, a in E.oracle_calls(d, dict(t, action_should_succeed=False)):
                env.execute(n, a)
            node = t["directed_action_graph"]["nodes"][0]
            args = {p: known[v] for p, v in (node[1] or {}).items() if v in known}
            if not hasattr(env.system, g):
                goals.setdefault(g, set()).add("no_method")
                continue
            r = env.execute(g, args)
            last = env.proxy.last
            if last is None or last[0] == "exc" or not r.ok:
                continue
            raw = last[1]
            kind = "value" if isinstance(raw, tuple) and len(raw) > 1 and not isinstance(raw[1], bool) else "true_or_false"
            goals.setdefault(g, set()).add(kind)
        out[d] = {g: ("value" if "value" in k else "true_or_false" if "true_or_false" in k else "unknown")
                  for g, k in sorted(goals.items())}
        for t in E.load_tasks(d):
            out[d].setdefault(t["user_goal"], "unknown")
    (P.KV6 / "configs" / "goal_returns.json").write_text(json.dumps(out, indent=1, sort_keys=True))
    for d, v in out.items():
        print(d, v)


if __name__ == "__main__":
    main()
