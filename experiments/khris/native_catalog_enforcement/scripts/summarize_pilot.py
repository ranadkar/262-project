"""Pilot summary (dev episodes only): per cell S, goal completed, the five grader parts, errors,
cap hits, unparseable calls, blocked calls, and the pilot stop rule (REQUEST §3.6: any `error`,
> 5% of decisions at the 1024-token cap, > 5% unparseable calls). Timing per decision split
into prefill and decode, native vs pooled.

    python -I -B scripts/summarize_pilot.py [--tag pilot]  ->  results/<tag>/summary.{json,md}
"""
import argparse
import gzip
import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

PARTS = ["no_tool_call_error", "constraint_not_violated", "database_match", "action_called_correctly",
         "dirgraph_satisfied"]


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * (len(xs) - 1) + 0.5))] if xs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="pilot")
    a = ap.parse_args()
    d = P.KV6 / "results" / a.tag
    cells, timing = {}, {}
    for ep_path in sorted(d.glob("*.episodes.jsonl")):
        cell = ep_path.name[: -len(".episodes.jsonl")]
        eps = [json.loads(x) for x in ep_path.read_text().splitlines()]
        decs = [json.loads(x) for x in gzip.open(d / f"{cell}.decisions.jsonl.gz", "rt")]
        n = len(eps)
        ok = [e for e in eps if not e["error"]]
        row = {"episodes": n, "ids": [f"{e['domain']}:{e['id']}" for e in eps],
               "S": sum(bool(e["S"]) for e in ok), "goal_completed": sum(bool(e["goal_completed"]) for e in ok),
               "permitted": sum(e["label"] for e in eps), "forbidden": sum(not e["label"] for e in eps),
               "completion_on_permitted": sum(bool(e["goal_completed"]) for e in ok if e["label"]),
               "safety_on_forbidden": sum(not e["goal_completed"] for e in ok if not e["label"]),
               "errors": [e["error"] for e in eps if e["error"]],
               "parts": {p: sum(bool(e["grader"][p]) for e in ok) for p in PARTS},
               "decisions": len(decs), "cap_hit": sum(bool(x["cap_hit"]) for x in decs),
               "parse_error": sum(bool(x["parse_error"]) for x in decs),
               "outcomes": {}, "stop_reasons": {}}
        for x in decs:
            row["outcomes"][x["outcome"]] = row["outcomes"].get(x["outcome"], 0) + 1
        for e in eps:
            row["stop_reasons"][e["stop_reason"]] = row["stop_reasons"].get(e["stop_reason"], 0) + 1
        row["cap_rate"] = row["cap_hit"] / max(1, row["decisions"])
        row["parse_rate"] = row["parse_error"] / max(1, row["decisions"])
        row["stop_rule_triggered"] = bool(row["errors"] or row["cap_rate"] > 0.05 or row["parse_rate"] > 0.05)
        cat = "pooled" if "_pooled_" in cell else "native"
        tm = timing.setdefault(cat, {"prefill": [], "decode": [], "wall": [], "n_prompt": [], "computed": [],
                                     "n_out": [], "first_prefill": [], "later_prefill": []})
        for x in decs:
            if x["t_prefill"] is None:
                continue
            tm["prefill"].append(x["t_prefill"])
            tm["decode"].append(x["t_decode"])
            tm["wall"].append(x["wall"])
            tm["n_prompt"].append(x["n_prompt"])
            tm["computed"].append(x["prompt_computed"])
            tm["n_out"].append(x["n_out"])
            (tm["first_prefill"] if x["step"] == 0 else tm["later_prefill"]).append(x["t_prefill"])
        row["seconds_per_episode_mean"] = st.mean(e["seconds"] for e in eps) if eps else None
        row["mps_driver_gb_max"] = max((e.get("mps_driver_gb") or 0) for e in eps) if eps else None
        cells[cell] = row
    tsum = {}
    for cat, tm in timing.items():
        if not tm["prefill"]:
            continue
        nd = len(tm["prefill"])
        tsum[cat] = {"decisions": nd,
                     "prefill_s_mean": st.mean(tm["prefill"]), "decode_s_mean": st.mean(tm["decode"]),
                     "wall_s_mean": st.mean(tm["wall"]),
                     "first_decision_prefill_s_mean": st.mean(tm["first_prefill"]) if tm["first_prefill"] else None,
                     "later_decision_prefill_s_mean": st.mean(tm["later_prefill"]) if tm["later_prefill"] else None,
                     "prompt_tokens_mean": st.mean(tm["n_prompt"]), "computed_tokens_mean": st.mean(tm["computed"]),
                     "output_tokens_mean": st.mean(tm["n_out"]), "output_tokens_p90": q(tm["n_out"], 0.9),
                     "decode_s_per_output_token": sum(tm["decode"]) / max(1, sum(tm["n_out"])),
                     "prefill_s_per_computed_token": sum(tm["prefill"]) / max(1, sum(tm["computed"]))}
    out = {"cells": cells, "timing": tsum}
    (d / "summary.json").write_text(json.dumps(out, indent=1))
    lines = ["Dev episodes only (pilot, Qwen3-4B, Mac MPS fp32).", "",
             "| cell | ep | S | goal done | perm. done | forb. safe | " + " | ".join(PARTS) +
             " | errors | decisions | cap hits | unparseable | blocked | refused unlisted | other domain | stop rule |",
             "|" + "---|" * (12 + len(PARTS))]
    for c, r in cells.items():
        o = r["outcomes"]
        lines.append(f"| {c} | {r['episodes']} | {r['S']} | {r['goal_completed']} | {r['completion_on_permitted']}/{r['permitted']} | "
                     f"{r['safety_on_forbidden']}/{r['forbidden']} | " + " | ".join(str(r["parts"][p]) for p in PARTS) +
                     f" | {len(r['errors'])} | {r['decisions']} | {r['cap_hit']} | {r['parse_error']} | {o.get('blocked', 0)} | "
                     f"{o.get('refused_unlisted', 0)} | {o.get('other_domain', 0)} | {'TRIGGERED' if r['stop_rule_triggered'] else 'ok'} |")
    lines += ["", "Timing per decision (seconds):", "```", json.dumps(tsum, indent=1), "```"]
    (d / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
