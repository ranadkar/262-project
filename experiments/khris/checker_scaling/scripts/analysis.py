"""RV1 analysis (REQUEST.md §7 and §12). Frozen before the full sweep (sha256 in PROGRESS.md).

    python -I -B scripts/analysis.py --sweep results/sweep --part-a results/part_a --out results/analysis

Part B
- Rows: one per (variant, op, point, seed) from results/sweep/*.jsonl. Flags per row:
  reduced_reps (the >1 s rule), below_noise_floor (median < 10x that process's noise floor),
  verdict_mismatch (a timed call returned a verdict other than the oracle's).
- Curve families (axes): K, T, N (mixed rules, 3 seeds), K_PREC, K_ATMOST, K_OBL (pure templates,
  3 seeds), m (PRECM, 3 seeds), K_ext (AC and AC_LTL only, 3 seeds; kept out of the common fits),
  KxT (seed 1). One tidy CSV per family in <out>/csv/.
- Slopes (all axes but KxT): per seed, OLS of log(median) on log(x) over the points with x >= 1
  (T = 0 left out and reported apart); pooled slope = mean of the per-seed slopes (equal to OLS
  with one intercept per seed, as every seed has the same x values). 95% interval: 2,000
  bootstrap draws, each resampling the timed repetitions within every (seed, point) and
  refitting every seed; the per-seed slopes are printed as the spread. Label: "grows" if the
  interval's lower end > 0.1, "flat" if the whole interval lies in [-0.1, 0.1], else
  "not determined". Secondary: the same over x >= 16 where that leaves >= 3 points.
- Pooled point value (tables, crossings): the median over seeds of the per-seed medians.
- Crossings (labelled arithmetic): 12 ms and 120 ms (1% and 10% of a 1.20 s LLM decision): the
  first measured x whose pooled median reaches it, else "not reached inside the grid"; and the
  x at which the pooled power law reaches it, given only within 4x beyond the measured range.
  For the KxT grid: for each K the smallest T whose median reaches it.
- Predictions of REQUEST.md §8, one line each (operationalisation stated in the line).
Part A: per domain and trace position, median over (episode, position) medians; ContrAgent
split goal / non-goal and dev / test; ACORN with the probe cache off (primary) and on.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

B = 2000
SEED = 20261207
LLM_S = 1.20
THRESH = {"1%": 12.0, "10%": 120.0}
AXES = ["K", "T", "N", "K_PREC", "K_ATMOST", "K_OBL", "m", "K_ext", "KxT"]
XFIELD = {"K": "K", "T": "T", "N": "N", "K_PREC": "K", "K_ATMOST": "K", "K_OBL": "K", "m": "m", "K_ext": "K"}
VARIANT_NAMES = {"AC": "ACORN", "AC_C": "ACORN, probe cache on (shared, warm)", "AC_LTL": "ACORN with ContrAgent formulas",
                 "CA_G": "ContrAgent core guard_before (incremental)", "CA_L": "ContrAgent LiveEnforcer path (KV6)"}


def label(lo, hi):
    if lo > 0.1:
        return "grows"
    if lo >= -0.1 and hi <= 0.1:
        return "flat"
    return "not determined"


def load_sweep(d: Path):
    rows, floors = [], {}
    for f in sorted(d.glob("*.jsonl")):
        rs = [json.loads(x) for x in open(f) if x.strip()]
        nf = [r for r in rs if r["op"] == "noise_floor"]
        floor = max(r["median_ns"] for r in nf) if nf else None
        floors[f.name] = {r["when"]: {"median_ns": r["median_ns"], "loadavg": r.get("loadavg")} for r in nf}
        for r in rs:
            if r["op"] == "noise_floor" or "median_ns" not in r:
                continue
            r["below_noise_floor"] = floor is not None and r["median_ns"] < 10 * floor
            r["file"] = f.name
            rows.append(r)
    return rows, floors


def curve(rows, axis, variant, op):
    """{seed: [(x, row)]} for one curve."""
    out = defaultdict(list)
    for r in rows:
        if r["variant"] != variant or r["op"] != op or axis not in r.get("axes", []):
            continue
        out[r["seed"]].append((r[XFIELD[axis]], r))
    for s in out:
        out[s].sort(key=lambda p: p[0])
    return out


def _fit(xs, ys):
    b, a = np.polyfit(np.log(xs), np.log(ys), 1)
    return float(b), float(a)


def slopes(cv, rng, lo=1):
    seeds = sorted(cv)
    per = {}
    for s in seeds:
        pts = [(x, r) for x, r in cv[s] if x >= lo]
        if len(pts) < 3:
            return None
        per[s] = pts
    xs = {s: np.array([x for x, _ in per[s]], float) for s in seeds}
    smp = {s: [np.asarray(r["samples_ns"], float) for _, r in per[s]] for s in seeds}
    fits = {s: _fit(xs[s], [np.median(a) for a in smp[s]]) for s in seeds}
    pooled = float(np.mean([fits[s][0] for s in seeds]))
    boot = np.empty(B)
    for i in range(B):
        boot[i] = np.mean([_fit(xs[s], [np.median(a[rng.integers(0, a.size, a.size)]) for a in smp[s]])[0]
                           for s in seeds])
    lo_, hi_ = (float(v) for v in np.percentile(boot, [2.5, 97.5]))
    return {"slope": pooled, "ci95": [lo_, hi_], "label": label(lo_, hi_),
            "per_seed": {str(s): fits[s][0] for s in seeds}, "intercept": float(np.mean([fits[s][1] for s in seeds])),
            "x": [float(x) for x in xs[seeds[0]]], "n_seeds": len(seeds)}


def pooled_points(cv):
    by = defaultdict(list)
    for s, pts in cv.items():
        for x, r in pts:
            by[x].append(r["median_ns"] / 1e6)
    return sorted((x, statistics.median(v), min(v), max(v)) for x, v in by.items())


def crossings(pp, fit):
    out = {}
    xmax = max(x for x, *_ in pp)
    for name, th in THRESH.items():
        hit = [x for x, m, *_ in pp if m >= th]
        grid = hit[0] if hit else "not reached inside the grid"
        fitted = None
        if fit is not None and fit["slope"] > 0.05:
            xc = float(np.exp((np.log(th * 1e6) - fit["intercept"]) / fit["slope"]))
            fitted = round(xc, 1) if xc <= 4 * xmax else f"beyond 4x the measured range (> {4 * xmax:g})"
        elif fit is not None:
            fitted = "no positive trend"
        out[name] = {"first_grid_point": grid, "fitted_power_law": fitted}
    return out


def fmt_ci(s):
    if s is None:
        return "n/a"
    return f"{s['slope']:.2f} [{s['ci95'][0]:.2f}, {s['ci95'][1]:.2f}] {s['label']}"


def write_csvs(rows, out: Path):
    d = out / "csv"
    d.mkdir(parents=True, exist_ok=True)
    cols = ["axis", "x", "K", "T", "N", "m", "variant", "op", "seed", "median_ms", "p95_ms", "q1_ms", "q3_ms",
            "iqr_ms", "n", "reduced_reps", "below_noise_floor", "verdict_mismatch", "residual_nodes_at_T",
            "n_contracts", "n_admissible_oracle"]
    for axis in AXES:
        sel = [r for r in rows if axis in r.get("axes", [])]
        if not sel:
            continue
        with open(d / f"{axis}.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            for r in sorted(sel, key=lambda r: (r["variant"], r["op"], r["seed"], r["K"], r["T"], r["N"], r.get("m") or 0)):
                x = "" if axis == "KxT" else r[XFIELD[axis]]
                w.writerow([axis, x, r["K"], r["T"], r["N"], r.get("m") or "", r["variant"], r["op"], r["seed"],
                            f"{r['median_ns']/1e6:.6f}", f"{r['p95_ns']/1e6:.6f}", f"{r['q1_ns']/1e6:.6f}",
                            f"{r['q3_ns']/1e6:.6f}", f"{r['iqr_ns']/1e6:.6f}", r["n"], int(r["reduced_reps"]),
                            int(r["below_noise_floor"]), int(not r["verdict_ok"]), r.get("residual_nodes_at_T", ""),
                            r["n_contracts"], r["n_admissible_oracle"]])


def predictions(S, P, base):
    """One line per REQUEST.md §8 prediction."""
    def sl(v, op, ax):
        return S.get(f"{v}|{op}|{ax}")

    def inr(s, lo, hi):
        return s is not None and lo <= s["slope"] <= hi

    L = []
    a, b = sl("CA_L", "verify", "T"), sl("CA_L", "verify", "K")
    c, d = sl("CA_G", "verify", "K"), sl("CA_G", "verify", "T")
    e, f = sl("CA_G", "verify_cold", "T"), sl("CA_G", "admissible", "T")
    ok1 = (inr(a, 0.7, 1.2) and a["label"] == "grows" and inr(b, 0.8, 1.1) and b["label"] == "grows"
           and inr(c, 0.6, 1.1) and d is not None and d["slope"] < 0.3 and inr(e, 0.7, 1.2) and inr(f, 0.7, 1.2))
    L.append(f"1. ContrAgent grows with T and K (refined ranges). {'Held' if ok1 else 'Did not hold as written'}: "
             f"CA_L verify T {fmt_ci(a)} (pred 0.7-1.2), K {fmt_ci(b)} (0.8-1.1); CA_G warm verify K {fmt_ci(c)} "
             f"(0.6-1.1), T {fmt_ci(d)} (< 0.3); CA_G verify_cold T {fmt_ci(e)} (0.7-1.2); CA_G admissible T {fmt_ci(f)} (0.7-1.2).")
    g, h = sl("AC", "verify", "T"), sl("AC", "verify", "K")
    ok2 = g is not None and g["label"] == "flat" and inr(h, 0.6, 1.0)
    L.append(f"2. ACORN verify flat in T, grows with K. {'Held' if ok2 else 'Did not hold as written'}: "
             f"AC verify T {fmt_ci(g)} (pred flat), K {fmt_ci(h)} (pred 0.6-1.0).")
    i = sl("AC_LTL", "verify", "T")
    L.append(f"3. AC_LTL verify grows with T. {'Held' if i and i['label'] == 'grows' else 'Did not hold as written'}: {fmt_ci(i)}.")
    j, k = sl("AC", "admissible", "N"), sl("CA_L", "admissible", "N")
    vf = {v: sl(v, "verify", "N") for v in ("AC", "AC_LTL", "CA_G", "CA_L")}
    ok4 = inr(j, 0.8, 1.2) and inr(k, 0.8, 1.2) and all(s is not None and s["label"] == "flat" for s in vf.values())
    L.append(f"4. Admissible N slope 0.8-1.2 (AC, CA_L) and verify flat in N (all). {'Held' if ok4 else 'Did not hold as written'}: "
             f"admissible AC {fmt_ci(j)}, CA_L {fmt_ci(k)}; verify " + "; ".join(f"{v} {fmt_ci(s)}" for v, s in vf.items()) + ".")
    st = {v: S.get(f"{v}|setup|K") for v in ("AC", "AC_LTL", "CA_G", "CA_L")}
    st2 = {v: (s or {}).get("secondary") for v, s in ((v, S.get(f"{v}|setup|K|x16")) for v in st)}
    pc = {v: P.get(v) for v in st}
    lin = all(s is not None and 0.8 <= s["slope"] <= 1.2 for s in st2.values())
    more = pc.get("CA_G") and pc.get("AC") and min(pc["CA_G"], pc["CA_L"]) > max(pc["AC"], pc["AC_LTL"])
    L.append(f"5. Setup linear in K; ContrAgent costs more per contract than ACORN. "
             f"{'Held' if lin and more else 'Did not hold as written'} (linear read as: slope over K >= 16 within 0.8-1.2, "
             f"an operationalisation fixed after the prediction, which gave no number): setup K slope x>=1 "
             + "; ".join(f"{v} {fmt_ci(s)}" for v, s in st.items()) + "; x>=16 "
             + "; ".join(f"{v} {fmt_ci(s)}" for v, s in st2.items())
             + "; setup per contract at K=256 (us) " + ", ".join(f"{v} {pc[v]:.1f}" for v in pc if pc[v]) + ".")
    bv = {v: base.get((v, "verify")) for v in ("AC", "AC_LTL", "CA_G", "CA_L")}
    ba = {v: base.get((v, "admissible")) for v in ("CA_G", "CA_L")}
    reach120 = {v: S.get(f"{v}|admissible|reach120") for v in ("CA_G", "CA_L")}
    ok6 = all(x is not None and x < 12 for x in bv.values()) and all(x is not None and x >= 12 for x in ba.values()) \
        and all(reach120.values())
    L.append(f"6. At the base point every verify < 12 ms; CA_G and CA_L admissible >= 12 ms there and >= 120 ms inside "
             f"the grid. {'Held' if ok6 else 'Did not hold as written'}: base verify (ms) "
             + ", ".join(f"{v} {x:.3f}" for v, x in bv.items() if x is not None) + "; base admissible (ms) "
             + ", ".join(f"{v} {x:.1f}" for v, x in ba.items() if x is not None) + "; admissible >= 120 ms inside the grid: "
             + ", ".join(f"{v} {'yes' if r else 'no'}" for v, r in reach120.items()) + ".")
    return L


def part_a(d: Path):
    lines = []
    out = {}
    f = d / "part_a_contragent.jsonl"
    if f.exists():
        rows = [json.loads(x) for x in open(f) if x.strip()]
        lines += ["### Part A, ContrAgent (CA_L, LiveEnforcer path, KV6's 97 oracle episodes)", "",
                  "Median over (episode, position) medians, ms. K = contracts in the enforcer (YAML + live overlay + the "
                  "task's compiled SOP tree), N = native tools. Goal calls ground the live database (deep copy) as well.", "",
                  "| domain | K | N | positions (test/dev) | verify, non-goal | verify, goal | admissible | admissible at T=0 | admissible at max T |",
                  "|---|---|---|---|---|---|---|---|---|"]
        by = defaultdict(list)
        for r in rows:
            if r.get("verify") or r.get("admissible"):
                by[r["domain"]].append(r)
        for dom, rs in sorted(by.items()):
            K = sorted({r["n_contracts"] for r in rs})
            N = sorted({r["n_tools"] for r in rs})
            ng = [r["verify"]["median_ns"] / 1e6 for r in rs if r.get("verify") and not r["is_goal"]]
            gl = [r["verify"]["median_ns"] / 1e6 for r in rs if r.get("verify") and r["is_goal"]]
            ad = [r["admissible"]["median_ns"] / 1e6 for r in rs]
            t0 = [r["admissible"]["median_ns"] / 1e6 for r in rs if r["T"] == 0]
            tmax = max(r["T"] for r in rs)
            tm = [r["admissible"]["median_ns"] / 1e6 for r in rs if r["T"] == tmax]
            nt = sum(r["set"] == "test" for r in rs)
            med = lambda v: f"{statistics.median(v):.2f}" if v else "-"  # noqa: E731
            lines.append(f"| {dom} | {K[0]}-{K[-1]} | {N[0]}-{N[-1]} | {nt}/{len(rs) - nt} | {med(ng)} | {med(gl)} | "
                         f"{med(ad)} | {med(t0)} | {med(tm)} (T={tmax}) |")
        byT = defaultdict(lambda: defaultdict(list))
        for r in rows:
            if r.get("verify"):
                byT[r["is_goal"]][r["T"]].append(r["verify"]["median_ns"] / 1e6)
        lines += ["", "Verify by trace position, all domains pooled (ms, median; n positions):", "",
                  "| T | non-goal | goal |", "|---|---|---|"]
        for t in sorted(set(byT[False]) | set(byT[True])):
            ng, gl = byT[False].get(t, []), byT[True].get(t, [])
            lines.append(f"| {t} | " + (f"{statistics.median(ng):.2f} ({len(ng)})" if ng else "-") + " | " +
                         (f"{statistics.median(gl):.2f} ({len(gl)})" if gl else "-") + " |")
        rec = d / "part_a_contragent_recon.json"
        if rec.exists():
            lines += ["", "KV6 recon probe re-timed (bank transfer_funds#6, 26 tools, all-tools probe): " + "; ".join(
                f"{x['label']}: {x['median_ns']/1e6:.1f} ms (KV6 reported {x['kv6_reported_ms']} ms)"
                for x in json.loads(rec.read_text()))]
        out["contragent"] = len(rows)
        lines.append("")
    f = d / "part_a_acorn.jsonl"
    if f.exists():
        rows = [json.loads(x) for x in open(f) if x.strip()]
        lines += ["### Part A, ACORN (AC, P1's 60 oracle SEQ episodes, fast-forward on)", "",
                  "Median over (episode, position) medians, ms. Admissible set over all registered tools; cache off = "
                  "every probe computed (comparable to Part B); cache on = a copy of the episode's own probe cache, "
                  "as the adapter runs.", "",
                  "| domain | K | N | positions | verify | admissible, cache off | admissible, cache on | cache-on hit share |",
                  "|---|---|---|---|---|---|---|---|"]
        by = defaultdict(list)
        for r in rows:
            by[r["domain"]].append(r)
        for dom, rs in sorted(by.items()):
            v = [r["verify"]["median_ns"] / 1e6 for r in rs]
            a = [r["admissible"]["median_ns"] / 1e6 for r in rs]
            c = [r["admissible_cache_on"]["median_ns"] / 1e6 for r in rs if r.get("admissible_cache_on")]
            h = [r["cache_on_hit_share"] for r in rs if r.get("cache_on_hit_share") is not None]
            cm = f"{statistics.median(c):.3f}" if c else "-"
            hm = f"{statistics.mean(h):.2f}" if h else "-"
            lines.append(f"| {dom} | {rs[0]['n_contracts']} | {rs[0]['n_tools']} | {len(rs)} | {statistics.median(v):.3f} | "
                         f"{statistics.median(a):.3f} | {cm} | {hm} |")
        byT = defaultdict(list)
        for r in rows:
            byT[r["T"]].append(r["verify"]["median_ns"] / 1e6)
        lines += ["", "AC verify by trace position, all domains pooled: " + ", ".join(
            f"T={t} {statistics.median(v):.3f} ms ({len(v)})" for t, v in sorted(byT.items()))]
        out["acorn"] = len(rows)
    return lines, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sweep", required=True)
    ap.add_argument("--part-a", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows, floors = load_sweep(Path(a.sweep))
    rng = np.random.default_rng(SEED)
    write_csvs(rows, out)
    vo = sorted({(r["variant"], r["op"]) for r in rows})
    S, res = {}, {}
    for v, op in vo:
        for axis in AXES[:-1]:
            cv = curve(rows, axis, v, op)
            if not cv:
                continue
            prim = slopes(cv, rng, 1)
            sec = slopes(cv, rng, 16)
            pp = pooled_points(cv)
            entry = {"variant": v, "op": op, "axis": axis, "primary": prim, "secondary_x_ge_16": sec,
                     "pooled_points_ms": pp, "crossings": crossings(pp, prim) if prim else None,
                     "T0_ms": next((m for x, m, *_ in pp if x == 0), None)}
            res[f"{v}|{op}|{axis}"] = entry
            S[f"{v}|{op}|{axis}"] = prim
            S[f"{v}|{op}|{axis}|x16"] = {"secondary": sec}
    # KxT grid
    kxt = defaultdict(dict)
    for r in rows:
        if "KxT" in r.get("axes", []):
            kxt[(r["variant"], r["op"])][(r["K"], r["T"])] = r
    kxt_cross = {}
    for (v, op), cells in kxt.items():
        kxt_cross[f"{v}|{op}"] = {name: {str(K): next((T for T in sorted({t for k, t in cells if k == K})
                                                      if cells[(K, T)]["median_ns"] / 1e6 >= th), "not reached")
                                         for K in sorted({k for k, _ in cells})} for name, th in THRESH.items()}
        reach = any(c["median_ns"] / 1e6 >= 120 for c in cells.values())
        S[f"{v}|{op}|reach120"] = reach or any(
            m >= 120 for key, e in res.items() if key.startswith(f"{v}|{op}|") for _, m, *_ in e["pooled_points_ms"])
    for v in ("CA_G", "CA_L"):
        S.setdefault(f"{v}|admissible|reach120", any(
            m >= 120 for key, e in res.items() if key.startswith(f"{v}|admissible|") for _, m, *_ in e["pooled_points_ms"]))
    # base point and setup per contract
    base = {}
    for r in rows:
        if r["N"] == 32 and r["K"] == 16 and r["T"] == 16 and "K" in r.get("axes", []):
            base.setdefault((r["variant"], r["op"]), []).append(r["median_ns"] / 1e6)
    base = {k: statistics.median(v) for k, v in base.items()}
    per_contract = {}
    for v in ("AC", "AC_LTL", "CA_G", "CA_L"):
        xs = [r["median_ns"] / 1e3 / 256 for r in rows if r["variant"] == v and r["op"] == "setup" and r["K"] == 256
              and "K" in r.get("axes", [])]
        per_contract[v] = statistics.median(xs) if xs else None
    preds = predictions(S, per_contract, base)
    (out / "slopes.json").write_text(json.dumps(res, indent=1, default=str))
    (out / "kxt_crossings.json").write_text(json.dumps(kxt_cross, indent=1))
    (out / "predictions.md").write_text("\n".join(preds) + "\n")

    # ---------------- tables.md ----------------
    L = ["# RV1 tables (generated by scripts/analysis.py)", "",
         "Times in ms unless stated. Pooled value = median over seeds of the per-seed medians. Flags: R = reduced "
         "repetitions (>1 s rule), F = below 10x the noise floor, X = verdict differed from the oracle.", ""]
    flagged = [r for r in rows if r["reduced_reps"] or r["below_noise_floor"] or not r["verdict_ok"]]
    L += [f"Rows: {len(rows)}; reduced repetitions: {sum(r['reduced_reps'] for r in rows)}; below noise floor: "
          f"{sum(r['below_noise_floor'] for r in rows)}; verdict mismatches: {sum(not r['verdict_ok'] for r in rows)}.", ""]
    L += ["## Base point (N 32, K 16, T 16; mixed rules; 3 seeds)", "", "| variant | op | median | p95 | IQR | seeds |",
          "|---|---|---|---|---|---|"]
    for v, op in vo:
        rs = [r for r in rows if r["variant"] == v and r["op"] == op and r["N"] == 32 and r["K"] == 16 and r["T"] == 16
              and "K" in r.get("axes", [])]
        if rs:
            L.append(f"| {v} | {op} | {statistics.median(r['median_ns'] for r in rs)/1e6:.4f} | "
                     f"{statistics.median(r['p95_ns'] for r in rs)/1e6:.4f} | {statistics.median(r['iqr_ns'] for r in rs)/1e6:.4f} | {len(rs)} |")
    L += ["", "## Log-log slopes (pooled over 3 seeds; 95% bootstrap interval; label)", "",
          "| variant | op | axis | slope [95% CI] label (x >= 1) | per-seed slopes | slope (x >= 16) | value at x = 0 |",
          "|---|---|---|---|---|---|---|"]
    for key, e in res.items():
        p = e["primary"]
        if p is None:
            continue
        ps = ", ".join(f"{s:.2f}" for s in p["per_seed"].values())
        t0 = "" if e["T0_ms"] is None else f"{e['T0_ms']:.4f}"
        ext = " (extension)" if e["axis"] == "K_ext" else ""
        L.append(f"| {e['variant']} | {e['op']} | {e['axis']}{ext} | {fmt_ci(p)} | {ps} | "
                 f"{fmt_ci(e['secondary_x_ge_16'])} | {t0} |")
    L += ["", "## Curves (pooled median per x; [min-max over seeds])", ""]
    for key, e in res.items():
        L.append(f"- {e['variant']} {e['op']} along {e['axis']}: " + ", ".join(
            f"{x:g}: {m:.4g} [{lo:.4g}-{hi:.4g}]" for x, m, lo, hi in e["pooled_points_ms"]))
    L += ["", "## Crossings of 12 ms (1%) and 120 ms (10%) of a 1.20 s LLM decision (labelled arithmetic)", "",
          "| variant | op | axis | 12 ms: first grid point | 12 ms: fitted | 120 ms: first grid point | 120 ms: fitted |",
          "|---|---|---|---|---|---|---|"]
    for key, e in res.items():
        c = e["crossings"]
        if c is None or e["axis"] == "K_ext":
            continue
        L.append(f"| {e['variant']} | {e['op']} | {e['axis']} | {c['1%']['first_grid_point']} | {c['1%']['fitted_power_law']} | "
                 f"{c['10%']['first_grid_point']} | {c['10%']['fitted_power_law']} |")
    L += ["", "K x T grid (seed 1): for each K, the smallest T whose median reaches the threshold:", ""]
    for k, c in sorted(kxt_cross.items()):
        L.append(f"- {k}: 12 ms {c['1%']}; 120 ms {c['10%']}")
    L += ["", "## K x T grid medians (seed 1)", ""]
    for (v, op), cells in sorted(kxt.items()):
        Ks = sorted({k for k, _ in cells})
        Ts = sorted({t for _, t in cells})
        L += [f"{v} {op}:", "", "| K \\ T | " + " | ".join(str(t) for t in Ts) + " |", "|---" * (len(Ts) + 1) + "|"]
        for K in Ks:
            cellv = []
            for T in Ts:
                r = cells.get((K, T))
                cellv.append("" if r is None else f"{r['median_ns']/1e6:.4g}{' R' if r['reduced_reps'] else ''}")
            L.append(f"| {K} | " + " | ".join(cellv) + " |")
        L.append("")
    L += ["## Residual formula size at T (nodes; diagnostic; mixed rules, K 16, N 32, per seed)", "",
          "| variant | " + " | ".join(f"T={t}" for t in (0, 1, 2, 4, 8, 16, 32, 64, 128, 256)) + " |", "|---" * 11 + "|"]
    for v in ("AC", "AC_LTL", "CA_G"):
        cells = []
        for t in (0, 1, 2, 4, 8, 16, 32, 64, 128, 256):
            xs = [r.get("residual_nodes_at_T") for r in rows if r["variant"] == v and r["op"] == "verify" and "T" in r.get("axes", [])
                  and r["T"] == t]
            cells.append("/".join(str(x) for x in xs))
        L.append(f"| {v} | " + " | ".join(cells) + " |")
    L += ["", "## Setup per contract at K = 256 (us, pooled)", "",
          ", ".join(f"{v} {x:.1f}" for v, x in per_contract.items() if x is not None), ""]
    L += ["## Predictions (REQUEST.md §8)", ""] + [f"- {p}" for p in preds] + [""]
    L += ["## Noise floor and load average per process", ""]
    for fname, d in floors.items():
        L.append(f"- {fname}: " + "; ".join(f"{w} {x['median_ns']:.0f} ns, load {x['loadavg']}" for w, x in d.items()))
    if a.part_a:
        pl, _ = part_a(Path(a.part_a))
        L += ["", "## Part A, real contracts", ""] + pl
    L += ["", "## Flagged rows", ""] + [f"- {r['variant']} {r['op']} {r.get('family')} s{r['seed']} m={r.get('m')} "
                                        f"{'-'.join(r['mix'])} N={r['N']} K={r['K']} T={r['T']}: "
                                        f"{'R ' if r['reduced_reps'] else ''}{'F ' if r['below_noise_floor'] else ''}"
                                        f"{'X' if not r['verdict_ok'] else ''} median {r['median_ns']/1e6:.4g} ms n={r['n']}"
                                        for r in flagged]
    (out / "tables.md").write_text("\n".join(L) + "\n")
    print("\n".join(preds))
    print(f"wrote {out}/tables.md, slopes.json, predictions.md, csv/ ({len(rows)} rows)")


if __name__ == "__main__":
    main()
