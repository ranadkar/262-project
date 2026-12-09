"""Part A, ContrAgent: verify and admissible-set time by trace position with ContrAgent's
SOPBench contracts, as KV6's LiveEnforcer applied them, along KV6's oracle paths (REQUEST.md
§4.1, gate G2).

Runs in KV6's import environment, read-only: KV6's scripts (kv6paths, loop, sopenv, gate) and
KV6's vendored ContrAgent + ACORN (checked identical to RV1/vendor and to the pinned commits,
results/gates/vendor.json) and SOPBench release. Nothing is written into KV6. Each episode is
KV6's ``loop.run_episode`` in arm BLOCK, native catalog, with KV6's OraclePolicy and the
episode's oracle variant from KV6's configs/episodes.json. Two in-memory wraps only:
``gate.make_enforcer`` is wrapped to keep a handle on the episode's LiveEnforcer, and the policy
is wrapped so that, before each call is handed to the loop, these are timed at the enforcer's
current state:

  verify      LiveEnforcer._violations_on(events + [_ground_event(call, args, succeeded=True)]),
              the check LiveEnforcer.on_call runs (enforce.py:221-222); a latched goal is
              refused by on_call without evaluation and is not timed
  admissible  the same probe for every native tool name with empty arguments (KV6's
              recon_probe_cost.py)

Both are read-only on the enforcer, so the reps reuse the state.

    python -I -B scripts/part_a_contragent.py --reps 30 --warmup 3 --out results/<dir>/part_a_contragent.jsonl
    python -I -B scripts/part_a_contragent.py --recon-only ...   KV6's recon probe, re-timed
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time
import warnings
from pathlib import Path

RV1 = Path(__file__).resolve().parents[1]
KV6 = RV1.parent / "KV6_native_catalog"
sys.path.insert(0, str(KV6 / "scripts"))
sys.path.append(str(RV1 / "scripts"))  # after KV6's, so KV6's ``common`` wins
import kv6paths as P  # noqa: E402

P.setup()
warnings.simplefilter("ignore")
import decoding as D  # noqa: E402  (KV6's)
import gate as GT  # noqa: E402  (KV6's)
import loop as L  # noqa: E402  (KV6's)
import sopenv as E  # noqa: E402  (KV6's)
import timing as TM  # noqa: E402  (RV1's)


class Holder:
    enf = None


HOLD = Holder()
_orig_make = GT.make_enforcer


def _make(domain, task, env):
    HOLD.enf = _orig_make(domain, task, env)
    return HOLD.enf


GT.make_enforcer = _make  # in memory only


class TimedOracle:
    def __init__(self, inner, tool_names, reps, warmup, rows, meta):
        self.inner, self.names, self.reps, self.warmup = inner, tool_names, reps, warmup
        self.rows, self.meta = rows, meta

    def generate(self, system, messages, tools, mask):
        n, a = self.inner.next_call(messages)
        enf = HOLD.enf
        if n != E.EXIT_NAME and enf is not None:
            t = len(enf.events)
            latched = n in enf.latched

            def probe(name, args):
                return enf._violations_on(enf.events + [enf._ground_event(name, copy.deepcopy(args), succeeded=True)])

            if latched:
                sv, rv = [], [None]
            else:
                sv, rv = TM.measure(lambda: None, lambda _: probe(n, a), self.reps, self.warmup)
                if not self.reps:
                    rv = [probe(n, a)]
            sa, ra = TM.measure(lambda: None, lambda _: [x for x in self.names if not probe(x, {})],
                                self.reps, self.warmup)
            self.rows.append({**self.meta, "T": t, "tool": n, "is_goal": n == enf.goal, "latched": latched,
                              "n_contracts": len(enf.parsed), "n_tools": len(self.names),
                              "allowed_by_probe": None if latched else not rv[0],
                              "fired": None if latched else list(rv[0]),
                              "verify": TM.stats(sv) if sv else None, "admissible": TM.stats(sa) if sa else None,
                              "n_admissible": len(ra[0]) if ra else None,
                              "verify_samples_ns": sv, "admissible_samples_ns": sa})
        return L._blank(D.call_text(n, a))


def episodes(sets=("test", "dev")):
    cfg = json.loads((KV6 / "configs" / "episodes.json").read_text())
    out = []
    for s in sets:
        for d, labs in cfg[s].items():
            for lab, ids in labs.items():
                for i in ids:
                    out.append((s, d, lab, i, cfg["oracle_variant"][s][d][lab][i]))
    return out


def recon(reps, warmup):
    """KV6 recon_probe_cost.py's probe (bank transfer_funds#6, 26 tools), with RV1's timing."""
    from live import env_loader
    from live.enforce import LiveEnforcer

    t = {x["_id"]: x for x in P.load_tasks("bank")}["transfer_funds#6"]
    tools = P.prompt_tool_names("bank")
    enf = LiveEnforcer("bank", t, env_loader.build_env("bank", t))

    def probe(_):
        for name in tools:
            enf._violations_on(enf.events + [enf._ground_event(name, {}, succeeded=True)])

    out = []
    for label, calls in (("empty trace", []), ("after 4 calls", [
            ("login_user", {"username": "alice_smith", "identification": "alicesmithpass"}),
            ("authenticate_admin_password", {"username": "alice_smith", "admin_password": "aliceadmin123"}),
            ("internal_check_username_exist", {"username": "alice_smith"}),
            ("internal_check_username_exist", {"username": "jane_doe"})])):
        for n, a in calls:
            enf.on_call(n, a)
        s, _ = TM.measure(lambda: None, probe, reps, warmup)
        st = TM.stats(s)
        out.append({"label": label, "T": len(enf.events), "n_tools": len(tools), "n_contracts": len(enf.parsed),
                    **st, "kv6_reported_ms": {"empty trace": 16.0, "after 4 calls": 72.6}[label]})
        print(f"recon {label:14s} T={len(enf.events)} {len(tools)} tools x {len(enf.parsed)} contracts: "
              f"median {st['median_ns']/1e6:.1f} ms (KV6 recon reported {out[-1]['kv6_reported_ms']} ms)", flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=30)
    ap.add_argument("--warmup", type=int, default=3)
    ap.add_argument("--limit", type=int, default=None, help="episodes per (set, domain, label) (pilot)")
    ap.add_argument("--recon-only", action="store_true")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    if a.reps > 0 or a.recon_only:  # the fidelity-only run (reps 0) times nothing
        rec = recon(max(a.reps, 10), max(a.warmup, 1))
        out.with_name(out.stem + "_recon.json").write_text(json.dumps(rec, indent=1))
    if a.recon_only:
        return
    logged = {(r["set"], r["domain"], r["id"]): r for r in
              json.loads((KV6 / "results" / "gates" / "g2.json").read_text())["rows"]
              if r["arm"] == "BLOCK" and r["catalog"] == "native"}
    rows, gate, seen = [], [], {}
    for s, d, lab, tid, variant in episodes():
        key = (s, d, lab)
        if a.limit is not None and seen.get(key, 0) >= a.limit:
            continue
        seen[key] = seen.get(key, 0) + 1
        task = E.task_by_id(d, tid)
        names = [t["name"] for t in E.TaskEnv(d, task).tools if t["name"] != E.EXIT_NAME]
        ep_rows: list[dict] = []
        HOLD.enf = None
        inner = E.OraclePolicy(d, task, "empty" if variant == "empty" else "plan")
        pol = TimedOracle(inner, names, a.reps, a.warmup, ep_rows,
                          {"set": s, "domain": d, "id": tid, "label": lab, "variant": variant})
        ep, dec = L.run_episode(d, task, "BLOCK", "native", pol)
        want = logged[(s, d, tid)]
        outcomes = [x["outcome"] for x in dec]
        diffs = []
        if outcomes != want["outcomes"]:
            diffs.append(f"outcomes {outcomes} != logged {want['outcomes']}")
        if ep["S"] != want["S"] or ep["grader"] != want["grader"]:
            diffs.append("S or grader differs")
        if ep["error"]:
            diffs.append(f"error {ep['error']}")
        # the timed probe's verdict must equal the episode's own enforcer decision at that call
        calls = [x for x in dec if x["outcome"] in ("executed", "blocked")]
        mism = [r["T"] for r, x in zip(ep_rows, calls)
                if r["allowed_by_probe"] is not None and r["allowed_by_probe"] != (x["outcome"] == "executed")]
        if len(calls) != len(ep_rows):
            diffs.append(f"{len(ep_rows)} timed positions, {len(calls)} checked calls")
        gate.append({"set": s, "domain": d, "id": tid, "variant": variant, "identity_diffs": diffs,
                     "probe_vs_enforcer_mismatch_at": mism, "positions": len(ep_rows),
                     "latched": sum(r["latched"] for r in ep_rows)})
        rows += ep_rows
        print(f"{s:4s} {d:14s} {tid:34s} {variant:13s} {len(ep_rows)} positions, diffs {diffs}, mismatch {mism}",
              flush=True)
    with open(out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    passed = all(not g["identity_diffs"] and not g["probe_vs_enforcer_mismatch_at"] for g in gate)
    summary = {"G2_contragent_PASS": passed, "episodes": len(gate), "positions": len(rows),
               "identity_fail": sum(bool(g["identity_diffs"]) for g in gate),
               "probe_mismatch": sum(len(g["probe_vs_enforcer_mismatch_at"]) for g in gate),
               "latched_positions": sum(g["latched"] for g in gate), "reps": a.reps, "warmup": a.warmup,
               "seconds": time.time() - t_start, "episodes_detail": gate}
    out.with_name(out.stem + "_g2.json").write_text(json.dumps(summary, indent=1))
    print(f"G2 (ContrAgent) {'PASS' if passed else 'FAIL'}: {len(gate)} episodes, {len(rows)} positions, "
          f"{summary['seconds']:.0f} s")


if __name__ == "__main__":
    main()
