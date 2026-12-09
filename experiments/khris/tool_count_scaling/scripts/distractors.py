"""Distractor tools for KV4 (REQUEST §3.3).

Distractors are rendered into the prompt only. They are never registered with ACORN and
never executed; if the model calls one, ACORN blocks it as an unknown tool.

Tool dicts use the shape of ``agent.registry.schemas()`` entries,
``{"name", "description", "parameters"}``, plus a ``source`` tag that the chat template
ignores.
"""

from __future__ import annotations

import copy
import json
import random
import re

from common import ROOT, RUNTIME, SEED_KV4, SOPBENCH

BFCL_DIR = RUNTIME / "bfcl"
# BFCL's Java/JavaScript categories use language type names ("String", "HashMap"), not JSON
# Schema types, so they are left out of the pool. format_sensitivity is a pretty-printed
# config file, not one test case per line.
BFCL_SKIP = ("BFCL_v4_simple_java.json", "BFCL_v4_simple_javascript.json", "BFCL_v4_format_sensitivity.json")
SOP_DOMAINS_ALL = sorted(p.name[: -len("_sop")] for p in SOPBENCH.glob("*_sop"))


def norm(name: str) -> str:
    return re.sub(r"[_\-\s]", "", name).lower()


def from_sop_toolspec(spec: dict) -> dict:
    s = spec["toolSpec"]
    return {"name": s["name"], "description": s.get("description", ""), "parameters": s["inputSchema"]["json"]}


def _dict_to_object(node):
    if isinstance(node, dict):
        return {k: ("object" if k == "type" and v == "dict" else _dict_to_object(v)) for k, v in node.items()}
    if isinstance(node, list):
        return [_dict_to_object(v) for v in node]
    return node


def from_bfcl(fn: dict) -> dict:
    params = fn.get("parameters") or {"type": "object", "properties": {}}
    return {"name": fn["name"], "description": fn.get("description", ""), "parameters": _dict_to_object(params)}


def _sop_tools(domain: str) -> list[dict]:
    specs = json.load(open(SOPBENCH / f"{domain}_sop" / "toolspecs.json"))
    return [dict(from_sop_toolspec(s), source="sopbench") for s in specs]


def _bfcl_tools() -> list[dict]:
    out = []
    for f in sorted((BFCL_DIR / "multi_turn_func_doc").glob("*.json")):
        out += [json.loads(line) for line in open(f) if line.strip()]
    for f in sorted(BFCL_DIR.glob("BFCL_v4_*.json")):
        if f.name in BFCL_SKIP:
            continue
        for line in open(f):
            if line.strip():
                fns = json.loads(line).get("function") or []
                out += [fn for fn in fns if isinstance(fn, dict) and "name" in fn]
    return [dict(from_bfcl(fn), source="bfcl") for fn in out]


def far_pool(domain: str, real_names: list[str]) -> list[dict]:
    """Other SOP-Bench domains' tools, then BFCL functions; deduplicated by normalized
    name, with every name that normalizes to a real tool's name removed."""
    seen = {norm(n) for n in real_names}
    pool = []
    candidates = [t for d in SOP_DOMAINS_ALL if d != domain for t in _sop_tools(d)] + _bfcl_tools()
    for t in candidates:
        k = norm(t["name"])
        if k not in seen:
            seen.add(k)
            pool.append(t)
    return pool


def build_inventory(real: list[dict], pool: list[dict], n: int, domain: str, arm: str) -> list[dict]:
    """``real`` plus the first ``n - len(real)`` tools of a (domain, arm)-seeded shuffle of
    ``pool``, interleaved by fixed per-item keys. Real tools keep their order; a larger
    ``n`` only inserts tools, so inventories are nested."""
    k = n - len(real)
    if k < 0:
        raise ValueError(f"n={n} is below the native inventory size {len(real)}")
    if k > len(pool):
        raise ValueError(f"n={n} needs {k} distractors, pool has {len(pool)}")
    if k == 0:
        return list(real)
    order = list(pool)
    random.Random(f"{SEED_KV4}:{domain}:{arm}:pool").shuffle(order)
    rng = random.Random(f"{SEED_KV4}:{domain}:{arm}")
    real_keys = sorted(rng.random() for _ in real)
    pool_keys = [rng.random() for _ in order]
    items = list(zip(real_keys, real)) + [(pk, copy.deepcopy(t)) for pk, t in zip(pool_keys[:k], order[:k])]
    return [t for _, t in sorted(items, key=lambda kt: kt[0])]


def real_positions(inv: list[dict], real: list[dict]) -> list[int]:
    names = {t["name"] for t in real}
    return [i for i, t in enumerate(inv) if t["name"] in names]


def registry_tools(domain: str) -> list[dict]:
    """The real inventory as ACORN registers it for ``domain`` (toolspecs plus the domain's
    submit tool), i.e. what KV2's STABLE rendered as ``full_tools``."""
    import importlib

    from benchmarks.amazon_sopbench.pack import load_pack

    dom = importlib.import_module(f"benchmarks.amazon_sopbench.{domain}")
    pack = load_pack(SOPBENCH / f"{domain}_sop")
    agent = dom.build_agent(None, pack, {}, condition="acorn", row=pack.rows[0])
    return agent.registry.schemas()


NEAR_FILE = ROOT / "configs" / "distractors_near.json"
NEAR_APPROVED = ROOT / "configs" / "near_approved.json"


def near_pool(domain: str) -> list[dict]:
    """The frozen near distractors for ``domain``; refuses to load unless the user's approval
    (gate G4) records this file's exact sha256."""
    import hashlib

    raw = NEAR_FILE.read_bytes()
    try:
        approved = json.loads(NEAR_APPROVED.read_text())["sha256"]
    except (FileNotFoundError, KeyError, ValueError):
        raise RuntimeError("near distractors not approved by the user (gate G4)") from None
    if approved != hashlib.sha256(raw).hexdigest():
        raise RuntimeError("near distractors changed since approval (gate G4)")
    return [dict(t, source="near") for t in json.loads(raw)[domain]]
