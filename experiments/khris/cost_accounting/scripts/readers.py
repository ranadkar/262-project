"""Read KV4 / KV6 / KV7 / KV8 cell logs into one normalised record per episode.

Episode record: {key, wall, error, decisions, written_calls, executed_calls}; decision record:
{t_prefill, t_decode, n_out, ...}. KV4 decisions keep text/overridden/calls (Figure C); loop
decisions (KV6-KV8) keep wall, outcome, call_name, prompt_computed, mask_override_log, tools_shown.
"""
from __future__ import annotations

import ast
import gzip
import json
from pathlib import Path


def kv4_episode(rec: dict) -> dict:
    decs = []
    written = 0
    for d in rec.get("decisions") or []:
        n_calls = len(d.get("calls") or [])
        written += n_calls
        decs.append({"t_prefill": float(d.get("t_prefill") or 0.0), "t_decode": float(d.get("t_decode") or 0.0),
                     "n_out": int(d.get("n_out") or 0), "text": d.get("text") or "", "n_calls": n_calls,
                     "overridden": d.get("overridden") or [], "computed": d.get("computed"),
                     "parse_error": bool(d.get("parse_error"))})
    br = rec.get("blocked_reasons") or {}
    blocked = int(rec.get("blocked") or 0)
    unknown = int(br.get("unknown") or 0)
    symbolic = int(rec.get("symbolic_steps") or 0)
    return {"key": (rec.get("domain"), str(rec.get("key"))), "wall": float(rec.get("wall_s") or 0.0),
            "error": rec.get("error"), "decisions": decs, "written_calls": written,
            "executed_calls": written - blocked - unknown + symbolic, "model_written_executed": written - blocked - unknown,
            "symbolic_steps": symbolic, "blocked": blocked, "blocked_reasons": br}


def read_kv4_cell(path: Path) -> dict:
    path = Path(path)
    recs = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    m = recs[0].get("machine") or {}
    meta = {"device": m.get("device"), "gpu": m.get("gpu"), "host": m.get("host"), "torch": m.get("torch"),
            "prefix_reuse": recs[0].get("prefix_reuse"), "dtype": "float32",
            "model": recs[0].get("model"), "cond": recs[0].get("cond"), "n": recs[0].get("n"), "arm": recs[0].get("arm")}
    return {"exp": "KV4", "cell": path.name[: -len(".jsonl")], "meta": meta, "files": [path],
            "episodes": [kv4_episode(r) for r in recs]}


def _meta(m):
    if isinstance(m, str):
        try:
            return ast.literal_eval(m)
        except (ValueError, SyntaxError):
            return {}
    return m or {}


def loop_episodes(ep_recs: list[dict], dec_recs: list[dict]) -> list[dict]:
    by = {}
    for d in dec_recs:
        call = d.get("call")
        by.setdefault((d["domain"], d["id"]), []).append({
            "t_prefill": float(d.get("t_prefill") or 0.0), "t_decode": float(d.get("t_decode") or 0.0),
            "wall": float(d.get("wall") or 0.0), "n_out": int(d.get("n_out") or 0),
            "prompt_computed": int(d.get("prompt_computed") or 0), "prompt_reused": int(d.get("prompt_reused") or 0),
            "outcome": d.get("outcome"), "call_name": call.get("name") if isinstance(call, dict) else None,
            "mask_override_log": d.get("mask_override_log"), "tools_shown": d.get("tools_shown") or [],
            "step": d.get("step")})
    out = []
    for e in ep_recs:
        key = (e["domain"], e["id"])
        decs = sorted(by.get(key, []), key=lambda x: (x["step"] is None, x["step"]))
        out.append({"key": key, "wall": float(e.get("seconds") or 0.0), "error": e.get("error"), "decisions": decs,
                    "executed_calls": sum(1 for d in decs if d["outcome"] == "executed"),
                    "written_calls": sum(1 for d in decs if d["call_name"] is not None),
                    "label": e.get("label"), "arm": e.get("arm"), "catalog": e.get("catalog")})
    return out


def read_loop_cell(ep_path: Path, dec_path: Path, exp: str) -> dict:
    ep_path, dec_path = Path(ep_path), Path(dec_path)
    eps = [json.loads(line) for line in ep_path.read_text().splitlines() if line.strip()]
    with gzip.open(dec_path, "rt") as f:
        decs = [json.loads(line) for line in f if line.strip()]
    m = _meta(eps[0].get("meta"))
    mach = m.get("machine") or {}
    meta = {"device": mach.get("device"), "gpu": m.get("gpu"), "host": mach.get("host"), "torch": m.get("torch"),
            "prefix_reuse": m.get("prefix_reuse"), "dtype": m.get("dtype"), "model": eps[0].get("model"),
            "arm": eps[0].get("arm"), "catalog": eps[0].get("catalog"),
            "model_id": (m.get("model") or [None])[0] if isinstance(m.get("model"), (list, tuple)) else m.get("model")}
    name = ep_path.name[: -len(".episodes.jsonl")]
    return {"exp": exp, "cell": name, "meta": meta, "files": [ep_path, dec_path], "episodes": loop_episodes(eps, decs)}


def load_all() -> dict:
    """All source cells, keyed by exp -> cell id."""
    from common import SRC

    out = {"KV4": {}, "KV6": {}, "KV7": {}, "KV8": {}}
    for p in sorted((SRC["KV4"] / "results" / "cells").glob("*.jsonl")):
        if p.name.startswith("g2_") or p.name.endswith(".prompts.jsonl"):
            continue
        c = read_kv4_cell(p)
        out["KV4"][c["cell"]] = c
    for exp in ("KV6", "KV7", "KV8"):
        for ep in sorted((SRC[exp] / "results" / "cells").glob("*.episodes.jsonl")):
            dec = ep.with_name(ep.name.replace(".episodes.jsonl", ".decisions.jsonl.gz"))
            c = read_loop_cell(ep, dec, exp)
            out[exp][c["cell"]] = c
    return out
