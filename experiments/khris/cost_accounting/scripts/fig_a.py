"""Figure A: where the time goes (REQUEST §2)."""
from __future__ import annotations

import stats

RESIDUAL_CONTENTS = {
    "KV4": ("ACORN controller (contract validation, LTLf monitors, stage boundary), observe-mode auditor, tracer, "
            "fast-forward steps and binders, simulated SOP-Bench tools, chat-template rendering, tokenization, KV "
            "buffer allocation and prefix copy (outside the prefill timer), detokenization, call parsing, grading, "
            "logging, Python. No own timer in the logs (ACORN's time_controller_s/time_tools_s were not saved). "
            "The name mask's CPU work is inside t_decode."),
    "loop": ("R_gen (timed by the per-decision `wall`): rendering, tokenization, KV allocation/copy, detokenization. "
             "R_loop (episode seconds minus Σ wall): TaskEnv, ContrAgent LiveEnforcer construction and on_call, gate "
             "state, arm view/list building, DutyMonitor (KV7/KV8), message deep copies, call parsing, simulated "
             "tools, hint/append messages, the SOPBench grader, end-of-episode cache flush, Python. Enforcer, monitor, "
             "tools and grader have no timer of their own. The name mask's CPU work is inside t_decode."),
}


def cell_row(cell: dict, B=5000, seed=20261207) -> dict:
    eps = [e for e in cell["episodes"] if not e.get("error")]
    n_err = len(cell["episodes"]) - len(eps)
    W = [e["wall"] for e in eps]
    P = [sum(d["t_prefill"] for d in e["decisions"]) for e in eps]
    D = [sum(d["t_decode"] for d in e["decisions"]) for e in eps]
    R = [w - p - d for w, p, d in zip(W, P, D)]
    n_dec = sum(len(e["decisions"]) for e in eps)
    n_exec = sum(e["executed_calls"] for e in eps)
    n_written = sum(e["written_calls"] for e in eps)
    sW, sP, sD, sR = sum(W), sum(P), sum(D), sum(R)
    row = {"exp": cell["exp"], "cell": cell["cell"], "n_episodes": len(eps), "n_errored": n_err,
           "n_decisions": n_dec, "n_exec_calls": n_exec, "n_written_calls": n_written,
           "wall_s_total": sW, "wall_s_per_episode": sW / len(eps)}
    for name, arr in (("decode", D), ("prefill", P), ("residual", R)):
        est, lo, hi = stats.ratio_ci(arr, W, B=B, seed=seed)
        row[f"{name}_share"], row[f"{name}_share_lo"], row[f"{name}_share_hi"] = est, lo, hi
    row["prefill_s_per_dec"] = sP / n_dec
    row["decode_s_per_dec"] = sD / n_dec
    row["residual_ms_per_dec"] = 1000 * sR / n_dec
    row["residual_ms_per_exec_call"] = 1000 * sR / n_exec if n_exec else None
    row["residual_ms_per_written_call"] = 1000 * sR / n_written if n_written else None
    has_gen_wall = cell["exp"] != "KV4"
    if has_gen_wall:
        G = [sum(d["wall"] for d in e["decisions"]) for e in eps]
        Rg = [g - p - d for g, p, d in zip(G, P, D)]
        Rl = [w - g for w, g in zip(W, G)]
        for name, arr in (("r_gen", Rg), ("r_loop", Rl)):
            est, lo, hi = stats.ratio_ci(arr, W, B=B, seed=seed)
            row[f"{name}_share"], row[f"{name}_share_lo"], row[f"{name}_share_hi"] = est, lo, hi
            row[f"{name}_ms_per_dec"] = 1000 * sum(arr) / n_dec
            row[f"{name}_ms_per_exec_call"] = 1000 * sum(arr) / n_exec if n_exec else None
    else:
        for name in ("r_gen", "r_loop"):
            for suf in ("share", "share_lo", "share_hi", "ms_per_dec", "ms_per_exec_call"):
                row[f"{name}_{suf}"] = None
    m = cell.get("meta") or {}
    row.update({"model": m.get("model"), "device": m.get("device"), "gpu_or_host": m.get("gpu") or m.get("host"),
                "dtype": m.get("dtype") or "float32", "prefix_reuse": m.get("prefix_reuse"),
                "residual_contains": RESIDUAL_CONTENTS["KV4" if cell["exp"] == "KV4" else "loop"]})
    return row
