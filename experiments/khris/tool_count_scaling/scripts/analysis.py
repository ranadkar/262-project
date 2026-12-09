"""KV4 analysis (REQUEST §4–5). Core functions here; ``main`` builds results/summary.json and
results/tables.md from the cell files.

Engines are never mixed inside a comparison (REQUEST §3.4): every comparison checks that
its cells ran on the same device type.
"""

from __future__ import annotations

import math

import numpy as np

B_DEFAULT, SEED = 5000, 20261101
GRID = ["native", 25, 50, 100, 200]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def paired_boot(vectors: dict[str, dict], stat, B: int = B_DEFAULT, seed: int = SEED) -> dict:
    """Cluster (episode) bootstrap of ``stat`` over per-episode 0/1 vectors, resampling the
    episodes common to every vector jointly. ``stat`` maps {name: mean} to a number."""
    common = sorted(set.intersection(*(set(v) for v in vectors.values())))
    names = list(vectors)
    X = np.array([[vectors[nm][e] for nm in names] for e in common], dtype=float)
    est = float(stat(dict(zip(names, X.mean(0)))))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(common), size=(B, len(common)))
    means = X[idx].mean(1)  # [B, len(names)]
    boots = np.array([stat(dict(zip(names, m))) for m in means])
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"est": est, "lo": float(lo), "hi": float(hi), "n": len(common)}


def decompose(a: dict, b: dict, c: dict, d: dict, B: int = B_DEFAULT, seed: int = SEED) -> dict:
    """Q1 2×2: a=STEP, b=STEP_M, c=FULLINV, d=STABLE (per-episode success)."""
    v = {"a": a, "b": b, "c": c, "d": d}
    out = {
        "I": paired_boot(v, lambda m: ((m["c"] - m["a"]) + (m["d"] - m["b"])) / 2, B, seed),
        "M": paired_boot(v, lambda m: ((m["b"] - m["a"]) + (m["d"] - m["c"])) / 2, B, seed),
        "X": paired_boot(v, lambda m: (m["d"] - m["c"]) - (m["b"] - m["a"]), B, seed),
    }
    out["n"] = out["I"]["n"]
    for k in ("I", "M", "X"):
        out[k]["claim"] = out[k]["lo"] > 0 or out[k]["hi"] < 0
    out["cannot_separate"] = not (out["I"]["claim"] or out["M"]["claim"])
    return out


def _ordered(keys):
    return [g for g in GRID if g in keys] + sorted(k for k in keys if k not in GRID)


def nstar(ci: dict) -> dict:
    """Q2: ``ci`` maps N to the (lo, hi) CI of STABLE(N) − STEP_M success."""
    order = _ordered(ci)
    last = f"> {order[-1]}"
    loss = next((n for n in order if ci[n][1] < 0), last)
    tie = next((n for n in order if ci[n][0] <= 0), last)
    return {"loss": loss, "tie": tie}


def cost_crossover(latency: dict, step_latency: float):
    order = _ordered(latency)
    return next((n for n in order if latency[n] > step_latency), f"> {order[-1]}")


def check_same_device(devices: dict[str, str]) -> None:
    if len(set(devices.values())) > 1:
        raise ValueError(f"comparison mixes engines: {devices}")


# ---- main: per-cell stats, Q1, Q2 → results/summary.json, results/tables.md ----------------

import json  # noqa: E402
import re  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CELL_RE = re.compile(r"^(4b|8b)_([A-Z_]+)_(native|\d+)_(far|near|na)_(mps|cuda)$")
STABLE_LIST = {"STABLE", "FULLINV"}  # same list every step → KV2's STABLE accounting (prompt − LCP)
NA = "n/a (n=0)"
KV2_IMPORTS = {"4b_STEP_native_na_mps": "phaseA_episodes.jsonl", "4b_STABLE_native_far_mps": "phaseC_STABLE.jsonl"}


def _read_jsonl(path: Path) -> list[dict]:
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _dedupe(recs: list[dict]) -> list[dict]:
    """Last record per episode (a resumed cell never duplicates, but be safe)."""
    by = {}
    for r in recs:
        if not r.get("meta"):
            by[(r["domain"], r["key"])] = r
    return list(by.values())


def load_cells(cells_dir: Path) -> dict[str, list[dict]]:
    out = {}
    for p in sorted(Path(cells_dir).glob("*.jsonl")):
        if CELL_RE.match(p.stem):
            out[p.stem] = _dedupe(_read_jsonl(p))
    return out


def import_kv2(kv2_results: Path) -> dict[str, list[dict]]:
    out = {}
    for cell, fname in KV2_IMPORTS.items():
        p = Path(kv2_results) / fname
        if p.exists():
            recs = _dedupe(_read_jsonl(p))
            for r in recs:
                r.setdefault("machine", {}).setdefault("device", "mps")
            out[cell] = recs
    return out


def _cond(cell: str) -> str:
    return CELL_RE.match(cell).group(2)


def _device(recs: list[dict]) -> str:
    devs = {(r.get("machine") or {}).get("device") for r in recs}
    if len(devs) != 1:
        raise ValueError(f"cell mixes devices: {devs}")
    return devs.pop()


def _tokeq(d: dict, stable_list: bool) -> int:
    if "cost" in d:  # KV2 imports record their own token-eq
        return d["cost"]
    return d["n_prompt"] - (d.get("lcp_prompt") or 0) if stable_list else d["n_prompt"]


def shown_names(cell: str, inventories: dict) -> dict[str, set] | None:
    """Per domain, the tool names the cell's prompt showed: the native inventory for step-list
    conditions, the arm's N-tool inventory for full-list ones. None if that inventory is not loaded."""
    parts = cell.split("_")
    n, arm = parts[-3], parts[-2]
    full = _cond(cell) in STABLE_LIST
    inv = inventories.get(arm) if full else next(iter(inventories.values()), None)
    if not inv:
        return None
    key = n if full else "native"
    if any(key not in rows for rows in inv.values()):
        return None
    return {d: set(rows[key]["names"]) for d, rows in inv.items()}


def load_inventories(results_dir: Path) -> dict:
    out = {}
    for arm in ("far", "near"):
        p = Path(results_dir) / f"inventory_{arm}.json"
        if p.exists():
            out[arm] = json.loads(p.read_text())
    return out


def cell_stats(recs: list[dict], cell: str | None = None, shown: dict[str, set] | None = None) -> dict:
    n, ok = len(recs), sum(bool(r.get("ok")) for r in recs)
    s = {"n": n, "ok": ok, "success": ok / n if n else None, "wilson": wilson(ok, n),
         "never_submit": sum(not r.get("submitted") for r in recs),
         "wrong_submit": sum(bool(r.get("submitted")) and not r.get("ok") for r in recs),
         "proc_clean": sum(bool((r.get("audit") or {}).get("proc_clean")) for r in recs),
         "model_calls_mean": sum(r.get("model_calls") or 0 for r in recs) / n if n else None,
         "blocked": sum(r.get("blocked") or 0 for r in recs),
         "blocked_reasons": {k: sum(r["blocked_reasons"].get(k, 0) for r in recs)
                             for k in ("unknown", "stage", "contract")}
         if all("blocked_reasons" in r for r in recs) else None}  # KV2 records only the total
    if not all(r.get("decisions") for r in recs):  # KV2 imports carry outcomes only
        return s
    stable = _cond(cell or recs[0]["cell"]) in STABLE_LIST
    decs = [d for r in recs for d in r["decisions"]]
    later = [d for r in recs for d in r["decisions"][1:]]
    s["valid_call_rate"] = (sum(bool(d["calls"]) and not d["parse_error"] and not d.get("unknown_called")
                                for d in later) / len(later)) if later else None
    recorded = all("unknown_called" in d for d in decs)  # KV2: not recorded
    s["unknown_calls"] = sum(len(d["unknown_called"] or []) for d in decs) if recorded else None
    # unknown_called mixes distractors (shown in this prompt) and names the model invented
    if recorded and shown is not None:
        pairs = [(name, r["domain"]) for r in recs for d in r["decisions"] for name in d["unknown_called"] or []]
        s["distractor_attempts"] = sum(name in shown.get(dom, ()) for name, dom in pairs)
        s["invented_calls"] = len(pairs) - s["distractor_attempts"]
    else:
        s["distractor_attempts"] = s["invented_calls"] = None
    s["mask_overrides"] = (sum(len(d["overridden"] or []) for d in decs)
                           if all("overridden" in d for d in decs) else None)
    s["tokeq_per_decision"] = sum(_tokeq(d, stable) for d in decs) / len(decs)
    s["tokeq_per_episode"] = sum(sum(_tokeq(d, stable) for d in r["decisions"]) for r in recs) / n
    s["prompt_tokens_first"] = sum(r["decisions"][0]["n_prompt"] for r in recs) / n
    return s


def _vec(recs: list[dict]) -> dict:
    return {(r["domain"], r["key"]): int(bool(r.get("ok"))) for r in recs}


def latency_stats(path: Path) -> dict:
    """Per cell: mean latency per request, and the warm mean (each domain's first request,
    which pays the cold prefill, dropped)."""
    per, seen = {}, set()
    for r in _read_jsonl(path):
        if r.get("meta"):
            continue
        c = per.setdefault(r["cell"], {"all": [], "warm": [], "ttft": []})
        c["all"].append(r["wave_s"])
        if r.get("ttft_s") is not None:
            c["ttft"].append(r["ttft_s"])
        if (r["cell"], r["domain"]) in seen:
            c["warm"].append(r["wave_s"])
        seen.add((r["cell"], r["domain"]))
    mean = lambda xs: sum(xs) / len(xs) if xs else None  # noqa: E731
    return {k: {"n": len(v["all"]), "mean": mean(v["all"]), "warm_mean": mean(v["warm"]),
                "ttft_mean": mean(v["ttft"])} for k, v in per.items()}


def _q1(cells: dict, model: str, B: int) -> dict:
    dev = "mps" if model == "4b" else "cuda"
    ids = {"a": f"{model}_STEP_native_na_{dev}", "b": f"{model}_STEP_M_native_na_{dev}",
           "c": f"{model}_FULLINV_native_far_{dev}", "d": f"{model}_STABLE_native_far_{dev}"}
    missing = [c for c in ids.values() if not cells.get(c)]
    if missing:
        return {"status": f"n/a (missing: {', '.join(missing)})"}
    check_same_device({k: _device(cells[c]) for k, c in ids.items()})
    out = decompose(*(_vec(cells[ids[k]]) for k in "abcd"), B=B)
    out["cells"] = ids
    return out


def _q2(cells: dict, model: str, arm: str, latency: dict | None, B: int) -> dict:
    comp = f"{model}_STEP_M_native_na_cuda"
    if not cells.get(comp):
        return {"status": f"n/a (missing: {comp})"}
    diff, ci, lat_curve = {}, {}, {}
    for g in GRID:
        cell = f"{model}_STABLE_native_far_cuda" if g == "native" else f"{model}_STABLE_{g}_{arm}_cuda"
        if not cells.get(cell):
            diff[str(g)] = NA
            continue
        check_same_device({"STEP_M": _device(cells[comp]), "STABLE": _device(cells[cell])})
        r = paired_boot({"b": _vec(cells[comp]), "d": _vec(cells[cell])}, lambda m: m["d"] - m["b"], B)
        diff[str(g)], ci[g] = r, (r["lo"], r["hi"])
        if latency and (latency.get(cell) or {}).get("warm_mean") is not None:
            lat_curve[g] = latency[cell]["warm_mean"]
    ns = {k: str(v) for k, v in nstar(ci).items()} if ci else {"loss": NA, "tie": NA}
    step_lat = (latency or {}).get(comp, {}).get("warm_mean")
    if latency is None:
        cost = "n/a (no latency)"
    elif step_lat is None or not lat_curve:
        cost = "n/a (cells not replayed)"
    else:
        cost = str(cost_crossover(lat_curve, step_lat))
    return {"comparator": comp, "diff": diff, "nstar": ns, "nstar_cost": cost,
            "latency_warm_mean": {str(k): v for k, v in lat_curve.items()}, "step_m_latency_warm_mean": step_lat}


def build_summary(results_dir: Path, kv2_results: Path, B: int = B_DEFAULT) -> dict:
    results_dir = Path(results_dir)
    cells = load_cells(results_dir / "cells")
    sources = {c: "KV4" for c in cells}
    for c, recs in import_kv2(kv2_results).items():
        cells.setdefault(c, recs)
        sources.setdefault(c, f"KV2 {KV2_IMPORTS[c]}")
    summary = {"cells": {}, "q1": {}, "q2": {}, "latency": {}, "bootstrap": {"B": B, "seed": SEED}}
    inventories = load_inventories(results_dir)
    for c, recs in sorted(cells.items()):
        summary["cells"][c] = {"source": sources[c], "device": _device(recs),
                               **cell_stats(recs, c, shown_names(c, inventories))}
    for m in ("4b", "8b"):
        summary["q1"][m] = _q1(cells, m, B)
        lp = results_dir / f"latency_{m}_c1.jsonl"
        lat = latency_stats(lp) if lp.exists() else None
        summary["latency"][m] = lat
        summary["q2"][m] = {arm: _q2(cells, m, arm, lat, B) for arm in ("far", "near")}
    kv2, gpu = cells.get("4b_STABLE_native_far_mps"), cells.get("4b_STABLE_native_far_cuda")
    summary["cross_engine_4b_stable_native"] = {
        "kv2_mps": f"{sum(r['ok'] for r in kv2)}/{len(kv2)}" if kv2 else NA,
        "cuda": f"{sum(bool(r['ok']) for r in gpu)}/{len(gpu)}" if gpu else NA, "gated": False}
    return summary


def _fmt(x, nd=3):
    return "–" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def _ci(r) -> str:
    return r if isinstance(r, str) else f"{r['est']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}]"


def render_tables(s: dict) -> str:
    L = ["# KV4 tables", "", "Generated by `scripts/analysis.py`. Paired cluster bootstrap over episodes, "
         f"B = {s['bootstrap']['B']}, seed {s['bootstrap']['seed']}.", "", "## Cells", "",
         "| cell | source | device | success | Wilson 95% | valid after 1st | token-eq/dec | token-eq/ep | "
         "distractor / invented calls | mask overrides | blocked u/s/c | never / wrong submit |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c, x in s["cells"].items():
        b = x["blocked_reasons"]
        blk = f"{b['unknown']}/{b['stage']}/{b['contract']}" if b else f"{x['blocked']} (total)"
        L.append(f"| {c} | {x['source']} | {x['device']} | {x['ok']}/{x['n']} | "
                 f"[{x['wilson'][0]:.2f}, {x['wilson'][1]:.2f}] | {_fmt(x.get('valid_call_rate'))} | "
                 f"{_fmt(x.get('tokeq_per_decision'), 0)} | {_fmt(x.get('tokeq_per_episode'), 0)} | "
                 f"{_fmt(x.get('distractor_attempts'))} / {_fmt(x.get('invented_calls'))} | {_fmt(x.get('mask_overrides'))} | "
                 f"{blk} | {x['never_submit']} / {x['wrong_submit']} |")
    L += ["", "## Q1: 2×2 at native N (a = STEP, b = STEP+M, c = FULLINV, d = STABLE)", "",
          "| model | I (information) | M (mask) | X (interaction) | claim |", "|---|---|---|---|---|"]
    for m, q in s["q1"].items():
        if "status" in q:
            L.append(f"| {m} | {q['status']} | | | |")
            continue
        claims = [k for k in ("I", "M", "X") if q[k]["claim"]]
        verdict = "n = 60 cannot separate I and M" if q["cannot_separate"] else "claimed: " + ", ".join(claims)
        L.append(f"| {m} | {_ci(q['I'])} | {_ci(q['M'])} | {_ci(q['X'])} | {verdict} |")
    L += ["", "## Q2: STABLE(N) − STEP+M success (same GPU engine)", "",
          "| model | arm | " + " | ".join(f"N={g}" for g in GRID) + " | N*_loss | N*_tie | N*_cost |",
          "|---|---|" + "---|" * (len(GRID) + 3)]
    for m, arms in s["q2"].items():
        for arm, q in arms.items():
            if "status" in q:
                L.append(f"| {m} | {arm} | {q['status']} |" + " |" * (len(GRID) + 2))
                continue
            L.append(f"| {m} | {arm} | " + " | ".join(_ci(q["diff"][str(g)]) for g in GRID)
                     + f" | {q['nstar']['loss']} | {q['nstar']['tie']} | {q['nstar_cost']} |")
    ce = s["cross_engine_4b_stable_native"]
    L += ["", f"Cross-engine check (reported, not gated): 4B STABLE@native KV2 Mac {ce['kv2_mps']}, "
          f"L40S {ce['cuda']}.", ""]
    for m, lat in s["latency"].items():
        if lat:
            L += [f"## Latency {m} (vLLM replay, c = 1, seconds per decision)", "",
                  "| cell | n | mean | warm mean | TTFT mean |", "|---|---|---|---|---|"]
            L += [f"| {c} | {v['n']} | {_fmt(v['mean'])} | {_fmt(v['warm_mean'])} | {_fmt(v['ttft_mean'])} |"
                  for c, v in sorted(lat.items())]
            L.append("")
    return "\n".join(L)


def main():
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(ROOT / "results"))
    ap.add_argument("--kv2", default=str(ROOT.parent / "KV2_acorn_kv_reuse" / "results"))
    ap.add_argument("--B", type=int, default=B_DEFAULT)
    a = ap.parse_args()
    s = build_summary(Path(a.results), Path(a.kv2), B=a.B)
    (Path(a.results) / "summary.json").write_text(json.dumps(s, indent=1, default=str) + "\n")
    (Path(a.results) / "tables.md").write_text(render_tables(s))
    print(render_tables(s))


if __name__ == "__main__":
    main()
