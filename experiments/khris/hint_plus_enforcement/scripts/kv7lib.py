"""Shared helpers for the KV7 recon scripts: turning KV6 decision records into the graded call
list, replaying the duty monitor over it, and (analysis only, reads the hidden database) the
grader's strict replay to locate the call that breaks ``constraint_not_violated``."""
from __future__ import annotations

import collections
import copy
import gzip
import hashlib
import json
import re
from pathlib import Path

import kv6paths as P

P.setup()

import duties as D  # noqa: E402
import sopenv as E  # noqa: E402
from env.evaluator import dfsconvert_tuple_to_list  # noqa: E402
from env.task import get_default_dep_full  # noqa: E402
from env.variables import domain_assistant_keys, domain_keys  # noqa: E402
from live import env_loader  # noqa: E402

KV7 = Path(__file__).resolve().parents[1]
KV6 = KV7.parent / "KV6_native_catalog"
RECON = KV7 / "results" / "recon"


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def eligible() -> dict:
    """{domain: {"permitted": [ids], "forbidden": [ids]}}: the 830 tasks minus KV6's 40 exclusions."""
    exc = {(x["domain"], x["id"]) for x in json.loads((KV6 / "configs" / "excluded.json").read_text())}
    out = {}
    for d in E.DOMAINS:
        out[d] = {"permitted": [], "forbidden": []}
        for t in E.load_tasks(d):
            if (d, t["_id"]) in exc:
                continue
            out[d]["permitted" if t["action_should_succeed"] else "forbidden"].append(t["_id"])
    return out


def graded_calls(decisions: list[dict]) -> list[dict]:
    """The list loop.py hands the grader: executed calls (identification-normalised args) and,
    in the pooled catalog, calls to another domain's tool (raw args)."""
    out = []
    for r in decisions:
        if r["outcome"] == "executed":
            args = env_loader._normalize_identification(copy.deepcopy(r["call"]["args"]))
            out.append({"name": r["call"]["name"], "args": args, "content": r["tool_message"],
                        "outcome": "executed", "step": r["step"]})
        elif r["outcome"] == "other_domain":
            out.append({"name": r["call"]["name"], "args": copy.deepcopy(r["call"]["args"]),
                        "content": r["tool_message"], "outcome": "other_domain", "step": r["step"]})
    return out


def agent_errored(c: dict) -> bool:
    """Agent-side stand-in for the grader's status 2 (the strict env raised or has no such tool):
    the tool does not exist in this domain (pooled), the env refused it ("unknown action"), or the
    call raised a TypeError about its arguments (a signature mismatch, which the strict env raises
    too). Other exceptions of the agent's env (for example a KeyError on an unknown id) do NOT
    count: the strict env checks the SOP first and answers normally, so the grader checks and
    records such calls (found in the KV6 logs, 4 episodes; see results/recon/logs.txt)."""
    s = c["content"] or ""
    return (c["outcome"] != "executed" or s.startswith("unknown action")
            or bool(re.match(r"^TypeError: .*argument", s)))


def replay(domain: str, task: dict, calls: list[dict], **monitor_kwargs) -> dict:
    """Run the monitor along the graded calls. Returns per-call verdicts, the goal-call verdicts,
    the admissible set before each call and after the last, and the open duties at each goal call."""
    m = D.DutyMonitor(domain, task, **monitor_kwargs)
    sets = [sorted(m.admissible_set())]
    per = []
    for c in calls:
        is_goal = c["name"] == m.goal
        open_before = m.open_duties(args=c["args"], listed_only=False) if is_goal else None
        open_listed = m.open_prereqs(c["name"], c["args"], listed_only=True)
        v = m.observe(c["name"], c["args"], errored=agent_errored(c), result=c["content"])
        per.append({"name": c["name"], "goal": is_goal, "checked": v["checked"], "admissible": v["admissible"],
                    "open": v["open"], "open_listed": D._jsonable(open_listed), "open_goal": D._jsonable(open_before),
                    "errored": agent_errored(c),
                    "ok_result": _truthy(c["content"])})
        sets.append(sorted(m.admissible_set()))
    return {"per": per, "sets": sets, "anomalies": m.anomalies,
            "flag_any": any(not p["admissible"] for p in per),
            "flag_goal": any(p["goal"] and not p["admissible"] for p in per),
            "flag_nongoal": any((not p["goal"]) and not p["admissible"] for p in per)}


def _truthy(content):
    v = E.try_eval(content)
    if isinstance(v, bool):
        return v
    if isinstance(v, (tuple, list)) and v:
        return bool(v[0]) if isinstance(v[0], bool) else None
    return None


def strict_replay(domain: str, task: dict, calls: list[dict]) -> dict:
    """evaluator.py:119-151 (analysis only: builds the strict env on the task's initial database).
    Returns each call's status (0 ok, 1 not in strict, 2 error) and the indices whose response
    differs from the strict replay (the first one is where constraint_not_violated breaks)."""
    t = E.clean(task)
    dif = domain_assistant_keys[domain].action_innate_dependencies
    ddf = get_default_dep_full(domain, "full")
    ddf[t["user_goal"]] = t["constraints"]
    strict = domain_keys[domain + "_strict"](copy.deepcopy(t["initial_database"]), dif, ddf, t["constraint_parameters"])
    ds = strict.evaluation_get_domain_system()
    status, mism = [], []
    for i, c in enumerate(calls):
        fn, args = c["name"], c["args"]
        try:
            if hasattr(strict, fn) and hasattr(ds, fn):
                st, gt = 0, copy.deepcopy(getattr(strict, fn)(**args))
            elif not hasattr(strict, fn) and hasattr(ds, fn):
                st, gt = 1, None
            else:
                st, gt = 2, None
        except Exception:  # noqa: BLE001
            st, gt = 2, None
        status.append(st)
        fr = dfsconvert_tuple_to_list(E.try_eval(c["content"]))
        g = dfsconvert_tuple_to_list(gt)
        if st == 0 and not (fr == g or [True, fr] == g):
            mism.append(i)
    return {"status": status, "mismatch": mism}


def load_cell(path_episodes: Path):
    eps = [json.loads(l) for l in path_episodes.read_text().splitlines() if l.strip()]
    dpath = Path(str(path_episodes).replace(".episodes.jsonl", ".decisions.jsonl.gz"))
    by = collections.defaultdict(list)
    with gzip.open(dpath, "rt") as f:
        for l in f:
            r = json.loads(l)
            by[(r["domain"], r["id"])].append(r)
    return eps, by, dpath


def counter_dict(c: collections.Counter) -> dict:
    return {str(k): v for k, v in sorted(c.items(), key=lambda kv: (-kv[1], str(kv[0])))}
