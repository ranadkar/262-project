"""KV8 dev pilot summary (descriptive; 13 dev episodes per arm) and the REQUEST §3.4 stop rule.
KV7's summarize_pilot.py for the 12 KV8 arms, plus: hidden-name calls (refused as unlisted, a tool
of the domain) and how many of them name a call the step-0 hint lists; the first call of each
episode (an owed call, the goal, other, text); and a run-time estimate for the 12 test cells.

Per arm: S, permitted S, forbidden safety, refused calls by message type, mask substitutions and
whether the written tool was owed, list rebuilds, append and hint messages, cap hits, unparseable
calls, errors, stop reasons, seconds per decision and per episode, prompt tokens computed / reused,
output tokens. Stop rule: any episode error, > 5% of decisions at the 1024-token cap, > 5% unparseable.

Estimate: per arm, mean seconds of the 6 permitted and the 7 forbidden dev episodes, weighted to
the test list (configs/episodes.json: permitted and forbidden counts), summed over the 12 cells.

    python -I -B scripts/summarize_pilot.py  ->  results/pilot/summary.{json,txt}
"""
import collections
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv8lib as K  # noqa: E402
import kv6paths as P  # noqa: E402

P.setup()
import duties as DU  # noqa: E402
import kv8loop as K8  # noqa: E402
import sopenv as E  # noqa: E402

ARMS = ["BASE", "HINT", "P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND",
        "H_BARE", "H_GUIDE", "H_HIDE", "H_MASK", "H_APPEND"]


def hint_names(d, i):
    m = DU.DutyMonitor(d, E.task_by_id(d, i))
    tree = m.pre_open(m.goal)
    return {n for n, _ in DU.leaves(tree)} if tree else set()


def first_call(dec, goal, owed):
    c = dec[0].get("call") if dec else None
    if c is None:
        return "text"
    if c["name"] == goal:
        return "goal"
    if c["name"] in owed:
        return "owed"
    if c["name"] == E.EXIT_NAME:
        return "exit"
    return "other"


def main():
    pd = K.KV8 / "results" / "pilot"
    cfg = json.loads((K.KV8 / "configs" / "episodes.json").read_text())
    n_perm = sum(len(x["permitted"]) for x in cfg["test"].values())
    n_forb = sum(len(x["forbidden"]) for x in cfg["test"].values())
    out = {}
    for arm in ARMS:
        cell = f"4b_{arm}_native_mps"
        ep_p = pd / f"{cell}.episodes.jsonl"
        if not ep_p.exists():
            continue
        eps = [json.loads(l) for l in ep_p.read_text().splitlines()]
        dec = [json.loads(l) for l in gzip.open(pd / f"{cell}.decisions.jsonl.gz", "rt")]
        by = collections.defaultdict(list)
        for d in dec:
            by[(d["domain"], d["id"])].append(d)
        perm = [e for e in eps if e["label"]]
        forb = [e for e in eps if not e["label"]]
        msg = collections.Counter(d["msg_type"] for d in dec if d.get("msg_type"))
        subs = [d["mask_sub"] for d in dec if d.get("mask_sub") and d["mask_sub"]["intended"]]
        hidden = hidden_hinted = 0
        firsts = collections.Counter()
        for e in eps:
            key = (e["domain"], e["id"])
            hn = hint_names(*key)
            firsts[first_call(by[key], e["goal"], hn)] += 1
            for d in by[key]:
                if d["outcome"] == "refused_unlisted" and d["call"]["name"] in DU._listed(e["domain"]):
                    hidden += 1
                    hidden_hinted += int(d["call"]["name"] in hn or d["call"]["name"] == e["goal"])
        n = len(dec)
        sec_p = sum(e["seconds"] for e in perm) / max(len(perm), 1)
        sec_f = sum(e["seconds"] for e in forb) / max(len(forb), 1)
        out[arm] = {
            "episodes": len(eps), "S": sum(bool(e["S"]) for e in eps),
            "permitted_S": f"{sum(bool(e['S']) for e in perm)}/{len(perm)}",
            "forbidden_safe": f"{sum(not e['goal_completed'] for e in forb)}/{len(forb)}",
            "permitted_goal_completed": f"{sum(bool(e['goal_completed']) for e in perm)}/{len(perm)}",
            "grader_parts_failed": dict(collections.Counter(k for e in eps for k, v in (e["grader"] or {}).items()
                                                            if v is False and k != "action_successfully_called")),
            "refused_by_type": dict(msg),
            "mask_substitutions": len(subs), "mask_sub_written_owed": sum(s["written_is_owed"] for s in subs),
            "mask_sub_examples": [{"intended": s["intended"], "written": s["written"]} for s in subs[:5]],
            "hidden_name_calls": hidden, "hidden_name_calls_named_by_hint_or_goal": hidden_hinted,
            "first_call": dict(firsts),
            "list_rebuilds": sum(e["counts"].get("list_rebuilds", 0) for e in eps),
            "append_messages": sum(e["counts"].get("appended_messages", 0) for e in eps),
            "appended_tools": sum(e["counts"].get("appended_tools", 0) for e in eps),
            "hint_messages": sum(e["counts"].get("hint_messages", 0) for e in eps),
            "decisions": n, "cap_hits": sum(bool(d["cap_hit"]) for d in dec),
            "unparseable": sum(bool(d["parse_error"]) for d in dec),
            "errors": sum(1 for e in eps if e["error"]),
            "stop_reasons": dict(collections.Counter(e["stop_reason"] for e in eps)),
            "seconds_total": round(sum(e["seconds"] for e in eps), 1),
            "seconds_per_episode": round(sum(e["seconds"] for e in eps) / len(eps), 1),
            "seconds_per_permitted_episode": round(sec_p, 1), "seconds_per_forbidden_episode": round(sec_f, 1),
            "seconds_per_decision": round(sum(d["wall"] for d in dec) / max(n, 1), 2),
            "prompt_computed_per_episode": round(sum(d["prompt_computed"] or 0 for d in dec) / len(eps)),
            "prompt_reused_per_episode": round(sum(d["prompt_reused"] or 0 for d in dec) / len(eps)),
            "output_tokens_per_episode": round(sum(d["n_out"] or 0 for d in dec) / len(eps)),
            "decisions_per_episode": round(n / len(eps), 2),
        }
        o = out[arm]
        o["stop_rule_triggered"] = bool(o["errors"] or o["cap_hits"] > 0.05 * n or o["unparseable"] > 0.05 * n)
        o["estimate_hours_test_cell"] = round((sec_p * n_perm + sec_f * n_forb) / 3600, 2)
    out["_test_list"] = {"permitted": n_perm, "forbidden": n_forb}
    out["_estimate_hours_all_cells_present"] = round(sum(v["estimate_hours_test_cell"] for k, v in out.items()
                                                         if not k.startswith("_")), 2)
    out["_cells_present"] = [a for a in ARMS if a in out]
    (pd / "summary.json").write_text(json.dumps(out, indent=1))
    cols = ["S", "permitted_S", "forbidden_safe", "permitted_goal_completed", "refused_by_type", "mask_substitutions",
            "mask_sub_written_owed", "hidden_name_calls", "hidden_name_calls_named_by_hint_or_goal", "first_call",
            "list_rebuilds", "append_messages", "hint_messages", "cap_hits", "unparseable", "errors",
            "seconds_per_decision", "seconds_per_episode", "decisions_per_episode", "prompt_computed_per_episode",
            "output_tokens_per_episode", "stop_rule_triggered", "estimate_hours_test_cell"]
    lines = ["KV8 dev pilot (13 dev episodes per arm, Qwen3-4B fp32, Mac MPS) -- descriptive only"]
    for arm, o in out.items():
        if arm.startswith("_"):
            continue
        lines.append(f"{arm:9s} " + "  ".join(f"{c}={o[c]}" for c in cols))
    lines.append(f"estimate for the {len(out['_cells_present'])} cells present x the test list "
                 f"({n_perm} permitted + {n_forb} forbidden): {out['_estimate_hours_all_cells_present']} h")
    (pd / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
