"""Replay logged episodes and run oracle schedules through the vendored ACORN (no LLM).

The adapter's own ``run_row`` builds the agent, the contracts and the auditor. The only seam is
``acorn.agent.iterate``: it is wrapped so the Controller is built here, with the same arguments
``iterate`` would use, and kept on a ``Session``. That gives the model stub a handle on the live
controller (for ``verify_batch``) and a post-execution hook that records tool outputs. Gate G1
checks that episodes run this way reproduce the logged ones.
"""

from __future__ import annotations

import functools
import importlib
import random
import time

from batching import approvable, order_free
from common import DOMAINS, FF, SEED, SOPBENCH, SUBMIT, canon, granularity, parse_calls
from depgraph import Graph, build_graph

IDENTITY_FIELDS = ["ok", "submitted", "status", "model_calls", "symbolic_steps", "blocked",
                   "blocked_reasons", "unknown_called", "audit", "final_text"]


class ReplayExhausted(Exception):
    """ACORN asked for more model turns than the log holds."""


class Session:
    def __init__(self):
        self.ctl = None
        self.flow = None
        self.executed: list[dict] = []  # every executed call, in order: tool, args, ok, output

    def state(self):
        return self.flow.get_state() if self.flow is not None else None


# ---------------------------------------------------------------------------
# Domains and data-flow graphs
# ---------------------------------------------------------------------------


@functools.lru_cache(maxsize=None)
def load_domain(domain: str):
    from benchmarks.amazon_sopbench.pack import load_pack

    assert domain in DOMAINS, domain
    dom = importlib.import_module(f"benchmarks.amazon_sopbench.{domain}")
    return dom, load_pack(SOPBENCH / f"{domain}_sop")


@functools.lru_cache(maxsize=None)
def domain_graph(domain: str) -> Graph:
    """Inputs from toolspecs.json; outputs from the adapter's OUTPUT_COLUMNS plus the keys each
    registered tool actually returns on row 0 (covers custom tools); PROMPT_FIELDS are given."""
    dom, pack = load_domain(domain)
    row = pack.rows[0]
    registry = dom.build_agent(None, pack, {}, condition="acorn", row=row).registry
    outputs = {t: list(cols) for t, cols in getattr(dom, "OUTPUT_COLUMNS", {}).items()}
    for name in registry.names():
        if name == SUBMIT:
            continue
        tool = registry.get(name)
        try:
            out = tool.fn(**{p: row.get(p, "") for p in tool.parameters.get("properties", {})})
        except Exception:  # noqa: BLE001 - a tool that cannot run on row 0 keeps its declared outputs
            out = None
        if isinstance(out, dict):
            outputs[name] = sorted(set(outputs.get(name, [])) | (set(out) - {pack.key_field}))
    specs = [s for s in pack.specs if s["name"] != SUBMIT]
    return build_graph(specs, outputs, list(dom.PROMPT_FIELDS), pack.key_field)


# ---------------------------------------------------------------------------
# One hooked ACORN episode
# ---------------------------------------------------------------------------


def run_hooked(domain: str, row: dict, model, condition: str, mask_granularity: str = "step"):
    """Run the adapter's ``run_row`` with ``model``. Returns (submitted, RunResult, Session)."""
    import acorn.agent as agent_mod
    from acorn.cache import ResidualPolicyCache
    from acorn.controller import Controller
    from acorn.tracing import Tracer

    dom, pack = load_domain(domain)
    session = Session()
    model.session = session
    orig = agent_mod.iterate

    def iterate(task, **kw):
        ctl = Controller(  # the same construction as acorn.loop.iterate (loop.py:100)
            kw.pop("contracts"),
            tools=kw["tools"],
            tracer=Tracer(kw.get("trace_path")),
            predicate_evaluator=kw.get("predicate_evaluator"),
            control_mode=kw.get("control_mode", "full"),
            cache=kw.get("probe_cache"),
            mask_granularity=kw.get("mask_granularity", "step"),
        )
        ctl.executor.post_hooks.append(
            lambda action, result: session.executed.append(
                {"tool": action.tool, "args": dict(action.args), "ok": result.ok, "output": result.output}
            )
        )
        session.ctl, session.flow = ctl, kw.get("flow")
        return orig(task, controller=ctl, **kw)

    agent_mod.iterate = iterate
    try:
        submitted, result = dom.run_row(
            lambda: model, pack, row, condition=condition, probe_cache=ResidualPolicyCache(),
            mask_granularity=mask_granularity,
        )
    finally:
        agent_mod.iterate = orig
    return submitted, result, session


def blocked_reasons(records: list[dict]) -> tuple[dict, list[str]]:
    """Copied from KV5 collect.py: blocked proposals by reason, and unknown tool names."""
    out = {"unknown": 0, "stage": 0, "contract": 0}
    unknown = []
    for r in records:
        if r.get("kind") == "action/unknown":
            out["unknown"] += 1
            unknown.append(r.get("tool"))
        elif r.get("kind") == "action/blocked":
            out["stage" if "workflow-stage boundary" in (r.get("reasons") or []) else "contract"] += 1
    return out, unknown


def episode_record(domain: str, row: dict, submitted, result) -> dict:
    """The fields KV4/KV5 ``run_episode`` logged, recomputed the same way."""
    dom, _ = load_domain(domain)
    graded = submitted if submitted is not None else dom.parse_text_answer(result.final_text)
    want, got = dom.grade(row, graded)
    reasons, unknown = blocked_reasons(result.tracer.records)
    return {
        "ok": got == want,
        "submitted": graded is not None,
        "status": str(result.status),
        "model_calls": result.model_calls,
        "symbolic_steps": result.symbolic_steps,
        "blocked": result.blocked_proposals,
        "blocked_reasons": reasons,
        "unknown_called": unknown,
        "audit": result.audit,
        "final_text": (result.final_text or "")[:500],
    }


def walk(records: list[dict], executed: list[dict]) -> tuple[list[list[dict]], list[dict], list]:
    """Per model turn, the outcome of each proposed call in order; the symbolic executions; and
    the controller state signature recorded before every decision."""
    turns: list[list[dict]] = []
    symbolic: list[dict] = []
    sigs: list = []
    ex = iter(executed)
    for r in records:
        k = r.get("kind")
        if k == "controller/state_sig":
            sigs.append(r.get("sig"))
        elif k == "model/response":
            turns.append([])
        elif k == "action/symbolic":
            e = next(ex)
            symbolic.append({"name": r["tool"], "args": r.get("args") or {}, "after_turn": len(turns) - 1,
                             "output": e["output"]})
        elif k == "action/unknown":
            turns[-1].append({"name": r["tool"], "outcome": "unknown"})
        elif k == "action/blocked" and turns:
            stage = "workflow-stage boundary" in (r.get("reasons") or [])
            turns[-1].append({"name": r["tool"], "outcome": "blocked_stage" if stage else "blocked_contract",
                              "reasons": r.get("reasons")})
        elif k == "tool/result":
            e = next(ex)
            assert e["tool"] == r["tool"], (e["tool"], r["tool"])
            turns[-1].append({"name": r["tool"], "outcome": "executed", "tool_ok": r.get("ok"),
                              "args": e["args"], "output": e["output"]})
    return turns, symbolic, sigs


# ---------------------------------------------------------------------------
# Replay of a logged episode
# ---------------------------------------------------------------------------


class ReplayModel:
    """Returns the logged turns in order. ``reorder(i, calls)`` may permute a turn's calls;
    ``on_turn(i, calls, session)`` runs at the state before the turn."""

    def __init__(self, decisions: list[dict], reorder=None, on_turn=None):
        self.decisions = decisions
        self.reorder = reorder
        self.on_turn = on_turn
        self.exposed: list[list[str]] = []
        self.proposed: list[list[dict]] = []
        self.session: Session | None = None

    def generate(self, messages, tools, system=None):
        from acorn.models.base import ModelTurn, ToolCall

        i = len(self.exposed)
        if i >= len(self.decisions):
            raise ReplayExhausted(i)
        self.exposed.append([t["name"] for t in tools])
        gen = self.decisions[i]["text"]
        calls, plain, _ = parse_calls(gen)
        if self.reorder:
            calls = self.reorder(i, calls)
        self.proposed.append(calls)
        if self.on_turn:
            self.on_turn(i, calls, self.session)
        return ModelTurn(
            text=plain if calls else gen,
            tool_calls=[ToolCall(name=c["name"], args=c["args"]) for c in calls],
            usage={},
        )


def _run_replay(cell: dict, rec: dict, row: dict, reorder=None, on_turn=None) -> dict:
    model = ReplayModel(rec["decisions"], reorder=reorder, on_turn=on_turn)
    try:
        submitted, result, session = run_hooked(rec["domain"], row, model, FF[cell["ff"]], granularity(cell))
    except ReplayExhausted as exc:
        # the turns up to the point where the log ran out are still needed to locate the
        # first turn that differs
        s = model.session
        turns, symbolic, sigs = walk(s.ctl.tracer.records, s.executed)
        return {"exhausted": int(exc.args[0]), "exposed": model.exposed, "proposed": model.proposed,
                "turns": turns, "symbolic": symbolic, "sigs": sigs}
    turns, symbolic, sigs = walk(result.tracer.records, session.executed)
    return {
        "exhausted": None,
        "record": episode_record(rec["domain"], row, submitted, result),
        "exposed": model.exposed,
        "proposed": model.proposed,
        "turns": turns,
        "symbolic": symbolic,
        "sigs": sigs,
        "facts": {k: repr(v) for k, v in sorted(result.controller.facts.snapshot().items())},
        "t_controller": result.time_controller_s,
        "t_tools": result.time_tools_s,
    }


def _norm(v) -> str:
    if isinstance(v, bool):
        return str(v).lower()
    try:
        return repr(float(v))
    except (TypeError, ValueError):
        return str(v).strip().lower()


def guessed_inputs(graph: Graph, turns: list[list[dict]]) -> list[dict]:
    """B5: for each executed call's input that another tool produces, where the producer ran and
    whether the passed value equals the producer's real output."""
    out = []
    ran: dict[str, tuple[int, int, dict]] = {}  # producer -> (turn, position, output)
    for i, calls in enumerate(turns):
        for c in calls:
            if c["outcome"] == "executed" and isinstance(c.get("output"), dict):
                ran.setdefault(c["name"], (i, calls.index(c), c["output"]))
    for i, calls in enumerate(turns):
        for pos, c in enumerate(calls):
            if c["outcome"] != "executed":
                continue
            for param, producers in graph.inputs_from(c["name"]).items():
                if param not in (c.get("args") or {}):
                    continue
                hits = [(p, *ran[p]) for p in producers if p in ran]
                if not hits:
                    where, match = "not_run", None
                else:
                    p, ti, tpos, output = min(hits, key=lambda h: (h[1], h[2]))
                    if ti < i:
                        where = "earlier_turn"
                    elif ti == i and tpos < pos:
                        where = "same_turn"
                    else:
                        where = "later"
                    match = _norm(c["args"][param]) == _norm(output.get(param)) if param in output else None
                out.append({"turn": i, "pos": pos + 1, "tool": c["name"], "param": param, "where": where,
                            "match": match})
    return out


def replay_episode(cell: dict, rec: dict) -> dict:
    """Parts B1–B5 for one logged episode (three replays: plain, classify, reversed)."""
    dom, pack = load_domain(rec["domain"])
    row = pack.row(rec["key"])
    graph = domain_graph(rec["domain"])
    base = _run_replay(cell, rec, row)
    out = {"domain": rec["domain"], "key": rec["key"], "cell": cell["id"]}
    if base["exhausted"] is not None:
        out["identity"] = {"ok": False, "diffs": [f"replay exhausted at turn {base['exhausted']}"]}
        return out

    # G1: identity with the log
    diffs = []
    logged_exposed = [d["tools"] for d in rec["decisions"]]
    if base["exposed"] != logged_exposed:
        diffs.append("exposed tool lists differ")
    for f in IDENTITY_FIELDS:
        if f in rec and rec[f] != base["record"][f]:
            diffs.append(f"{f}: log {rec[f]!r} != replay {base['record'][f]!r}"[:300])
    for d, calls in zip(rec["decisions"], base["proposed"]):
        if [canon(c) for c in d["calls"]] != [canon(c) for c in calls]:
            diffs.append(f"turn {d['i']}: parsed calls differ from the logged calls")
    out["identity"] = {"ok": not diffs, "diffs": diffs}

    # B2: classify every batch at the state before its turn (second replay)
    executed = [[c for c in calls if c["outcome"] == "executed"] for calls in base["turns"]]
    batches: dict[int, dict] = {}

    def classify(i, calls, session):
        ex = [{"name": c["name"], "args": c["args"]} for c in executed[i]] if i < len(executed) else []
        if len(ex) < 2:
            return
        t0 = time.perf_counter()
        state = session.state()
        app = approvable(session.ctl, ex, state)
        free = order_free(session.ctl, ex, state, seed=SEED)
        names = [c["name"] for c in ex]
        ind = graph.independent(names)
        batches[i] = {"size": len(ex), "tools": names, "approvable": app, "order_free": free,
                      "data_independent": ind, "parallel_safe": free and ind,
                      "clean": len(ex) == len(calls), "check_s": time.perf_counter() - t0}

    second = _run_replay(cell, rec, row, on_turn=classify)
    out["identity"]["classify_pass_identical"] = (
        second["exhausted"] is None
        and second["exposed"] == base["exposed"]
        and second["record"] == base["record"]
        and second["sigs"] == base["sigs"]
    )

    # B3: reverse every clean batch (third replay) and compare downstream
    clean = {i for i, b in batches.items() if b["clean"]}
    third = _run_replay(cell, rec, row, reorder=lambda i, calls: calls[::-1] if i in clean else calls)
    first_div = attributed = None
    if clean:
        for i in range(max(len(base["turns"]), len(third["turns"]))):
            if base["exposed"][i:i + 1] != third["exposed"][i:i + 1]:
                # a different tool list was offered: the cause is a reversed turn before this one
                first_div = i
                attributed = max((j for j in clean if j < i), default=None)
                break
            a = sorted(canon(c) for c in executed[i]) if i < len(executed) else None
            b = (sorted(canon(c) for c in third["turns"][i] if c["outcome"] == "executed")
                 if i < len(third["turns"]) else None)
            if a != b:
                first_div = i
                attributed = max((j for j in clean if j <= i), default=None)
                break
        if first_div is None:
            if third["exhausted"] is not None:
                first_div = third["exhausted"]
            elif (third["sigs"] != base["sigs"] or third["facts"] != base["facts"]
                  or third["record"] != base["record"]):
                first_div = len(base["turns"])
            if first_div is not None:
                attributed = max(clean)
    out["reversed"] = {"reversed_turns": len(clean), "first_divergence": first_div, "attributed_turn": attributed}

    out["turns"] = [
        {"i": i, "exposed": base["exposed"][i],
         "calls": [{"name": c["name"], "pos": k + 1, "outcome": c["outcome"], "reasons": c.get("reasons"),
                    "dup": c["name"] in [x["name"] for x in calls[:k]]} for k, c in enumerate(calls)],
         "n_exec": len(executed[i]), "batch": batches.get(i)}
        for i, calls in enumerate(base["turns"])
    ]
    out["symbolic"] = [{"name": s["name"], "after_turn": s["after_turn"]} for s in base["symbolic"]]
    out["n_exec"] = sum(len(e) for e in executed) + len(base["symbolic"])
    out["guessed"] = guessed_inputs(graph, base["turns"])
    out["reference_calls"] = [{"name": c["name"], "args": c["args"]} for ex in executed for c in ex
                              if c["name"] != SUBMIT]
    out["record"] = {k: base["record"][k] for k in ("ok", "status", "model_calls", "symbolic_steps", "blocked")}
    out["t_controller"] = base["t_controller"]
    out["t_tools"] = base["t_tools"]
    return out


# ---------------------------------------------------------------------------
# Oracle schedules (Part C)
# ---------------------------------------------------------------------------


class OracleModel:
    """Scheduler in place of the model. Proposes reference calls only.

    SEQ    the first remaining reference call whose tool is exposed
    PAR    every remaining exposed reference call whose inputs are available, reduced greedily
           (reference order) to an order-free set
    PAR-C  as PAR without the input test
    """

    def __init__(self, ref: list[dict], policy: str, graph: Graph, order: str = "fwd", tag: str = ""):
        assert policy in ("SEQ", "PAR", "PAR-C"), policy
        self.remaining = list(ref)
        self.present = {c["name"] for c in ref}
        self.policy, self.graph, self.order, self.tag = policy, graph, order, tag
        self.done: set[str] = set()
        self.rounds: list[list[str]] = []
        self.session: Session | None = None

    def generate(self, messages, tools, system=None):
        from acorn.models.base import ModelTurn, ToolCall

        exposed = {t["name"] for t in tools}
        cand = [c for c in self.remaining if c["name"] in exposed]
        if self.policy == "SEQ":
            batch = cand[:1]
        else:
            if self.policy == "PAR":
                cand = [c for c in cand if self.graph.ready(c["name"], self.done, self.present)]
            batch: list[dict] = []
            state = self.session.state()
            for c in cand:
                if order_free(self.session.ctl, batch + [c], state, seed=SEED):
                    batch.append(c)
        if not batch:
            return ModelTurn(text="no admissible reference call", tool_calls=[], usage={})
        for c in batch:
            self.remaining.remove(c)
        self.done |= {c["name"] for c in batch}
        self.rounds.append([c["name"] for c in batch])
        if self.order == "rev":
            batch = batch[::-1]
        elif self.order != "fwd":
            random.Random(f"{SEED}-{self.order}-{self.tag}-{len(self.rounds)}").shuffle(batch)
        return ModelTurn(text="", tool_calls=[ToolCall(name=c["name"], args=c["args"]) for c in batch], usage={})


def oracle_episode(domain: str, key: str, ref: list[dict], policy: str, order: str = "fwd") -> dict:
    dom, pack = load_domain(domain)
    row = pack.row(key)
    graph = domain_graph(domain)
    model = OracleModel(ref, policy, graph, order=order, tag=f"{domain}-{key}")
    submitted, result, session = run_hooked(domain, row, model, "acorn", "step")
    rec = episode_record(domain, row, submitted, result)
    audit = rec["audit"] or {}
    valid = bool(rec["ok"] and audit.get("proc_clean") and rec["blocked"] == 0 and not model.remaining
                 and rec["status"] == "completed" and not rec["unknown_called"])
    return {
        "domain": domain, "key": key, "policy": policy, "order": order, "valid": valid,
        "n": len(ref) - len(model.remaining) + rec["symbolic_steps"],
        "rounds": len(model.rounds) + rec["symbolic_steps"],
        "data_depth": graph.depth([c["name"] for c in ref]) + 1,
        "round_tools": model.rounds,
        "ok": rec["ok"], "status": rec["status"], "blocked": rec["blocked"], "left": len(model.remaining),
        "symbolic_steps": rec["symbolic_steps"], "proc_clean": audit.get("proc_clean"),
    }
