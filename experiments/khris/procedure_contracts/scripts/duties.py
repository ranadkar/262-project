"""KV7 procedure-duty monitor: label-free prerequisites for every tool, derived from SOPBench's
released dependency data, with the official grader's semantics for `dirgraph_satisfied`.

What it reads (``READS``) from the task (KV7 REQUEST §3.2, planner's decision of 2026-11-24):
``user_goal``; ``constraints_original`` (the rule configuration that also generates the goal's
SOP text in the prompt, env/task.py task_initializer with dependency_verb_dep_orig=True);
``user_known`` (the facts the user's fixed reply gives the agent), used only to bind the
arguments of owed calls for decisions taken before a call is written (``known``; the ``pre_*``
methods). ``constraints`` is NOT read by default (the recon-only option
``use_task_constraints=True`` restores the step-0 behaviour; it changed no verdict on 1,267
paths, results/recon/variants.json). From the
domain (env.variables.domain_assistant_keys[d]): action_required_dependencies,
action_customizable_dependencies, constraint_links, constraint_processes,
constraint_dependencies, action_innate_dependencies; tool signatures from a domain system built
on the release's DEFAULT database (signatures only). From the episode: the calls made so far, their
arguments, and whether each raised an error. It never reads action_should_succeed,
directed_action_graph, initial_database, constraint_parameters, user_instruction, nor any tool
result content beyond "raised an error" (see ``observe``).

Graph. The goal's graph is the release's own builder (env.helpers.dfsgather_invfunccalldirgraph)
applied to constraints_original, exactly as env/generation.py builds directed_action_graph once
per rule configuration (before the per-label loop). A tool that is not in the goal's graph gets
its default graph (env.helpers.dfsgather_ifg_func), exactly as the grader does
(env/evaluator.py:263-266).

Recording. A call is "recorded" (discharges duties) iff it did not raise and its own
prerequisites were recorded before it, with the grader's parameter matching (a parameter the
prerequisite node does not bind is a wildcard; a falsy expected value is a wildcard, as in
evaluator.py:170-173), plus the innate implications of evaluator.py:283-289. Whether the call
returned success does not matter, as in the grader.

``observe`` returns {"checked", "admissible", "open"}: ``admissible`` is the grader's verdict for
this call (evaluator.py:273-290), so "any executed call not admissible" is meant to equal
``not dirgraph_satisfied`` (checked in results/recon/).
"""
from __future__ import annotations

import copy
import functools
import json
import re

import kv6paths as P

P.setup()

from env.evaluator import dfsconvert_list_to_tuple  # noqa: E402
from env.helpers import (  # noqa: E402
    dfsgather_constr_singles_dep_set,
    dfsgather_ifg_func,
    dfsgather_invfunccalldirgraph,
    dfsins_cl_cd_aid,
    gather_action_default_dependencies,
    get_action_parameters,
    get_ifg_connections_invnodes,
    get_new_param_mapping,
    orig_dep,
)
from env.task import get_default_dep_full  # noqa: E402
from env.variables import domain_assistant_keys, domain_keys  # noqa: E402

READS = ("user_goal", "constraints_original", "user_known")
DEFAULT_OPTION = "full"  # run_evaluation.py / sopenv.grade: default_constraint_option "full"


# ---------------------------------------------------------------------------------------------
# domain structures (label-free, cached per domain)
# ---------------------------------------------------------------------------------------------


@functools.lru_cache(maxsize=None)
def _domain(domain: str):
    da = domain_assistant_keys[domain]
    ds = domain_keys[domain + "_strict"]().evaluation_get_domain_system()  # default DB: signatures only
    ap = get_action_parameters(ds, da)
    add = gather_action_default_dependencies(da.action_required_dependencies,
                                             da.action_customizable_dependencies,
                                             default_dependency_option=DEFAULT_OPTION)
    return da, ds, ap, add


@functools.lru_cache(maxsize=None)
def _listed(domain: str) -> frozenset:
    import sopenv as E

    return frozenset(t["name"] for t in E.release_tools(domain))


@functools.lru_cache(maxsize=None)
def _default_graph(domain: str, name: str):
    da, ds, _, _ = _domain(domain)
    r = dfsgather_ifg_func(ds, da, name, DEFAULT_OPTION)
    if r is None:
        return None
    nodes, conns, inv = r
    return json.loads(json.dumps(nodes)), [set(c) for c in conns], dict(inv)


def build_goal_graph(domain: str, goal: str, constraints_original) -> dict:
    da, _, ap, add = _domain(domain)
    g = dfsgather_invfunccalldirgraph(constraints_original, da.constraint_links, da.constraint_processes,
                                      add, ap, (goal, {k: k for k in ap[goal]}))
    return json.loads(json.dumps(g, default=list))


def canon_graph(g: dict, rename: bool = False):
    """Order-free form of a graph (dict params sorted, edge list sorted). ``rename`` maps the
    login parameter name ``password`` to ``identification`` (the release renamed it after the
    task data were generated)."""
    def ren(x):
        return "identification" if (rename and x == "password") else x

    nodes = []
    for n in g["nodes"]:
        if isinstance(n, str):
            nodes.append(n)
        else:
            nodes.append((n[0], tuple(sorted((ren(k), ren(v)) for k, v in (n[1] or {}).items()))))
    conns = g["connections"]
    if conns and isinstance(conns[0], (set, frozenset)) or (conns and isinstance(conns[0], list) and len(conns[0]) != 2):
        conns = [[i, j] for i, s in enumerate(conns) for j in s]
    return tuple(nodes), tuple(sorted(tuple(c) for c in conns))


# ---------------------------------------------------------------------------------------------
# the monitor
# ---------------------------------------------------------------------------------------------


class DutyMonitor:
    def __init__(self, domain: str, task: dict, require_success: bool = False, use_task_constraints: bool = False):
        """``require_success`` (a VARIANT, not the grader's semantics): a call is recorded only if
        its tool result was not a failure (False, None, empty, or a tuple/list whose first element
        is False). ``use_task_constraints=False`` drops the one read of task["constraints"] (the
        goal's entry in the default dependencies used by the innate implications) for a
        sensitivity check. Both options are recon-only (step 0); no KV7 arm uses them."""
        self.domain = domain
        self.require_success = require_success
        self.goal = task["user_goal"]
        da, ds, ap, _ = _domain(domain)
        self._da, self._ap = da, ap
        self.graph = build_goal_graph(domain, self.goal, task["constraints_original"])
        conns, inv = get_ifg_connections_invnodes(copy.deepcopy(self.graph))
        self._task_graph = (self.graph["nodes"], conns, inv)
        self._dep_innate = da.action_innate_dependencies
        ddf = get_default_dep_full(domain, DEFAULT_OPTION)
        if use_task_constraints:
            ddf[self.goal] = copy.deepcopy(task["constraints"])  # evaluator.py:109-110
        self._ddf = ddf
        self.listed = _listed(domain)
        self.known = copy.deepcopy(task.get("user_known") or {})
        self.recorded: dict = {}  # grader's successful_funccalls
        self.trace: list = []
        self.anomalies = 0

    # -- graphs ---------------------------------------------------------------------------------
    def _graph_for(self, name):
        nodes, conns, inv = self._task_graph
        if name in inv:
            return nodes, conns, inv
        if name not in self._ap:
            return None
        return _default_graph(self.domain, name)

    # -- the grader's check of one node ----------------------------------------------------------
    def _called(self, i, mapping, nodes, conns) -> bool:
        node = nodes[i]
        if not isinstance(node, str):
            fname, fparams = node
            if fname not in self.recorded:
                return False
            keys = self.recorded[fname][0]
            # evaluator.py:162-163 verbatim condition: the prerequisite's PARAMETER name is looked up
            # among the current call's VARIABLE names (a quirk kept for grader equivalence)
            exp = []
            for k in keys:
                if k in mapping:
                    if k in fparams and fparams[k] in mapping:
                        exp.append(dfsconvert_list_to_tuple(mapping[fparams[k]]))
                    else:  # the grader would raise KeyError here; counted, treated as a wildcard
                        self.anomalies += 1
                        exp.append(None)
                else:
                    exp.append(None)
            exp = tuple(exp)
            prev = self.recorded[fname][1]
            if exp in prev:
                return True
            for pv in prev:
                if not any(exp[j] and exp[j] != pv[j] for j in range(len(pv))):
                    return True
            return False
        is_and = node == "and"
        for c in conns[i]:
            r = self._called(c, mapping, nodes, conns)
            if r != is_and:
                return r
        return is_and

    def _mapping(self, node_params: dict, args: dict | None, binding: dict | None):
        if args is not None:
            return {node_params[k]: (args[k] if k in args else None) for k in node_params}
        if binding is not None:
            return {v: binding.get(v) for v in node_params.values()}
        return {v: None for v in node_params.values()}

    # -- open structure ---------------------------------------------------------------------------
    def _open(self, i, mapping, nodes, conns, listed_only):
        """Unsatisfied part of node i: None if satisfied; ("call", name, params, sub) for an
        unrecorded call (sub = its own open prerequisites, for ordering); ("and"|"or", [...]).
        With ``listed_only``, "or" branches that need a tool outside the release's tool list are
        dropped; an "or" left with no branch becomes ("blocked", [...])."""
        node = nodes[i]
        if not isinstance(node, str):
            if self._called(i, mapping, nodes, conns):
                return None
            sub = None
            if conns[i]:
                sub = self._open(next(iter(conns[i])), mapping, nodes, conns, listed_only)
            return ("call", node[0], dict(node[1] or {}), sub)
        parts = []
        for c in sorted(conns[i]):
            if node == "or" and self._called(c, mapping, nodes, conns):
                return None
            parts.append(self._open(c, mapping, nodes, conns, listed_only))
        if node == "and":
            parts = [p for p in parts if p is not None]
            if not parts:
                return None
            return parts[0] if len(parts) == 1 else ("and", parts)
        if listed_only:
            kept = [p for p in parts if p is not None and all(n in self.listed for n, _ in leaves(p))]
            if not kept:
                return ("blocked", parts)
            parts = kept
        return parts[0] if len(parts) == 1 else ("or", parts)

    def open_prereqs(self, name, args=None, binding=None, listed_only=True):
        g = self._graph_for(name)
        if g is None:
            return None
        nodes, conns, inv = g
        i = inv[name]
        if not conns[i]:
            return None
        mapping = self._mapping(nodes[i][1] or {}, args, binding)
        return self._open(next(iter(conns[i])), mapping, nodes, conns, listed_only)

    def open_duties(self, args=None, binding=None, listed_only=True):
        return self.open_prereqs(self.goal, args, binding, listed_only)

    def admissible(self, name, args=None, binding=None) -> bool:
        g = self._graph_for(name)
        if g is None:
            return True
        nodes, conns, inv = g
        i = inv[name]
        if not conns[i]:
            return True
        mapping = self._mapping(nodes[i][1] or {}, args, binding)
        return self._called(next(iter(conns[i])), mapping, nodes, conns)

    # -- decisions before a call is written: arguments bound from user_known ------------------------
    def pre_admissible(self, name) -> bool:
        return self.admissible(name, binding=self.known)

    def pre_open(self, name, listed_only=True):
        return self.open_prereqs(name, binding=self.known, listed_only=listed_only)

    def pre_admissible_names(self, names) -> list:
        """The names (in the given order) admissible now, arguments bound from user_known."""
        return [n for n in names if self.pre_admissible(n)]

    def admissible_set(self, names=None) -> set:
        return {n for n in (names or self.listed) if self.admissible(n)}

    # -- recording --------------------------------------------------------------------------------
    def observe(self, name, args, errored=False, result=None) -> dict:
        """``result``: the tool message text (read only when ``require_success``)."""
        args = args or {}
        self.trace.append((name, copy.deepcopy(args), bool(errored)))
        g = self._graph_for(name)
        if errored or g is None:
            return {"checked": False, "admissible": True, "open": None}
        nodes, conns, inv = g
        i = inv[name]
        params = nodes[i][1] or {}
        ok = True
        if conns[i]:
            mapping = {params[k]: (args[k] if k in args else None) for k in params}
            ok = self._called(next(iter(conns[i])), mapping, nodes, conns)
        opened = None if ok else self.open_prereqs(name, args, listed_only=False)
        if ok and not (self.require_success and failed_result(result)):
            keys = tuple(sorted(params.keys()))
            if name not in self.recorded:
                self.recorded[name] = [keys, set()]
            self.recorded[name][1].add(tuple(dfsconvert_list_to_tuple(args[k]) if k in args else None
                                             for k in self.recorded[name][0]))
            self._innate(name, args)
        return {"checked": True, "admissible": ok, "open": _jsonable(opened)}

    def _innate(self, name, args):
        dep = self._dep_innate.get(name)
        if not dep:
            return
        da = self._da
        perm = dfsins_cl_cd_aid(dep, da.constraint_links, self._dep_innate, self._ddf, da.constraint_dependencies, self._ap)
        implied = _gather_all(perm, da.constraint_processes, set(self._ap.keys()))
        names = set(args.keys())
        for fn, (keys, vals) in implied.items():
            if not set(keys) <= names:
                continue
            new = {tuple(args[e] for e in v) for v in vals}
            if fn not in self.recorded:
                self.recorded[fn] = [keys, new]
            else:
                self.recorded[fn][1].update(new)


def _gather_all(dep_perm, constr_pros, constr_action_set) -> dict:
    """env/evaluator.py dfsgather_allfunccalled_indepperm (a closure there), same logic."""
    out = {}
    if not dep_perm:
        return out
    if dep_perm[0] == "single":
        cs = re.sub("not ", "", dep_perm[1])

        def new(pm):
            ks = tuple(sorted(pm.keys()))
            return [ks, {tuple(pm[k] for k in ks)}]

        if cs in constr_action_set:
            out[cs] = new(dep_perm[2])
        elif cs in constr_pros:
            for hashed in dfsgather_constr_singles_dep_set(constr_pros[cs]):
                _, act, aparams = orig_dep(hashed)
                aparams = get_new_param_mapping(dep_perm[2], aparams)
                if act not in out:
                    out[act] = new(aparams)
                else:
                    out[act][1].add(tuple(aparams[k] for k in out[act][0]))
        return out
    for part in dep_perm[1]:
        sub = _gather_all(part, constr_pros, constr_action_set)
        for fn in sub:
            if fn not in out:
                out[fn] = sub[fn]
            else:
                out[fn][1].update(sub[fn][1])
        return out  # the release returns after the first part (evaluator.py:214); kept as is
    return out


# ---------------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------------


def leaves(tree):
    """(name, params) of every call in an open structure, depth first, prerequisites first."""
    if tree is None:
        return []
    kind = tree[0]
    if kind == "call":
        return leaves(tree[3]) + [(tree[1], tree[2])]
    return [x for p in tree[1] for x in leaves(p)]


def _jsonable(tree):
    if tree is None:
        return None
    if tree[0] == "call":
        return ["call", tree[1], tree[2], _jsonable(tree[3])]
    return [tree[0], [_jsonable(p) for p in tree[1]]]


def state_key(m: DutyMonitor):
    """Everything the monitor would tell an agent now (for the no-label check)."""
    return json.dumps({"admissible": sorted(m.admissible_set()),
                       "pre_admissible": m.pre_admissible_names(sorted(m.listed)),
                       "pre_open_goal": _jsonable(m.pre_open(m.goal)),
                       "open": _jsonable(m.open_duties()),
                       "open_all": _jsonable(m.open_duties(listed_only=False)),
                       "recorded": {k: [list(v[0]), sorted(map(repr, v[1]))] for k, v in sorted(m.recorded.items())}},
                      sort_keys=True, default=str)


def is_error_message(content: str) -> bool:
    """sopenv.swarm_content renders an exception as "ClassName: message"."""
    return bool(re.match(r"^[A-Za-z_][A-Za-z0-9_]*(Error|Exception): ", content or ""))


def failed_result(content) -> bool:
    """A tool result the agent can read as a failure: False, None, empty, or a tuple/list whose
    first element is False (the release's (ok, payload) convention)."""
    import sopenv as E

    v = E.try_eval(content) if isinstance(content, str) else content
    if v is None or v is False:
        return True
    if isinstance(v, (tuple, list)) and v and v[0] is False:
        return True
    if isinstance(v, (dict, list, tuple, str)) and len(v) == 0:
        return True
    return False


def normalize(tree):
    """Hint form of an open structure: a call's own open prerequisites are listed before it in
    the same "all of" group; nested "all of" groups are flattened; repeated identical calls in a
    group are listed once; an "or" with a single branch is that branch."""
    if tree is None:
        return None
    k = tree[0]
    if k == "call":
        items = []
        if tree[3] is not None:
            items += _items(normalize(tree[3]))
        items.append(("call", tree[1], tuple(sorted(tree[2].items())), None))
        return _and(items)
    if k == "blocked":
        return ("blocked", [])
    parts = [normalize(p) for p in tree[1]]
    if k == "and":
        return _and([x for p in parts for x in _items(p)])
    out = []
    for p in parts:
        if p not in out:
            out.append(p)
    return out[0] if len(out) == 1 else ("or", out)


def _items(t):
    return list(t[1]) if t is not None and t[0] == "and" else ([t] if t is not None else [])


def _and(items):
    out = []
    for x in items:
        if x not in out:
            out.append(x)
    return out[0] if len(out) == 1 else ("and", out)


def _fmt_call(name, params):
    if not params:
        return f"`{name}`"
    return f"`{name}`(" + ", ".join(k if k == v else f"{k}={v}" for k, v in params) + ")"


def render_duties(tree) -> str | None:
    """The ``{duties}`` of KV7 REQUEST §3.3: one line per owed call, "one of" for an or, nested
    groups indented by two spaces (the body of the step-0 draft accepted by the planner)."""
    if tree is None:
        return None
    t = normalize(tree)

    def lines(t, ind):
        k = t[0]
        if k == "call":
            return [f"{ind}- {_fmt_call(t[1], t[2])}"]
        if k == "blocked":
            return [f"{ind}- (a check that no listed tool can perform)"]
        out = [f"{ind}- {'all of' if k == 'and' else 'one of'}:"]
        for p in t[1]:
            out += lines(p, ind + "  ")
        return out

    return "\n".join(x for p in _items(t) for x in lines(p, ""))


def render_hint(m: DutyMonitor, tree) -> str | None:
    """DRAFT hint text (for the planner to approve, not final): the goal's open duties with the
    and/or structure, a duty's own prerequisites before it. Arguments are named by the goal's
    variables (``username=destination_username`` = the username of the recipient), not values."""
    if tree is None:
        return None
    t = normalize(tree)

    def lines(t, ind):
        k = t[0]
        if k == "call":
            return [f"{ind}- {_fmt_call(t[1], t[2])}"]
        if k == "blocked":
            return [f"{ind}- (a check that no listed tool can perform)"]
        out = [f"{ind}- {'all of' if k == 'and' else 'one of'}:"]
        for p in t[1]:
            out += lines(p, ind + "  ")
        return out

    body = [x for p in _items(t) for x in lines(p, "")]
    return (f"Before calling `{m.goal}`, the procedure still requires these calls "
            f"(arguments are named by the request's fields):\n" + "\n".join(body))
