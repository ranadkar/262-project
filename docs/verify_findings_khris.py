"""Recompute headline numbers of Khris's studies from their saved records.

Run from the collection root: python3 docs/verify_findings_khris.py

Standard library only. Each number is recomputed from the lowest-level record in this collection
and compared with (a) the value stated in the study README, at the README's rounding, and (b) the
study's own summary table. Where the lowest-level record is not in the collection, the number is
checked against the summary table only, and the output says so.
"""

import csv
import gzip
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KHRIS = ROOT / "experiments/khris"
CHECKER = KHRIS / "checker_scaling"
COST = KHRIS / "cost_accounting"
LIVE = KHRIS / "live_vllm_tool_lists"
TOOL_COUNT = KHRIS / "tool_count_scaling"
PROCEDURE = KHRIS / "procedure_contracts"


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def read_jsonl(path):
    opener = gzip.open if path.name.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def find(path):
    """The file itself, or its gzip-compressed copy, or None."""
    if path.exists():
        return path
    gz = path.with_name(path.name + ".gz")
    return gz if gz.exists() else None


def stated(label, value, readme_value, digits, unit=""):
    """Assert that value rounds to the README's stated value at the README's precision."""
    shown = round(value, digits)
    assert math.isclose(shown, readme_value, abs_tol=10 ** -(digits + 6)), (label, value, readme_value)
    print(f"  {label}: {value:.6g}{unit} (README: {readme_value}{unit})")


def close(label, value, table_value, rel=1e-9):
    assert math.isclose(value, table_value, rel_tol=rel, abs_tol=1e-12), (label, value, table_value)


# ---------------------------------------------------------------- checker scaling sweep

def checker_scaling():
    print("\nChecker scaling sweep (results/sweep/*.jsonl, timed samples per point)")
    rows = []
    for variant in ("AC", "AC_LTL", "CA_G", "CA_L"):
        for rec in read_jsonl(CHECKER / "results/sweep" / f"{variant}.jsonl"):
            if rec.get("op") in (None, "noise_floor") or "samples_ns" not in rec:
                continue  # 21 blocked-call rows per variant have no blocked proposal and no samples
            samples = rec["samples_ns"]
            assert len(samples) == rec["n"], (variant, rec["op"])
            # the per-point median is recomputed from the raw samples
            assert statistics.median(samples) == rec["median_ns"], (variant, rec["op"], rec.get("K"), rec.get("T"))
            rows.append(rec)

    def pooled(variant, op, K, T, N, axis):
        meds = [statistics.median(r["samples_ns"]) / 1e6 for r in rows
                if r["variant"] == variant and r["op"] == op and r["K"] == K and r["T"] == T and r["N"] == N
                and axis in (r.get("axes") or [])]
        assert meds, (variant, op, K, T, N, axis)
        return statistics.median(meds), len(meds)

    def table(name, variant, op, K, T):
        meds = [float(r["median_ms"]) for r in read_csv(CHECKER / "results/analysis/csv" / name)
                if r["variant"] == variant and r["op"] == op and int(r["K"]) == K and int(r["T"]) == T
                and int(r["N"]) == 32]
        return statistics.median(meds)

    print(" One check (verify) at 16 contracts, 16 calls, 32 tools; median over 3 rule-set seeds:")
    for variant, readme, digits, name in (("AC", 0.095, 3, "ACORN"), ("CA_G", 0.22, 2, "ContrAgent core"),
                                          ("CA_L", 3.2, 1, "ContrAgent LiveEnforcer")):
        value, n = pooled(variant, "verify", 16, 16, 32, "K")
        assert n == 3
        close(f"{variant} base vs T.csv", value, table("T.csv", variant, "verify", 16, 16), rel=1e-6)
        stated(f"{name} ({variant})", value, readme, digits, " ms")

    print(" ContrAgent LiveEnforcer (CA_L) verify:")
    value, n = pooled("CA_L", "verify", 16, 256, 32, "T")
    assert n == 3
    close("CA_L T=256 vs T.csv", value, table("T.csv", "CA_L", "verify", 16, 256), rel=1e-6)
    stated("trace length 256 (16 contracts)", value, 81, 0, " ms")
    value, n = pooled("CA_L", "verify", 256, 16, 32, "K")
    assert n == 3
    close("CA_L K=256 vs K.csv", value, table("K.csv", "CA_L", "verify", 256, 16), rel=1e-6)
    stated("256 contracts (trace length 16)", value, 50, 0, " ms")
    value, n = pooled("CA_L", "verify", 256, 256, 32, "KxT")
    assert n == 1  # the K x T grid has one seed
    close("CA_L 256x256 vs KxT.csv", value, table("KxT.csv", "CA_L", "verify", 256, 256), rel=1e-6)
    stated("256 contracts x trace length 256", value / 1000, 1.26, 2, " s")


# ---------------------------------------------------------------- cost accounting

def kv4_shares(path):
    """Decode, prefill and residual share of episode wall time for one logged cell."""
    wall = prefill = decode = 0.0
    episodes = 0
    for rec in read_jsonl(path):
        if rec.get("error"):
            continue
        episodes += 1
        wall += float(rec.get("wall_s") or 0.0)
        for d in rec.get("decisions") or []:
            prefill += float(d.get("t_prefill") or 0.0)
            decode += float(d.get("t_decode") or 0.0)
    return {"decode": decode / wall, "prefill": prefill / wall, "residual": (wall - prefill - decode) / wall}, episodes


def cost_accounting():
    print("\nCost accounting from saved logs")
    fig_a = {r["cell"]: r for r in read_csv(COST / "results/fig_a_time.csv") if r["exp"] == "KV4"}
    cells = ("4b_STEP_M_native_na_cuda", "4b_STABLE_native_far_cuda",
             "8b_STEP_M_native_na_cuda", "8b_STABLE_native_far_cuda")
    sources = {
        # the live vLLM run's data/ holds copies of the two 4B cells (host name redacted only)
        "4b_STEP_M_native_na_cuda": [LIVE / "data/4b_STEP_M_native_na_cuda.jsonl"],
        "4b_STABLE_native_far_cuda": [LIVE / "data/4b_STABLE_native_far_cuda.jsonl"],
    }
    shares = {}
    print(" Time split of the four native cells of the tool-count scaling study:")
    for cell in cells:
        candidates = sources.get(cell, []) + [TOOL_COUNT / "results/cells" / f"{cell}.jsonl"]
        path = next((p for p in (find(c) for c in candidates) if p), None)
        table = {k: float(fig_a[cell][f"{k}_share"]) for k in ("decode", "prefill", "residual")}
        if path:
            shares[cell], n = kv4_shares(path)
            assert n == int(fig_a[cell]["n_episodes"]), cell
            for k in table:
                close(f"{cell} {k}", shares[cell][k], table[k], rel=1e-9)
            origin = f"recomputed from {path.relative_to(ROOT)}"
        else:
            shares[cell] = table
            origin = "per-episode log not in the collection; value from results/fig_a_time.csv"
        s = shares[cell]
        print(f"  {cell}: decode {100 * s['decode']:.2f}%, prefill {100 * s['prefill']:.2f}%, "
              f"residual {100 * s['residual']:.3f}% ({origin})")
    for key, low, high, digits in (("decode", 90.5, 95.6, 1), ("prefill", 4.3, 9.4, 1), ("residual", 0.11, 0.13, 2)):
        values = [100 * shares[c][key] for c in cells]
        stated(f"{key} share, lowest cell", min(values), low, digits, "%")
        stated(f"{key} share, highest cell", max(values), high, digits, "%")

    print(" Share of generation time spent on refused decisions, procedure-contract study (4B, Mac):")
    refusals = {r["arm"]: r for r in read_csv(COST / "results/fig_b_refusals.csv") if r["exp"] == "KV7"}
    tools = {d: set(v) for d, v in json.loads((COST / "results/fig_b_native_tools.json").read_text())["KV7"].items()}
    for arm, readme in (("P_BARE", 19.0), ("P_GUIDE", 14.0), ("P_HIDE", 11.6), ("P_MASK", 0.8)):
        table = float(refusals[arm]["share_gen_time"])
        episodes_path = PROCEDURE / "results/cells" / f"4b_{arm}_native_mps.episodes.jsonl"
        decisions_path = find(PROCEDURE / "results/cells" / f"4b_{arm}_native_mps.decisions.jsonl")
        if episodes_path.exists() and decisions_path:
            errored = {(e["domain"], e["id"]) for e in read_jsonl(episodes_path) if e.get("error")}
            refused = total = 0.0
            for d in read_jsonl(decisions_path):
                if (d["domain"], d["id"]) in errored:
                    continue
                gen = float(d.get("t_prefill") or 0.0) + float(d.get("t_decode") or 0.0)
                total += gen
                call = d.get("call")
                name = call.get("name") if isinstance(call, dict) else None
                outcome = d.get("outcome")
                if outcome in ("blocked", "refused_procedure") or (
                        outcome == "refused_unlisted" and name in tools.get(d["domain"], set())):
                    refused += gen
            value = refused / total
            close(f"refused share {arm}", value, table, rel=1e-9)
            origin = f"recomputed from {decisions_path.relative_to(ROOT)}"
        else:
            value = table
            origin = "per-decision log not in the collection; value from results/fig_b_refusals.csv"
        stated(f"{arm} ({origin})", 100 * value, readme, 1, "%")


# ---------------------------------------------------------------- live vLLM run

def live_vllm():
    print("\nLive vLLM run (results/raw/<cell>.jsonl, one row per timed request; concurrency 1, both repetitions)")
    pooled = {(r["condition"], r["subset"]): r for r in read_csv(LIVE / "results/analysis/csv/pooled.csv")}
    requests = defaultdict(list)
    for r in read_csv(LIVE / "results/analysis/csv/requests.csv"):
        requests[r["cell"]].append(r)
    expected = {
        ("DYNAMIC", "on"): (36, 0.76), ("DYNAMIC", "off"): (92, None),
        ("STABLE", "on"): (27, 0.93), ("STABLE", "off"): (177, None),
        ("STABLE200", "on"): (78, 0.98), ("STABLE200", "off"): (3453, None),
    }
    names = {"DYNAMIC": "changing list", "STABLE": "stable list", "STABLE200": "stable list, 200 tools"}
    for (policy, cache), (ttft_ms, share) in expected.items():
        rows = []
        for rep in (1, 2):
            cell = f"{policy}_{cache}_c1_r{rep}"
            raw = read_jsonl(LIVE / "results/raw" / f"{cell}.jsonl")
            assert all(r["status"] == 200 and r["error"] is None for r in raw), cell
            assert len(raw) == len(requests[cell]), cell
            for a, b in zip(raw, requests[cell]):  # the per-request table is the raw rows
                assert (a["key"], a["i"]) == (b["key"], int(b["i"])), cell
                close(f"{cell} ttft", a["ttft_s"], float(b["ttft_s"]), rel=1e-12)
            rows += raw
        later = [r["ttft_s"] for r in rows if r["i"] > 0]
        median_later = statistics.median(later)
        condition = f"{policy}_{cache}_c1"
        close(f"{condition} later TTFT", median_later, float(pooled[(condition, "later")]["ttft_med_s"]), rel=1e-12)
        stated(f"{names[policy]}, cache {cache}: median TTFT of later decisions", 1000 * median_later,
               ttft_ms, 0, " ms")
        cached = sum(r["cached_tokens"] for r in rows) / sum(r["prompt_tokens"] for r in rows)
        close(f"{condition} cached share", cached, float(pooled[(condition, "all")]["cached_share"]), rel=1e-12)
        if share is not None:
            stated(f"{names[policy]}, cache on: cached share of prompt tokens", cached, share, 2)
        else:
            assert cached == 0, condition


def main():
    checker_scaling()
    cost_accounting()
    live_vllm()
    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
