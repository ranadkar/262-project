"""RV3 gates (REQUEST §6). G1-G3 per cell, G4 per machine + cell, G5 per pair of repetitions."""

from __future__ import annotations

import statistics

G5_TOL = 0.10  # relative difference of the two repetitions' median total time per decision


def g1(rows: list[dict]) -> dict:
    bad = [r for r in rows if r.get("prompt_tokens") is None
           or not (r["prompt_tokens"] == r["n_ids"] == r["n_prompt_logged"])]
    return {"pass": bool(rows) and not bad, "n": len(rows), "bad": len(bad),
            "examples": [(r.get("key"), r.get("i"), r.get("n_prompt_logged"), r.get("prompt_tokens")) for r in bad[:5]]}


def g2(rows: list[dict]) -> dict:
    bad = [r for r in rows if r.get("error") or r.get("completion_tokens") != r["n_out"]]
    return {"pass": bool(rows) and not bad, "n": len(rows), "bad": len(bad),
            "examples": [(r.get("key"), r.get("i"), r.get("n_out"), r.get("completion_tokens"), r.get("error")) for r in bad[:5]]}


def g3(rows: list[dict], cache: str, hits_delta: float | None) -> dict:
    if cache != "off":
        return {"pass": True, "applies": False}
    reported = [r["cached_tokens"] for r in rows if r.get("cached_tokens") is not None]
    nonzero = sum(1 for c in reported if c)
    if hits_delta is not None and hits_delta != 0:
        ok = False
    elif reported:
        ok = nonzero == 0 and len(reported) == len(rows)
        if not ok and nonzero == 0 and hits_delta == 0:
            ok = True  # partly unreported but the counter shows no hits
    else:
        ok = hits_delta == 0
    return {"pass": ok, "applies": True, "reported": len(reported), "nonzero_cached": nonzero, "hits_delta": hits_delta}


def g4(machine: dict, gpu_apps_before_each_cell: list[list[str]]) -> dict:
    gpus = machine.get("gpus") or []
    busy = [a for a in gpu_apps_before_each_cell if a]
    ok = (machine.get("lifecycle") == "on-demand" and machine.get("instance_type") == "g6e.xlarge"
          and len(gpus) == 1 and "L40S" in gpus[0] and not busy)
    return {"pass": ok, "machine": machine, "cells_with_gpu_busy": len(busy)}


def g5(rows_a: list[dict], rows_b: list[dict], tol: float = G5_TOL) -> dict:
    ma = statistics.median(r["total_s"] for r in rows_a)
    mb = statistics.median(r["total_s"] for r in rows_b)
    rel = abs(ma - mb) / ((ma + mb) / 2)
    return {"pass": rel <= tol, "median_a": ma, "median_b": mb, "rel_diff": rel, "tol": tol}
