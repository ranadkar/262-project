"""Gates G1-G3 (REQUEST §5). Stated values are copied from the source documents named next to them."""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from common import SRC, sha256


def _unit(s: str):
    s = s.replace(",", "").strip()
    scale = 1.0
    if s.endswith("k"):
        s, scale = s[:-1], 1000.0
    d = Decimal(s)
    exp = d.as_tuple().exponent
    return float(d) * scale, (10.0 ** exp) * scale


def within(mine: float, stated: str) -> bool:
    """|mine − stated| ≤ half a unit of the stated value's last printed digit (+1e-9)."""
    v, u = _unit(stated)
    return abs(mine - v) <= u / 2 + 1e-9


def within_ref(mine: float, ref: float, printed: str) -> bool:
    """A1: |mine − ref| ≤ half a unit of the last digit of ``printed`` (same tolerance as ``within``)."""
    _, u = _unit(printed)
    return abs(mine - ref) <= u / 2 + 1e-9


A1_KEYS = ("prompt_computed", "prompt_reused", "output_tokens", "model_calls", "seconds")


def check_files(root: Path, checks: dict, rels: list[str]) -> dict:
    out = {"checked": 0, "mismatch": [], "missing_entry": []}
    for r in rels:
        if r not in checks:
            out["missing_entry"].append(r)
            continue
        out["checked"] += 1
        if sha256(Path(root) / r) != checks[r]:
            out["mismatch"].append(r)
    return out


# --- stated values ---------------------------------------------------------------------------
# KV7 README.md "Cost per episode (Q3)" table: computed, reused, output, calls, wall s.
KV7_COST = {
    "NONE": ("5,606", "23,818", "283", "5.3", "25.3"), "BASE": ("5,651", "26,359", "320", "5.7", "28.1"),
    "HINT": ("5,819", "32,783", "307", "6.7", "27.7"), "P_BARE": ("5,742", "36,315", "480", "7.3", "40.1"),
    "P_GUIDE": ("5,763", "34,321", "379", "7.0", "32.9"), "P_HIDE": ("6,684", "21,647", "421", "7.0", "32.2"),
    "P_MASK": ("5,691", "33,157", "372", "6.8", "32.9"), "P_APPEND": ("4,383", "25,196", "391", "7.1", "29.3"),
}
# KV8 README.md "Cost per episode" table.
KV8_COST = {
    "BASE": ("5,635", "26,150", "371", "5.6", "31.6"), "HINT": ("5,840", "33,680", "319", "6.9", "28.8"),
    "P_BARE": ("5,717", "35,714", "521", "7.3", "42.5"), "H_BARE": ("5,858", "35,152", "351", "7.1", "30.8"),
    "P_GUIDE": ("5,741", "34,108", "429", "7.0", "36.4"), "H_GUIDE": ("5,853", "34,607", "327", "7.0", "29.0"),
    "P_HIDE": ("6,791", "22,631", "436", "7.1", "32.9"), "H_HIDE": ("8,387", "21,959", "318", "7.1", "27.1"),
    "P_MASK": ("5,680", "32,361", "415", "6.7", "35.7"), "H_MASK": ("5,848", "34,304", "322", "7.0", "29.1"),
    "P_APPEND": ("4,416", "25,568", "388", "7.2", "28.7"), "H_APPEND": ("4,734", "28,801", "332", "7.7", "25.8"),
}
# KV8 README.md "What was run": decisions per arm.
KV8_DECISIONS = {"BASE": 542, "HINT": 662, "P_BARE": 696, "P_GUIDE": 671, "P_HIDE": 685, "P_MASK": 644,
                 "P_APPEND": 687, "H_BARE": 685, "H_GUIDE": 676, "H_HIDE": 686, "H_MASK": 673, "H_APPEND": 737}
# KV6 README.md, native per-episode ranges (text under "Cost").
KV6_RANGES = {"computed_4arms": ("5.5k", "5.6k"), "computed_STEP_4b": "6.9k", "computed_STEP_8b": "7.2k",
              "reused": ("25.7k", "32.9k"), "out_4b": ("341", "386"), "out_8b": ("213", "286"),
              "calls": ("5.7", "7.0")}
# KV4 PROGRESS.md 2026-11-02 03:04 (4b STEP_M cuda) and README.md latency section.
KV4_PROGRESS = {"wall_per_episode": "24.5", "decisions_per_episode": "5.2", "decode_per_decision": "4.4",
                "prefill_per_decision": "0.32"}
KV4_OUT_PER_DEC = {"4b_STEP_M_native_na_cuda": "94", "4b_STABLE_native_far_cuda": "126"}
KV4_OUT_25_50 = ("82", "86")  # 4b STABLE 25 and 50 far
KV4_DECISIONS = {"4b_STEP_M_native_na_cuda": 312, "4b_STABLE_native_far_cuda": 235}


def _kv4_tables():
    """KV4 results/tables.md cell rows of KV4 files: {cell: (mask overrides, (u, s, c))}."""
    out = {}
    for line in (SRC["KV4"] / "results" / "tables.md").read_text().splitlines():
        p = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(p) == 12 and p[1] == "KV4":
            u, s, c = (int(x) for x in p[10].split("/"))
            out[p[0]] = (int(p[9]), (u, s, c))
    return out


def _kv6_summary():
    """KV6 results/final/summary.md cell table: {cell: (n, decisions, computed, reused, out, calls)}."""
    out = {}
    for line in (SRC["KV6"] / "results" / "final" / "summary.md").read_text().splitlines():
        p = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(p) == 20 and p[0].endswith("_cuda") and p[1].isdigit():
            out.setdefault(p[0], (int(p[1]), int(p[12]), p[15], p[16], p[17], p[18]))
    return out


def _loop_episode_means(cell):
    eps = [e for e in cell["episodes"] if not e.get("error")]
    n = len(eps)
    return {"computed": sum(d["prompt_computed"] for e in eps for d in e["decisions"]) / n,
            "reused": sum(d["prompt_reused"] for e in eps for d in e["decisions"]) / n,
            "out": sum(d["n_out"] for e in eps for d in e["decisions"]) / n,
            "calls": sum(len(e["decisions"]) for e in eps) / n,
            "wall": sum(e["wall"] for e in eps) / n}


def g1(cells: dict, a1: bool = False) -> list[dict]:
    rows = []

    def chk(what, mine, stated):
        rows.append({"check": what, "mine": mine, "stated": stated, "pass": within(mine, stated)})

    for exp, table in (("KV7", KV7_COST), ("KV8", KV8_COST)):
        summ = json.loads((SRC[exp] / "results" / "analysis" / "summary.json").read_text())["per_arm"] if a1 else None
        for arm, vals in table.items():
            m = _loop_episode_means(cells[exp][f"4b_{arm}_native_mps"])
            for k, st, sk in zip(("computed", "reused", "out", "calls", "wall"), vals, A1_KEYS):
                if a1:
                    ref = summ[arm]["cost"][sk]
                    rows.append({"check": f"{exp} {arm} {k}/episode (A1: summary.json, tolerance of README '{st}')",
                                 "mine": m[k], "stated": f"{ref:.4f}", "pass": within_ref(m[k], ref, st)})
                else:
                    chk(f"{exp} {arm} {k}/episode (README cost table)", m[k], st)
    summ = _kv6_summary()
    for cid, (n, ndec, comp, reu, out, calls) in summ.items():
        m = _loop_episode_means(cells["KV6"][cid])
        for k, st in (("computed", comp), ("reused", reu), ("out", out), ("calls", calls)):
            chk(f"KV6 {cid} {k}/episode (final/summary.md)", m[k], st)
    nat = {c: _loop_episode_means(v) for c, v in cells["KV6"].items() if "_native_" in c}
    four = [m["computed"] for c, m in nat.items() if any(f"_{a}_" in c for a in ("NONE", "BLOCK", "STABLE", "APPEND"))
            and (not a1 or c.startswith("4b_"))]
    tag = " 4B only (A1)" if a1 else ""
    chk(f"KV6 native computed min, NONE/BLOCK/STABLE/APPEND{tag} (README)", min(four), KV6_RANGES["computed_4arms"][0])
    chk(f"KV6 native computed max, NONE/BLOCK/STABLE/APPEND{tag} (README)", max(four), KV6_RANGES["computed_4arms"][1])
    chk("KV6 4b STEP native computed (README)", nat["4b_STEP_native_cuda"]["computed"], KV6_RANGES["computed_STEP_4b"])
    chk("KV6 8b STEP native computed (README)", nat["8b_STEP_native_cuda"]["computed"], KV6_RANGES["computed_STEP_8b"])
    reu = [m["reused"] for m in nat.values()]
    chk("KV6 native reused min (README)", min(reu), KV6_RANGES["reused"][0])
    chk("KV6 native reused max (README)", max(reu), KV6_RANGES["reused"][1])
    for mdl in ("4b", "8b"):
        o = [m["out"] for c, m in nat.items() if c.startswith(mdl)]
        chk(f"KV6 native {mdl} output min (README)", min(o), KV6_RANGES[f"out_{mdl}"][0])
        chk(f"KV6 native {mdl} output max (README)", max(o), KV6_RANGES[f"out_{mdl}"][1])
    cl = [m["calls"] for m in nat.values()]
    chk("KV6 native calls min (README)", min(cl), KV6_RANGES["calls"][0])
    chk("KV6 native calls max (README)", max(cl), KV6_RANGES["calls"][1])
    # KV4
    c = cells["KV4"]["4b_STEP_M_native_na_cuda"]
    eps = [e for e in c["episodes"] if not e.get("error")]
    nd = sum(len(e["decisions"]) for e in eps)
    chk("KV4 4b STEP_M cuda wall s/episode (PROGRESS)", sum(e["wall"] for e in eps) / len(eps), KV4_PROGRESS["wall_per_episode"])
    chk("KV4 4b STEP_M cuda decisions/episode (PROGRESS)", nd / len(eps), KV4_PROGRESS["decisions_per_episode"])
    chk("KV4 4b STEP_M cuda decode s/decision (PROGRESS)",
        sum(d["t_decode"] for e in eps for d in e["decisions"]) / nd, KV4_PROGRESS["decode_per_decision"])
    chk("KV4 4b STEP_M cuda prefill s/decision (PROGRESS)",
        sum(d["t_prefill"] for e in eps for d in e["decisions"]) / nd, KV4_PROGRESS["prefill_per_decision"])

    def out_per_dec(cid):
        es = [e for e in cells["KV4"][cid]["episodes"] if not e.get("error")]
        return sum(d["n_out"] for e in es for d in e["decisions"]) / sum(len(e["decisions"]) for e in es)

    for cid, st in KV4_OUT_PER_DEC.items():
        chk(f"KV4 {cid} output tokens/decision (README)", out_per_dec(cid), st)
    c2550 = ["4b_STABLE_25_far_cuda", "4b_STABLE_50_far_cuda"]
    if a1:
        c2550 += ["4b_STABLE_25_near_cuda", "4b_STABLE_50_near_cuda"]
    o = [out_per_dec(c) for c in c2550]
    tag = "far+near (A1)" if a1 else "far"
    chk(f"KV4 4b STABLE 25/50 {tag} output tokens/decision min (README '82-86')", min(o), KV4_OUT_25_50[0])
    chk(f"KV4 4b STABLE 25/50 {tag} output tokens/decision max (README '82-86')", max(o), KV4_OUT_25_50[1])
    for cid, (ov, (u, s, cc)) in _kv4_tables().items():
        es = [e for e in cells["KV4"][cid]["episodes"]]
        mine_ov = sum(len(d["overridden"]) for e in es for d in e["decisions"])
        mu = sum(int(e["blocked_reasons"].get("unknown") or 0) for e in es)
        ms = sum(int(e["blocked_reasons"].get("stage") or 0) for e in es)
        mc = sum(int(e["blocked_reasons"].get("contract") or 0) for e in es)
        for what, mine, st in (("mask overrides", mine_ov, ov), ("blocked unknown", mu, u), ("blocked stage", ms, s),
                               ("blocked contract", mc, cc)):
            chk(f"KV4 {cid} {what} (tables.md)", mine, str(st))
    return rows


def g2(cells: dict) -> list[dict]:
    rows = []

    def chk(what, mine, stated):
        rows.append({"check": what, "mine": mine, "stated": stated, "pass": mine == stated})

    for cid, c in cells["KV4"].items():
        chk(f"KV4 {cid} episodes", len(c["episodes"]), 60)
    for cid, st in KV4_DECISIONS.items():
        chk(f"KV4 {cid} decisions (README)", sum(len(e["decisions"]) for e in cells["KV4"][cid]["episodes"]), st)
    summ = _kv6_summary()
    for exp, n_ep in (("KV6", 84), ("KV7", 102), ("KV8", 96)):
        for cid, c in cells[exp].items():
            nd = sum(len(e["decisions"]) for e in c["episodes"])
            chk(f"{exp} {cid} episodes", len(c["episodes"]), n_ep)
            stop = json.loads((SRC[exp] / "results" / "cells" / f"{cid}.stopcheck.json").read_text())
            chk(f"{exp} {cid} decisions (stopcheck.json)", nd, stop["decisions"])
            if exp == "KV6":
                chk(f"KV6 {cid} decisions (final/summary.md)", nd, summ[cid][1])
            if exp == "KV8":
                chk(f"KV8 {cid} decisions (README)", nd, KV8_DECISIONS[cid.split("_", 1)[1].rsplit("_native", 1)[0]])
    chk("KV8 decisions total (README 8,044)", sum(sum(len(e["decisions"]) for e in c["episodes"])
                                                 for c in cells["KV8"].values()), 8044)
    return rows


def g3(cells: dict) -> dict:
    out = {}
    for exp, by in cells.items():
        root = SRC[exp]
        checks = json.loads((root / "checksums.json").read_text())
        rels = sorted({str(Path(f).relative_to(root)) for c in by.values() for f in c["files"]})
        extra = (["results/tables.md", "results/latency_4b_c1.jsonl"] if exp == "KV4" else
                 (["results/final/summary.md"] if exp == "KV6" else ["results/analysis/summary.json"]))
        extra += [str(Path("results/cells") / f"{cid}.stopcheck.json") for cid in by] if exp != "KV4" else []
        extra += ["README.md", "PROGRESS.md"] if exp == "KV4" else ["README.md"]
        out[exp] = check_files(root, checks, rels + extra)
        out[exp]["files"] = rels + extra
    return out
