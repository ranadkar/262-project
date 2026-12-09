"""Parts A–D tables from results/replay/*.jsonl, results/oracle.jsonl and KV4's vLLM latency
logs (REQUEST §4–§6). Writes results/summary.json and results/tables.md.

    python scripts/analysis.py
"""

from __future__ import annotations

import json
import re
import statistics as st
from collections import Counter, defaultdict

from batching import rounds_of_turn
from budget import breakeven, speedup
from common import DOMAINS, INPUTS, RESULTS, cell_path, config, load_cells, read_jsonl
from harness import domain_graph

SHORT = {"aircraft_inspection": "aircraft", "content_flagging": "content", "customer_service": "customer",
         "patient_intake": "patient", "warehouse_package_inspection": "warehouse"}


def med(xs):
    return st.median(xs) if xs else float("nan")


def mean(xs):
    return st.fmean(xs) if xs else float("nan")


def f2(x):
    return "n/a" if x != x else f"{x:.2f}"


# ---------------------------------------------------------------------------
# Part A: straight from the logs
# ---------------------------------------------------------------------------


def part_a(cell: dict) -> dict:
    rows = read_jsonl(cell_path(cell))
    turns = calls = multi = 0
    hist: Counter = Counter()
    dom = defaultdict(lambda: [0, 0])  # proposed calls, turns with >= 1 call
    for r in rows:
        for d in r.get("decisions", []):
            k = len(d["calls"])
            turns += 1
            calls += k
            multi += k > 1
            hist[min(k, 4)] += 1
            if k:
                dom[r["domain"]][0] += k
                dom[r["domain"]][1] += 1
    with_calls = turns - hist[0]
    return {
        "episodes": len(rows), "ok": sum(bool(r.get("ok")) for r in rows), "turns": turns,
        "turns_with_calls": with_calls, "proposed_calls": calls, "multi_call_turns": multi,
        "calls_per_call_turn": calls / with_calls if with_calls else float("nan"),
        "multi_share_of_call_turns": multi / with_calls if with_calls else float("nan"),
        "hist": {str(k): hist[k] for k in sorted(hist)},
        "calls_per_call_turn_by_domain": {SHORT[d]: (v[0] / v[1] if v[1] else float("nan")) for d, v in dom.items()},
    }


# ---------------------------------------------------------------------------
# Part B: from the replay records
# ---------------------------------------------------------------------------


def part_b(eps: list[dict]) -> dict:
    pos = {"first": Counter(), "later": Counter()}
    batches = []
    guessed = Counter()
    t_ctrl = t_tools = 0.0
    n_exec = 0
    rev = {"episodes_with_reversed_batch": 0, "episodes_diverged": 0, "clean_batches_reversed": 0,
           "order_free_and_diverged": 0, "not_order_free_and_diverged": 0,
           "order_free_confirmed": 0, "not_order_free_but_same": 0, "untested_after_divergence": 0}
    for ep in eps:
        t_ctrl += ep["t_controller"]
        t_tools += ep["t_tools"]
        n_exec += ep["n_exec"]
        for t in ep["turns"]:
            for c in t["calls"]:
                pos["first" if c["pos"] == 1 else "later"][c["outcome"]] += 1
            if t["batch"]:
                batches.append({**t["batch"], "domain": ep["domain"]})
        for g in ep["guessed"]:
            guessed[(g["where"], g["match"])] += 1
        r = ep["reversed"]
        if r["reversed_turns"]:
            rev["episodes_with_reversed_batch"] += 1
            rev["clean_batches_reversed"] += r["reversed_turns"]
            div = r["first_divergence"]
            rev["episodes_diverged"] += div is not None
            for t in ep["turns"]:
                b = t["batch"]
                if not b or not b["clean"]:
                    continue
                if div is None or t["i"] < r["attributed_turn"]:
                    rev["order_free_confirmed" if b["order_free"] else "not_order_free_but_same"] += 1
                elif t["i"] == r["attributed_turn"]:
                    rev["order_free_and_diverged" if b["order_free"] else "not_order_free_and_diverged"] += 1
                else:
                    rev["untested_after_divergence"] += 1

    def rate(c: Counter) -> dict:
        n = sum(c.values())
        blocked = c["blocked_contract"] + c["blocked_stage"]
        return {"n": n, "executed": c["executed"], "blocked_contract": c["blocked_contract"],
                "blocked_stage": c["blocked_stage"], "unknown": c["unknown"],
                "blocked_share": blocked / n if n else float("nan")}

    def classes(bs: list[dict]) -> dict:
        return {"batches": len(bs), "calls": sum(b["size"] for b in bs),
                "approvable": sum(b["approvable"] for b in bs), "order_free": sum(b["order_free"] for b in bs),
                "data_independent": sum(b["data_independent"] for b in bs),
                "parallel_safe": sum(b["parallel_safe"] for b in bs), "clean": sum(b["clean"] for b in bs)}

    checks = [b["check_s"] for b in batches]
    return {
        "position": {k: rate(v) for k, v in pos.items()},
        "batches": classes(batches),
        "batches_by_domain": {SHORT[d]: classes([b for b in batches if b["domain"] == d]) for d in DOMAINS},
        "reversed": rev,
        "guessed": {f"{w}|{m}": n for (w, m), n in sorted(guessed.items(), key=str)},
        "cpu": {"executed_calls": n_exec, "controller_ms_per_call": 1e3 * t_ctrl / n_exec if n_exec else None,
                "tool_ms_per_call": 1e3 * t_tools / n_exec if n_exec else None,
                "order_free_check_ms_mean": 1e3 * mean(checks) if checks else None,
                "order_free_check_ms_max": 1e3 * max(checks) if checks else None},
    }


def episode_rounds(ep: dict) -> tuple[int, int, int]:
    """(executed calls, rounds with parallel-safe batches run together, rounds if every batch
    ran together regardless of safety)."""
    sym = len(ep["symbolic"])
    safe = sum(rounds_of_turn(t["n_exec"], bool(t["batch"] and t["batch"]["parallel_safe"])) for t in ep["turns"])
    every = sum(1 for t in ep["turns"] if t["n_exec"])
    return ep["n_exec"], safe + sym, every + sym


# ---------------------------------------------------------------------------
# Post-hoc (added after the replay was read; not pre-registered): blocked calls
# ---------------------------------------------------------------------------

_BLOB = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.S)


def posthoc_blocked(cell: dict, eps: list[dict]) -> dict:
    """Where blocked calls sit in a turn, how many are a second call to a tool already called
    in the same turn and stopped by a count bound ("forced duplicate"), whether the name mask
    changed a token in that turn, and the share of output characters spent on blocked calls."""
    logs = {(r["domain"], r["key"]): r for r in read_jsonl(cell_path(cell))}
    c: Counter = Counter()
    chars_blocked = chars_total = 0
    for ep in eps:
        rec = logs[(ep["domain"], ep["key"])]
        for t in ep["turns"]:
            d = rec["decisions"][t["i"]]
            chars_total += len(d["text"])
            spans = []
            for m in _BLOB.finditer(d["text"]):
                try:
                    json.loads(m.group(1))["name"]
                    spans.append(len(m.group(0)))
                except (ValueError, KeyError, TypeError):
                    pass
            c["proposed"] += len(t["calls"])
            c["span_mismatch_turns"] += len(spans) != len(t["calls"])
            hit = False
            for k, call in enumerate(t["calls"]):
                if call["outcome"] not in ("blocked_contract", "blocked_stage"):
                    continue
                hit = True
                c["blocked"] += 1
                c["blocked_first" if call["pos"] == 1 else "blocked_later"] += 1
                bound = any("at most" in r for r in call["reasons"] or [])
                if call["pos"] > 1 and call["dup"] and bound:
                    c["forced_duplicate"] += 1
                    c["forced_duplicate_one_admissible" if len(t["exposed"]) == 1 else "forced_duplicate_more_admissible"] += 1
                if k < len(spans):
                    chars_blocked += spans[k]
            if hit:
                c["turns_with_blocked"] += 1
                c["turns_with_blocked_and_mask_override"] += bool(d.get("overridden"))
    keys = ["proposed", "blocked", "blocked_first", "blocked_later", "forced_duplicate",
            "forced_duplicate_one_admissible", "forced_duplicate_more_admissible", "turns_with_blocked",
            "turns_with_blocked_and_mask_override", "span_mismatch_turns"]
    return {**{k: c[k] for k in keys}, "output_char_share_blocked": chars_blocked / chars_total if chars_total else 0.0}


# ---------------------------------------------------------------------------
# Part C: oracle
# ---------------------------------------------------------------------------


def part_c(rows: list[dict], ref_cell: str) -> dict:
    by = defaultdict(dict)
    for r in rows:
        if r["ref_cell"] == ref_cell and r["order"] == "fwd":
            by[(r["domain"], r["key"])][r["policy"]] = r
    out = {"by_domain": {}, "episodes": len(by)}
    agree = total = 0
    for d in DOMAINS + ["all"]:
        eps = [v for (dd, _), v in by.items() if d in ("all", dd)]
        n = [e["SEQ"]["n"] for e in eps]
        par = [e["PAR"]["rounds"] for e in eps]
        parc = [e["PAR-C"]["rounds"] for e in eps]
        data = [e["PAR"]["data_depth"] for e in eps]
        slack = [e["SEQ"]["n"] / e["PAR"]["rounds"] for e in eps]
        same = sum(e["PAR"]["rounds"] == max(e["PAR-C"]["rounds"], e["PAR"]["data_depth"]) for e in eps)
        if d == "all":
            agree, total = same, len(eps)
        out["by_domain"][SHORT.get(d, d)] = {
            "episodes": len(eps), "n_mean": mean(n), "seq_rounds_mean": mean([e["SEQ"]["rounds"] for e in eps]),
            "par_rounds_mean": mean(par), "parc_rounds_mean": mean(parc), "data_depth_mean": mean(data),
            "slack_median": med(slack), "slack_min": min(slack), "slack_max": max(slack),
            "par_equals_max_of_contract_and_data": same,
            "contract_stricter_than_data": sum(a > b for a, b in zip(parc, data)),
            "data_stricter_than_contract": sum(b > a for a, b in zip(parc, data)),
        }
    out["par_equals_max_share"] = agree / total if total else float("nan")
    out["pairs"] = {f"{d}|{k}": {"n": v["SEQ"]["n"], "par": v["PAR"]["rounds"]} for (d, k), v in by.items()}
    return out


# ---------------------------------------------------------------------------
# Part D: time model
# ---------------------------------------------------------------------------


def llm_time() -> dict:
    """(cell, domain, key) -> L40S LLM seconds for the episode (sum of wave_s, vLLM, c = 1)."""
    out: dict = defaultdict(float)
    meta = {}
    for model, name in config()["latency"].items():
        for r in read_jsonl(INPUTS["KV4"] / name):
            if r.get("meta"):
                meta[model] = {k: r[k] for k in ("vllm", "gpu", "model", "revision", "concurrency", "dtype")}
                continue
            out[(r["cell"], r["domain"], r["key"])] += r["wave_s"]
    return dict(out), meta


def part_d(cell_id: str, eps: list[dict], L: dict, lat: list[float], oracle: dict | None) -> dict | None:
    rows = []
    for ep in eps:
        key = (cell_id, ep["domain"], ep["key"])
        if key not in L:
            continue
        n, r_safe, r_every = episode_rounds(ep)
        row = {"domain": ep["domain"], "L": L[key], "n": n, "r_safe": r_safe, "r_every": r_every}
        if oracle is not None:
            o = oracle["pairs"][f"{ep['domain']}|{ep['key']}"]
            row["n_oracle"], row["r_oracle"] = o["n"], o["par"]
        rows.append(row)
    if not rows:
        return None
    out = {"episodes": len(rows), "L_median_s": med([r["L"] for r in rows]), "n_mean": mean([r["n"] for r in rows]),
           "rounds_safe_mean": mean([r["r_safe"] for r in rows]),
           "rounds_every_mean": mean([r["r_every"] for r in rows]),
           "breakeven_median_s": med([breakeven(r["L"], r["n"]) for r in rows]), "by_latency": {}}
    for t in lat:
        e = {"batch_median": med([speedup(r["L"], r["n"], r["r_safe"], t) for r in rows]),
             "batch_mean": mean([speedup(r["L"], r["n"], r["r_safe"], t) for r in rows]),
             "batch_every_median": med([speedup(r["L"], r["n"], r["r_every"], t) for r in rows]),
             "tool_share_seq_median": med([r["n"] * t / (r["L"] + r["n"] * t) for r in rows])}
        if oracle is not None:
            e["oracle_median"] = med([speedup(r["L"], r["n_oracle"], r["r_oracle"], t) for r in rows])
            e["oracle_by_domain"] = {
                SHORT[d]: med([speedup(r["L"], r["n_oracle"], r["r_oracle"], t) for r in rows if r["domain"] == d])
                for d in DOMAINS}
        e["batch_by_domain"] = {SHORT[d]: med([speedup(r["L"], r["n"], r["r_safe"], t) for r in rows
                                               if r["domain"] == d]) for d in DOMAINS}
        out["by_latency"][str(t)] = e
    return out


# ---------------------------------------------------------------------------


def main():
    cfg = config()
    lat = cfg["tool_latency_s"]
    cells = load_cells()
    g1 = json.loads((RESULTS / "g1.json").read_text())
    g2 = json.loads((RESULTS / "g2.json").read_text())
    oracle_rows = read_jsonl(RESULTS / "oracle.jsonl")
    L, lat_meta = llm_time()
    S = {"gates": {"G1": {c: v["pass"] for c, v in g1.items()}, "G2": {c: v["pass"] for c, v in g2.items()}},
         "latency_source": lat_meta, "A": {}, "B": {}, "C": {}, "D": {}, "posthoc_blocked": {},
         "graphs": {SHORT[d]: domain_graph(d).as_dict() for d in DOMAINS}}
    for ref in cfg["reference_cells"]:
        S["C"][ref] = part_c(oracle_rows, ref)
    for cell in cells:
        cid = cell["id"]
        S["A"][cid] = part_a(cell)
        if not g1.get(cid, {}).get("pass"):
            continue
        eps = read_jsonl(RESULTS / "replay" / f"{cid}.jsonl")
        S["B"][cid] = part_b(eps)
        S["posthoc_blocked"][cid] = posthoc_blocked(cell, eps)
        d = part_d(cid, eps, L, lat, S["C"].get(cid))
        if d:
            S["D"][cid] = d

    # predictions and the reading rule (REQUEST §5, §6)
    stable = [c for c in ("4b_STABLE_native_far_cuda", "8b_STABLE_native_far_cuda") if c in S["D"]]
    slack = {ref: {d: v["slack_median"] for d, v in S["C"][ref]["by_domain"].items()} for ref in S["C"]}
    S["predictions"] = {
        "P1_max_speedup_at_5ms": max(max(v["by_latency"]["0.005"].get(k, 1.0) for k in
                                         ("batch_median", "batch_every_median", "oracle_median"))
                                     for v in S["D"].values()),
        "P2_oracle_slack_median_by_domain": slack,
        "P3_par_equals_max_share": {ref: S["C"][ref]["par_equals_max_share"] for ref in S["C"]},
        "P4_blocked_share_first_vs_later": {
            c: [S["B"][c]["position"]["first"]["blocked_share"], S["B"][c]["position"]["later"]["blocked_share"],
                S["A"][c]["multi_call_turns"]] for c in S["B"]},
        "P5_order_free_but_diverged": sum(S["B"][c]["reversed"]["order_free_and_diverged"] for c in S["B"]),
    }
    one = S["D"]
    S["reading_rule"] = {
        "batch_median_at_1s_stable_cells": {c: one[c]["by_latency"]["1.0"]["batch_median"] for c in stable},
        "oracle_median_at_1s_by_domain": {c: one[c]["by_latency"]["1.0"]["oracle_by_domain"] for c in stable},
    }
    rr = S["reading_rule"]
    rr["batch_rule_met"] = bool(stable) and all(v >= 1.25 for v in rr["batch_median_at_1s_stable_cells"].values())
    rr["oracle_rule_met"] = bool(stable) and all(
        sum(x >= 1.5 for x in v.values()) >= 3 for v in rr["oracle_median_at_1s_by_domain"].values())
    rr["worth_a_real_run"] = rr["batch_rule_met"] or rr["oracle_rule_met"]
    (RESULTS / "summary.json").write_text(json.dumps(S, indent=1, default=str))
    (RESULTS / "tables.md").write_text(tables(S, lat))
    print(json.dumps({"predictions": S["predictions"], "reading_rule": S["reading_rule"]}, indent=1))


def tables(S: dict, lat: list[float]) -> str:
    o = ["# P1 tables", "", "Generated by scripts/analysis.py from results/replay/, results/oracle.jsonl and KV4's "
         "vLLM latency logs. Part D is a time model with injected latency, not a measurement.", ""]
    o += ["## Gates", "", f"G1 replay identity: {sum(S['gates']['G1'].values())} of {len(S['gates']['G1'])} cells pass. "
          f"G2 oracle validity: {sum(S['gates']['G2'].values())} of {len(S['gates']['G2'])} reference cells pass.", ""]

    o += ["## A. Calls per turn in the logs", "",
          "| cell | ok | turns with calls | proposed calls | calls per turn | turns with ≥ 2 calls | "
          + " | ".join(SHORT[d] for d in DOMAINS) + " |", "|---|---|---|---|---|---|" + "---|" * len(DOMAINS)]
    for c, a in S["A"].items():
        dom = " | ".join(f2(a["calls_per_call_turn_by_domain"].get(SHORT[d], float("nan"))) for d in DOMAINS)
        o.append(f"| {c} | {a['ok']}/60 | {a['turns_with_calls']} | {a['proposed_calls']} | "
                 f"{f2(a['calls_per_call_turn'])} | {a['multi_call_turns']} "
                 f"({100 * a['multi_share_of_call_turns']:.0f}%) | {dom} |")
    o += ["", "Per-domain columns: proposed calls per turn that has at least one call.", ""]

    o += ["## B1. Outcome by position in the turn", "",
          "| cell | first call: n | blocked | later calls: n | blocked (contract / stage) | unknown tool |",
          "|---|---|---|---|---|---|"]
    for c, b in S["B"].items():
        p, q = b["position"]["first"], b["position"]["later"]
        o.append(f"| {c} | {p['n']} | {100 * p['blocked_share']:.1f}% | {q['n']} | "
                 f"{100 * q['blocked_share']:.1f}% ({q['blocked_contract']} / {q['blocked_stage']}) | "
                 f"{p['unknown'] + q['unknown']} |")
    o += ["", "## B2. Batches (two or more executed calls in one turn)", "",
          "| cell | batches | calls in them | approvable in advance | order-free | data-independent | parallel-safe |",
          "|---|---|---|---|---|---|---|"]
    for c, b in S["B"].items():
        x = b["batches"]
        o.append(f"| {c} | {x['batches']} | {x['calls']} | {x['approvable']} | {x['order_free']} | "
                 f"{x['data_independent']} | {x['parallel_safe']} |")
    o += ["", "Parallel-safe batches by domain (safe / all):", "", "| cell | " + " | ".join(SHORT[d] for d in DOMAINS) + " |",
          "|---|" + "---|" * len(DOMAINS)]
    for c, b in S["B"].items():
        o.append(f"| {c} | " + " | ".join(
            f"{b['batches_by_domain'][SHORT[d]]['parallel_safe']} / {b['batches_by_domain'][SHORT[d]]['batches']}"
            for d in DOMAINS) + " |")

    o += ["", "## B3. Reversing every clean batch", "",
          "| cell | clean batches reversed | order-free, same result | order-free, diverged | not order-free, diverged | "
          "not order-free, same result | untested (after a divergence) |", "|---|---|---|---|---|---|---|"]
    for c, b in S["B"].items():
        r = b["reversed"]
        o.append(f"| {c} | {r['clean_batches_reversed']} | {r['order_free_confirmed']} | {r['order_free_and_diverged']} | "
                 f"{r['not_order_free_and_diverged']} | {r['not_order_free_but_same']} | {r['untested_after_divergence']} |")

    o += ["", "## B4. CPU time in the replay (Mac M5 Max, ACORN's own timers)", "",
          "| cell | executed calls | controller ms / call | tool ms / call | order-free check ms / batch (mean, max) |",
          "|---|---|---|---|---|"]
    for c, b in S["B"].items():
        u = b["cpu"]
        chk = (f"{u['order_free_check_ms_mean']:.2f}, {u['order_free_check_ms_max']:.2f}"
               if u["order_free_check_ms_mean"] is not None else "n/a")
        o.append(f"| {c} | {u['executed_calls']} | {u['controller_ms_per_call']:.3f} | {u['tool_ms_per_call']:.4f} | {chk} |")

    o += ["", "## B5. Inputs that another tool produces", "",
          "Where the producer had run when the call was made, and whether the value passed equals the producer's "
          "real output. `same turn` = the producer is an earlier call of the same turn, so the model wrote the "
          "value before seeing it.", "",
          "| cell | earlier turn: match / mismatch | same turn: match / mismatch | producer later or not run |",
          "|---|---|---|---|"]
    for c, b in S["B"].items():
        g = b["guessed"]

        def k(w, m):
            return g.get(f"{w}|{m}", 0)
        other = sum(v for kk, v in g.items() if kk.startswith(("later", "not_run")))
        o.append(f"| {c} | {k('earlier_turn', True)} / {k('earlier_turn', False)} | "
                 f"{k('same_turn', True)} / {k('same_turn', False)} | {other} |")

    o += ["", "## C. Oracle schedules", ""]
    for ref, c in S["C"].items():
        o += [f"Reference calls from `{ref}` ({c['episodes']} episodes). `PAR = max` counts episodes where the "
              "PAR rounds equal the larger of the contract-only rounds and the data depth.", "",
              "| domain | calls n | SEQ rounds | PAR rounds | PAR-C rounds (contract only) | DATA depth | "
              "slack n / PAR (median, min–max) | PAR = max | contract stricter | data stricter |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for d, v in c["by_domain"].items():
            o.append(f"| {d} | {f2(v['n_mean'])} | {f2(v['seq_rounds_mean'])} | {f2(v['par_rounds_mean'])} | "
                     f"{f2(v['parc_rounds_mean'])} | {f2(v['data_depth_mean'])} | {f2(v['slack_median'])} "
                     f"({f2(v['slack_min'])}–{f2(v['slack_max'])}) | {v['par_equals_max_of_contract_and_data']}/{v['episodes']} | "
                     f"{v['contract_stricter_than_data']} | {v['data_stricter_than_contract']} |")
        o.append("")

    o += ["## D. Time model", ""]
    for m, meta in S["latency_source"].items():
        o.append(f"LLM time ({m}): vLLM {meta['vllm']}, {meta['gpu']}, {meta['dtype']}, concurrency {meta['concurrency']}, "
                 f"{meta['model']} @ {meta['revision'][:7]}.")
    o += ["", "Median over episodes of `T_seq / T` at tool latency `t`. `own batches` runs the model's parallel-safe "
          "batches together; `every batch` ignores the safety test; `oracle` uses the PAR rounds (reference cells only).",
          "", "| cell | LLM s / episode (median) | calls | rounds (own safe batches) | break-even t* (s) | schedule | "
          + " | ".join(f"t = {t} s" for t in lat) + " |", "|---|---|---|---|---|---|" + "---|" * len(lat)]
    for c, d in S["D"].items():
        head = (f"| {c} | {f2(d['L_median_s'])} | {f2(d['n_mean'])} | {f2(d['rounds_safe_mean'])} | "
                f"{f2(d['breakeven_median_s'])} |")
        for label, key in (("own batches", "batch_median"), ("every batch", "batch_every_median"),
                           ("oracle", "oracle_median")):
            if key not in d["by_latency"][str(lat[0])]:
                continue
            o.append(head + f" {label} | " + " | ".join(f"{d['by_latency'][str(t)][key]:.3f}" for t in lat) + " |")
            head = "| | | | | |"
    o += ["", "Share of sequential episode time spent in tools (median): " + "; ".join(
        f"{c}: " + ", ".join(f"{100 * d['by_latency'][str(t)]['tool_share_seq_median']:.1f}% @ {t} s" for t in lat)
        for c, d in S["D"].items() if "STABLE" in c), ""]
    o += ["Oracle `T_seq / T_oracle` by domain (median):", "",
          "| reference cell | t (s) | " + " | ".join(SHORT[d] for d in DOMAINS) + " |", "|---|---|" + "---|" * len(DOMAINS)]
    for c, d in S["D"].items():
        for t in lat:
            e = d["by_latency"][str(t)]
            if "oracle_by_domain" in e:
                o.append(f"| {c} | {t} | " + " | ".join(f"{e['oracle_by_domain'][SHORT[x]]:.2f}" for x in DOMAINS) + " |")
    o += ["", "Own safe batches `T_seq / T_batch` by domain at t = 1 s (median):", "",
          "| cell | " + " | ".join(SHORT[d] for d in DOMAINS) + " |", "|---|" + "---|" * len(DOMAINS)]
    for c, d in S["D"].items():
        e = d["by_latency"]["1.0"]["batch_by_domain"]
        o.append(f"| {c} | " + " | ".join(f"{e[SHORT[x]]:.2f}" for x in DOMAINS) + " |")

    o += ["", "## Post-hoc. Blocked calls inside a turn (not pre-registered)", "",
          "A forced duplicate is a second call to a tool already called in the same turn, stopped by its count "
          "bound. `mask changed a token` = the decode-time name mask overrode the model's choice in that turn "
          "(arms with a mask only).", "",
          "| cell | proposed calls | blocked | at position 1 | at position ≥ 2 | forced duplicates (one tool admissible / more) | "
          "turns with a blocked call | …mask changed a token | output characters in blocked calls |",
          "|---|---|---|---|---|---|---|---|---|"]
    for c, b in S["posthoc_blocked"].items():
        o.append(f"| {c} | {b['proposed']} | {b['blocked']} | {b['blocked_first']} | {b['blocked_later']} | "
                 f"{b['forced_duplicate']} ({b['forced_duplicate_one_admissible']} / {b['forced_duplicate_more_admissible']}) | "
                 f"{b['turns_with_blocked']} | {b['turns_with_blocked_and_mask_override']} | "
                 f"{100 * b['output_char_share_blocked']:.1f}% |")
    o += ["", "## Predictions and reading rule", "", "```json",
          json.dumps({"predictions": S["predictions"], "reading_rule": S["reading_rule"]}, indent=1), "```", ""]
    return "\n".join(o)


if __name__ == "__main__":
    main()
