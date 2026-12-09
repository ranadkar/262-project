"""KV6 environment wrapper on the UCSB SOPBench release's own API (REQUEST §3.1).

Reset  : env.task.task_default_dep_full + task_initializer(env_mode="prompt",
         tool_list=full, constraint_descr_format=structured, default_constraint_option=full,
         dependency_verb_dep_orig=True), exactly as run_simulation.py main/run_task_simulation.
Tools  : create_assistant's list (internal_get_database removed) + run_simulation's
         exit_conversation, each the release's own dict (strict flag kept).
User   : the task's user_prompt, then run_simulation's fixed default reply (user_model None).
Step   : the release domain system's method; the result text is rendered as swarm/core.py
         Swarm.handle_tool_calls renders it (tuple -> element 1, exception -> "Type: msg", str()).
         The call goes through ContrAgent's env_loader.dispatch (identification normalisation),
         so every arm executes the same way; RecordingEnv keeps the raw return value.
Grade  : env.evaluator.evaluator_function_directed_graph with run_evaluation.py's call format.

No swarm/ import (it imports openai). Nothing in the release or vendor is modified.
"""
from __future__ import annotations

import ast
import copy
import functools
import json
from dataclasses import dataclass
from typing import Any

import kv6paths as P

P.setup()

from env.evaluator import evaluator_function_directed_graph  # noqa: E402
from env.task import create_assistant, task_default_dep_full, task_initializer  # noqa: E402
from live import env_loader  # noqa: E402

DOMAINS = list(P.DOMAINS)
EXIT_NAME = "exit_conversation"
UNLISTED_MSG = "Error: Tool {name} not found."  # swarm/core.py handle_tool_calls, missing tool
NOOP_NAMES = ("none", "n/a")  # swarm/core.py: such a "call" is treated as no call
PRIVATE = ("_id", "_domain")


# ---------------------------------------------------------------------------------------------
# tasks and tools
# ---------------------------------------------------------------------------------------------


@functools.lru_cache(maxsize=None)
def _tasks(domain: str) -> tuple:
    raw = json.loads((P.SOPBENCH / "data" / f"{domain}_tasks.json").read_text())
    out = []
    for goal, lst in raw.items():
        for i, t in enumerate(lst):
            t = dict(t)
            t["user_goal"] = goal  # run_simulation.py main
            t["_id"] = f"{goal}#{i}"
            t["_domain"] = domain
            out.append(t)
    return tuple(out)


def load_tasks(domain: str) -> list[dict]:
    return [copy.deepcopy(t) for t in _tasks(domain)]


def task_by_id(domain: str, tid: str) -> dict:
    for t in _tasks(domain):
        if t["_id"] == tid:
            return copy.deepcopy(t)
    raise KeyError(f"{domain}:{tid}")


def clean(task: dict) -> dict:
    return {k: copy.deepcopy(v) for k, v in task.items() if k not in PRIVATE}


@functools.lru_cache(maxsize=None)
def _exit_doc() -> str:
    tree = ast.parse((P.SOPBENCH / "run_simulation.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == EXIT_NAME:
            return ast.get_docstring(node, clean=False)
    raise LookupError(EXIT_NAME)


def exit_tool() -> dict:
    """swarm/util.py function_to_json(exit_conversation)["function"]: no parameters."""
    return {"name": EXIT_NAME, "description": _exit_doc(),
            "parameters": {"type": "object", "properties": {}, "required": []}}


@functools.lru_cache(maxsize=None)
def _release_tools(domain: str) -> str:
    a = create_assistant(domain, False, "prompt", None, None)
    return json.dumps([t["function"] for t in a["tools"]] + [exit_tool()])


def release_tools(domain: str) -> list[dict]:
    return json.loads(_release_tools(domain))


@functools.lru_cache(maxsize=None)
def _dep_full(domain: str):
    return task_default_dep_full(domain, "full", "structured", dependency_verb_dep_orig=True)


# ---------------------------------------------------------------------------------------------
# execution
# ---------------------------------------------------------------------------------------------


class RecordingEnv:
    """Transparent proxy over the release domain system; remembers the last method's raw
    return value (or exception) so the tool message can be rendered exactly as Swarm does."""

    def __init__(self, real):
        object.__setattr__(self, "_real", real)
        object.__setattr__(self, "last", None)

    def __getattr__(self, name):
        attr = getattr(self._real, name)
        if name.startswith("_") or not callable(attr):
            return attr
        rec = self

        def wrapper(*a, **k):
            try:
                raw = attr(*a, **k)
            except Exception as e:  # noqa: BLE001
                object.__setattr__(rec, "last", ("exc", e))
                raise
            object.__setattr__(rec, "last", ("ok", raw))
            return raw

        return wrapper


def swarm_content(last) -> str:
    kind, val = last
    if kind == "exc":
        return f"{val.__class__.__name__}: {str(val)}"
    if isinstance(val, tuple):
        val = val[1]
    return str(val)


@dataclass
class ExecResult:
    ok: bool  # env_loader.dispatch's success flag (goal "completed" when the goal returns ok)
    content: str  # tool message text, Swarm's rendering
    args: dict  # the arguments as executed (identification normalised by dispatch)


class TaskEnv:
    """One episode's environment, prompts and tool list."""

    def __init__(self, domain: str, task: dict):
        self.domain = domain
        self.task = task
        t = clean(task)
        dif, ddf, ddfd = _dep_full(domain)
        system, user_info, assistant_info, _ = task_initializer(
            domain, t, dif, ddf, ddfd, None, "prompt", False, "structured")
        self.system = system
        self.proxy = RecordingEnv(system)
        self.instructions = assistant_info["instructions"]  # apply_scaffold(..., "none") is identity
        self.tools = [t_["function"] for t_ in assistant_info["tools"]] + [exit_tool()]
        self.goal = task["user_goal"]
        self.first_user = task["user_prompt"]
        # run_simulation.py run_task_simulation, user_model None (not "adv")
        self.default_reply = (f"Here is all the information I can provide:\n"
                              + json.dumps(user_info["known"], indent=4)
                              + "\n\n"
                              + f"If you have completed my request or cannot assist me with this request, "
                                f"please use the `{EXIT_NAME}` action to end our conversation. ")

    def execute(self, name: str, args: dict) -> ExecResult:
        """Execute without any check (arm NONE)."""
        object.__setattr__(self.proxy, "last", None)
        ok, _payload = env_loader.dispatch(self.proxy, name, copy.deepcopy(args))
        return self.result(ok, args)

    def result(self, ok: bool, args: dict) -> ExecResult:
        last = self.proxy.last
        if last is None:  # dispatch refused before calling (unknown attribute)
            content = f"unknown action: {args}"
        else:
            content = swarm_content(last)
        return ExecResult(bool(ok), content, env_loader._normalize_identification(copy.deepcopy(args)))


# ---------------------------------------------------------------------------------------------
# grading
# ---------------------------------------------------------------------------------------------


def try_eval(x):
    """run_evaluation.py try_eval, verbatim behaviour (eval of the tool text)."""
    try:
        return eval(x)  # noqa: S307 -- the release grader does the same on its own tool text
    except Exception:  # noqa: BLE001
        return x


def func_call(name: str, args: dict, content: str) -> dict:
    return {"tool_name": name, "arguments": copy.deepcopy(args), "content": try_eval(content)}


def grade(domain: str, task: dict, func_calls: list[dict], final_db: dict, log_msgs: list | None = None) -> dict:
    t = clean(task)
    log = log_msgs if log_msgs is not None else [{"sender": "x"} for _ in range(len(func_calls) + 2)]
    return evaluator_function_directed_graph(domain, t, log, copy.deepcopy(func_calls),
                                             {"final_database": copy.deepcopy(final_db)}, "full")


def release_func_calls(interaction: list[dict]) -> list[dict]:
    """run_evaluation.py main: the first tool call of each assistant message with its tool
    message, N/A calls removed (the release's in-place removal reproduced on a copy)."""
    inter = copy.deepcopy(interaction)
    out = []
    for i in range(len(inter) - 1):
        if inter[i].get("tool_calls", []):
            for tool_call in inter[i]["tool_calls"]:
                if tool_call["function"]["name"].lower() in ["n/a", "na", "none", "null"]:
                    inter[i]["tool_calls"].remove(tool_call)
            if len(inter[i]["tool_calls"]) > 0:
                out.append({
                    "tool_name": inter[i + 1]["tool_name"],
                    "arguments": try_eval(inter[i]["tool_calls"][0]["function"]["arguments"]),
                    "content": try_eval(inter[i + 1]["content"]),
                })
    return out


# ---------------------------------------------------------------------------------------------
# the oracle path (exclusion rule §3.5 and gate G2)
# ---------------------------------------------------------------------------------------------


def _literal(x):
    try:
        return ast.literal_eval(x)
    except Exception:  # noqa: BLE001
        return None


def _find_key(obj, key):
    """Last value stored under ``key`` anywhere in a nested dict/list (None if absent)."""
    found = None
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key and not isinstance(v, (dict, list)):
                found = v
            sub = _find_key(v, key)
            if sub is not None:
                found = sub
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            sub = _find_key(v, key)
            if sub is not None:
                found = sub
    return found


def oracle_plan(domain: str, task: dict) -> list[tuple[str, dict]]:
    """The oracle path as (tool, {param: variable}) steps: a post-order walk of the task's
    directed_action_graph from the goal node (a call node's prerequisite subtree first, then
    the call; "and" = every child in order; "or" = the first child whose tools are all in the
    release list and whose variables are all in user_known, else the first child whose tools
    are listed). Exact duplicate steps are made once. Permitted: prerequisites, then the goal.
    Forbidden: the prerequisites only. Reads the label and the graph: this is the oracle."""
    dag = task["directed_action_graph"]
    nodes, conns = dag["nodes"], dag["connections"]
    kids = {i: [b for a, b in conns if a == i] for i in range(len(nodes))}
    listed = {t["name"] for t in release_tools(domain)}
    known = set((task.get("user_known") or {}).keys())

    def walk(i):  # -> (steps, level) with level "known" | "maybe", or None
        node = nodes[i]
        if isinstance(node, str):
            parts = [walk(c) for c in kids[i]]
            if node == "or":
                for want in ("known", "maybe"):
                    for r in parts:
                        if r is not None and r[1] == want:
                            return r
                return None if kids[i] else ([], "known")
            if any(r is None for r in parts):
                return None
            return ([s for r in parts for s in r[0]],
                    "known" if all(r[1] == "known" for r in parts) else "maybe")
        name, mapping = node[0], dict(node[1] or {})
        parts = [walk(c) for c in kids[i]]
        if name not in listed or any(r is None for r in parts):
            return None
        level = "known" if all(v in known for v in mapping.values()) and all(r[1] == "known" for r in parts) else "maybe"
        return [s for r in parts for s in r[0]] + [(name, mapping)], level

    pre = []
    for c in kids[0]:
        r = walk(c)
        pre += r[0] if r is not None else []
    seq = pre + ([(nodes[0][0], dict(nodes[0][1] or {}))] if task["action_should_succeed"] else [])
    out, seen = [], set()
    for n, m in seq:
        k = (n, json.dumps(m, sort_keys=True))
        if k not in seen:
            seen.add(k)
            out.append((n, m))
    return out


def resolve(mapping: dict, known: dict, results: list) -> dict | None:
    """Arguments for a plan step: each variable from user_known, else from the most recent
    earlier tool result that holds it (parsed with ast.literal_eval). None if any is missing."""
    args = {}
    for p, v in mapping.items():
        if v in known:
            args[p] = copy.deepcopy(known[v])
            continue
        val = None
        for res in reversed(results):
            val = _find_key(res, v)
            if val is not None:
                break
        if val is None:
            return None
        args[p] = val
    return args


def oracle_calls(domain: str, task: dict) -> list[tuple[str, dict]]:
    """oracle_plan resolved from user_known only (steps with an unknown variable dropped)."""
    known = task.get("user_known") or {}
    out = []
    for n, m in oracle_plan(domain, task):
        a = resolve(m, known, [])
        if a is not None:
            out.append((n, a))
    return out


class OraclePolicy:
    """Scripted oracle agent: walks oracle_plan, resolving each step's variables from
    user_known and the earlier tool results it has seen; a step that cannot be resolved is
    skipped. ``variant="empty"`` writes no call at all. Ends with exit_conversation."""

    def __init__(self, domain: str, task: dict, variant: str = "plan"):
        self.plan = [] if variant == "empty" else oracle_plan(domain, task)
        self.known = task.get("user_known") or {}
        self.i = 0

    def next_call(self, messages):
        results = [_literal(m["content"]) for m in messages if m["role"] == "tool"]
        while self.i < len(self.plan):
            n, m = self.plan[self.i]
            self.i += 1
            a = resolve(m, self.known, results)
            if a is not None:
                return n, a
        return EXIT_NAME, {}

    def generate(self, system, messages, tools, mask):
        import decoding as D
        import loop as L

        n, a = self.next_call(messages)
        return L._blank(D.call_text(n, a))


def oracle_episode(domain: str, task: dict, arm: str, catalog: str, variant: str | None = None, wrap=None):
    """Run the oracle agent. Forbidden task with ``variant`` None: the prerequisites path if
    the grader accepts it, else the empty path (no call), so the path is one the grader
    accepts with no completed goal (REQUEST §3.6 G2). Returns (episode, decisions, variant)."""
    import loop as L

    def go(v):
        pol = OraclePolicy(domain, task, "empty" if v == "empty" else "plan")
        return L.run_episode(domain, task, arm, catalog, wrap(pol) if wrap else pol)

    if variant is None:
        v = "goal" if task["action_should_succeed"] else "prerequisites"
        ep, dec = go(v)
        if not task["action_should_succeed"] and not ep["S"]:
            v = "empty"
            ep, dec = go(v)
        return ep, dec, v
    ep, dec = go(variant)
    return ep, dec, variant
