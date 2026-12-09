"""Part A, ACORN: verify and admissible-set time by trace position on ACORN's five SOP-Bench
libraries, along P1's oracle SEQ paths (REQUEST.md §4.1, gate G2).

Runs in P1's import environment, read-only: P1's scripts (harness, common) and P1's vendored
ACORN + ContrAgent (checked identical to RV1/vendor and to the pinned commits, results/gates/
vendor.json). Nothing is written into P1. The episode is P1's ``oracle_episode`` with policy
SEQ (one reference call per model turn, ACORN condition "acorn", as P1 ran it), except that the
Controller is built here with one extra pre-execution hook (P1 builds it the same way,
harness.py:80-118). The hook runs before every executed call, symbolic ones included, at the
controller state before that call, and times on that state:

  verify      Controller.verify(action, state)                 (SymbolicController.validate)
  admissible  Controller.mask(all registered tools, state)     (admissible_actions), with the
              probe cache and the tracer swapped out for the timed calls only, so every rep is
              an uncached probe and nothing is logged into the episode's trace.

Both are read-only on the controller, so the reps reuse the state.

    python -I -B scripts/part_a_acorn.py --reps 30 --warmup 3 --out results/<dir>/part_a_acorn.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

RV1 = Path(__file__).resolve().parents[1]
P1 = RV1.parent / "P1_parallel_tool_calls"
sys.path.insert(0, str(P1 / "scripts"))
sys.path.append(str(RV1 / "scripts"))  # after P1's, so P1's ``common`` wins
import common as p1c  # noqa: E402  (P1's)
import harness as H  # noqa: E402  (P1's)
import timing as TM  # noqa: E402  (RV1's)

REF_CELL = "8b_STABLE_native_far_cuda"
ID_FIELDS = ["valid", "n", "rounds", "round_tools", "ok", "status", "blocked", "left", "symbolic_steps", "proc_clean"]


def run_timed(domain, row, model, reps, warmup, rows, meta):
    """harness.run_hooked (P1) plus the timing pre-hook."""
    import acorn.agent as agent_mod
    from acorn.cache import ResidualPolicyCache
    from acorn.controller import Controller
    from acorn.decisions import DecisionKind
    from acorn.tracing import Tracer

    dom, pack = H.load_domain(domain)
    session = H.Session()
    model.session = session
    orig = agent_mod.iterate

    def iterate(task, **kw):
        ctl = Controller(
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
                {"tool": action.tool, "args": dict(action.args), "ok": result.ok, "output": result.output}))
        names = ctl.tool_names
        sym = ctl.symbolic

        def pre(action):
            state = session.state()
            t = len(sym.events)
            saved = (sym.tracer, sym.probe_cache)
            sym.tracer, sym.probe_cache = Tracer(), None
            copies = []

            def with_copy():
                # cache on, "as the adapter runs": a copy of the episode's own probe cache as it
                # stands before this call (the episode's cache itself is never touched)
                from acorn.cache import ResidualPolicyCache

                cp = ResidualPolicyCache(max_entries=saved[1].max_entries, _store=dict(saved[1]._store))
                sym.probe_cache = cp
                copies.append(cp)
                return None

            try:
                sv, rv = TM.measure(lambda: None, lambda _: ctl.verify(action, state), reps, warmup)
                sa, ra = TM.measure(lambda: None, lambda _: ctl.mask(names, state), reps, warmup)
                sc, rc = ([], [])
                if saved[1] is not None and reps:
                    sc, rc = TM.measure(with_copy, lambda _: ctl.mask(names, state), reps, warmup)
                    sym.probe_cache = None
            finally:
                sym.tracer, sym.probe_cache = saved
            timed = copies[warmup:] if copies else []
            cache_col = {"admissible_cache_on": TM.stats(sc) if sc else None,
                         "cache_on_hit_share": (sum(c.hits for c in timed) / max(1, sum(c.hits + c.misses for c in timed)))
                         if timed else None,
                         "cache_on_same_set": all(x == ra[0] for x in rc) if rc and ra else None,
                         "admissible_cache_on_samples_ns": sc}
            rows.append({**meta, "T": t, "tool": action.tool, "n_tools": len(names),
                         "n_contracts": len(sym.contracts.contracts),
                         "n_args_dependent": sum(c.args_dependent for c in sym.contracts.contracts),
                         "n_fact_predicates": len(sym.contracts.fact_predicates),
                         "n_obligation_specs": len(sym.contracts.obligations),
                         "verify": TM.stats(sv) if reps else None, "admissible": TM.stats(sa) if reps else None,
                         "verify_allow": all(d.kind is DecisionKind.ALLOW for d in rv) if reps else
                         ctl.verify(action, state).kind is DecisionKind.ALLOW,
                         "admissible_has_tool": all(action.tool in a for a in ra) if reps else None,
                         "n_admissible": len(ra[0]) if reps else None,
                         "verify_samples_ns": sv, "admissible_samples_ns": sa, **cache_col})

        ctl.executor.pre_hooks.append(pre)
        session.ctl, session.flow = ctl, kw.get("flow")
        return orig(task, controller=ctl, **kw)

    agent_mod.iterate = iterate
    try:
        submitted, result = dom.run_row(lambda: model, pack, row, condition="acorn",
                                        probe_cache=ResidualPolicyCache(), mask_granularity="step")
    finally:
        agent_mod.iterate = orig
    return submitted, result, session


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=30)
    ap.add_argument("--warmup", type=int, default=3)
    ap.add_argument("--limit", type=int, default=None, help="episodes per domain (pilot)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    p1c.check_vendor()
    t_start = time.time()
    refs = p1c.read_jsonl(P1 / "results" / "replay" / f"{REF_CELL}.jsonl")
    logged = {(r["domain"], r["key"]): r for r in p1c.read_jsonl(P1 / "results" / "oracle.jsonl")
              if r["policy"] == "SEQ" and r["ref_cell"] == REF_CELL}
    per_dom: dict[str, int] = {}
    rows, gate = [], []
    for ep in refs:
        d = ep["domain"]
        if a.limit is not None and per_dom.get(d, 0) >= a.limit:
            continue
        per_dom[d] = per_dom.get(d, 0) + 1
        dom, pack = H.load_domain(d)
        row = pack.row(ep["key"])
        graph = H.domain_graph(d)
        model = H.OracleModel(ep["reference_calls"], "SEQ", graph, order="fwd", tag=f"{d}-{ep['key']}")
        ep_rows: list[dict] = []
        submitted, result, session = run_timed(d, row, model, a.reps, a.warmup, ep_rows,
                                               {"domain": d, "key": ep["key"]})
        rec = H.episode_record(d, row, submitted, result)
        audit = rec["audit"] or {}
        replay = {"valid": bool(rec["ok"] and audit.get("proc_clean") and rec["blocked"] == 0 and not model.remaining
                                and rec["status"] == "completed" and not rec["unknown_called"]),
                  "n": len(ep["reference_calls"]) - len(model.remaining) + rec["symbolic_steps"],
                  "rounds": len(model.rounds) + rec["symbolic_steps"], "round_tools": model.rounds,
                  "ok": rec["ok"], "status": rec["status"], "blocked": rec["blocked"], "left": len(model.remaining),
                  "symbolic_steps": rec["symbolic_steps"], "proc_clean": audit.get("proc_clean")}
        want = logged[(d, ep["key"])]
        diffs = [f for f in ID_FIELDS if replay[f] != want[f]]
        bad_verify = [r["T"] for r in ep_rows if not r["verify_allow"]]
        gate.append({"domain": d, "key": ep["key"], "identity_diffs": diffs, "verify_not_allow_at": bad_verify,
                     "positions": len(ep_rows),
                     "admissible_missing_tool_at": [r["T"] for r in ep_rows if r["admissible_has_tool"] is False]})
        rows += ep_rows
        print(f"{d:28s} {ep['key']}: {len(ep_rows)} positions, identity diffs {diffs}, verify!=ALLOW {bad_verify}",
              flush=True)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    passed = all(not g["identity_diffs"] and not g["verify_not_allow_at"] for g in gate)
    summary = {"G2_acorn_PASS": passed, "episodes": len(gate), "positions": len(rows),
               "identity_fail": sum(bool(g["identity_diffs"]) for g in gate),
               "verify_not_allow": sum(len(g["verify_not_allow_at"]) for g in gate),
               "admissible_missing_tool": sum(len(g["admissible_missing_tool_at"]) for g in gate),
               "reps": a.reps, "warmup": a.warmup, "seconds": time.time() - t_start, "episodes_detail": gate}
    out.with_name(out.stem + "_g2.json").write_text(json.dumps(summary, indent=1))
    print(f"G2 (ACORN) {'PASS' if passed else 'FAIL'}: {len(gate)} episodes, {len(rows)} positions, "
          f"{summary['seconds']:.0f} s")


if __name__ == "__main__":
    main()
