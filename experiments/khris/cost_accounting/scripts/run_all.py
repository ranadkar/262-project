"""RV2 driver.

    python -I -B scripts/run_all.py gates              # G3, G1, G2; writes results/gates.{json,md}; exit 1 on failure
    python -I -B scripts/run_all.py figures [--tok8b pending|4b]
                                                       # needs a passing results/gates.json; Figures A-C,
                                                       # G4, comparisons, results/*.csv, tables.md, summary.json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fig_a  # noqa: E402
import fig_b  # noqa: E402
import fig_c  # noqa: E402
import gates  # noqa: E402
import readers  # noqa: E402
from common import B, ENGINE, ENGINE_CAVEAT, KV6_ARMS, KV7_ARMS, KV8_ARMS, RESULTS, SEED, SRC, sha256  # noqa: E402

FOUR_NATIVE = ["4b_STEP_M_native_na_cuda", "4b_STABLE_native_far_cuda", "8b_STEP_M_native_na_cuda",
               "8b_STABLE_native_far_cuda"]


def write_csv(path, rows):
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in keys})


def file_hashes(cells):
    return {str(f): sha256(f) for by in cells.values() for c in by.values() for f in c["files"]}


# ---------------------------------------------------------------------------------------------


def run_gates(cells, protocol="A1"):
    a1 = protocol == "A1"
    stem = "gates_A1" if a1 else "gates"
    g3 = gates.g3(cells)
    g3_ok = all(not v["mismatch"] for v in g3.values())
    g1 = gates.g1(cells, a1=a1)
    g2 = gates.g2(cells)
    ok = g3_ok and all(r["pass"] for r in g1) and all(r["pass"] for r in g2)
    out = {"run_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "protocol": protocol, "pass": ok,
           "G1": {"pass": all(r["pass"] for r in g1), "n": len(g1), "failed": [r for r in g1 if not r["pass"]], "rows": g1},
           "G2": {"pass": all(r["pass"] for r in g2), "n": len(g2), "failed": [r for r in g2 if not r["pass"]], "rows": g2},
           "G3": {"pass": g3_ok, **{k: {kk: vv for kk, vv in v.items() if kk != "files"} for k, v in g3.items()}},
           "input_sha256": file_hashes(cells)}
    (RESULTS / f"{stem}.json").write_text(json.dumps(out, indent=1, default=str))
    md = [f"# RV2 gates, protocol {protocol} ({out['run_utc']})", "", f"Overall: **{'PASS' if ok else 'FAIL'}**", ""]
    for g in ("G1", "G2"):
        md += [f"## {g}: {'PASS' if out[g]['pass'] else 'FAIL'} ({out[g]['n'] - len(out[g]['failed'])} of {out[g]['n']})",
               "", "| check | mine | stated | pass |", "|---|---|---|---|"]
        md += [f"| {r['check']} | {r['mine']:.4f} | {r['stated']} | {'yes' if r['pass'] else '**NO**'} |"
               if isinstance(r["mine"], float) else f"| {r['check']} | {r['mine']} | {r['stated']} | {'yes' if r['pass'] else '**NO**'} |"
               for r in out[g]["rows"]]
        md.append("")
    md += [f"## G3: {'PASS' if g3_ok else 'FAIL'}", "", "| source | files checked | mismatch | no checksum entry |", "|---|---|---|---|"]
    for k, v in g3.items():
        md.append(f"| {k} | {v['checked']} | {', '.join(v['mismatch']) or 'none'} | {', '.join(v['missing_entry']) or 'none'} |")
    (RESULTS / f"{stem}.md").write_text("\n".join(md) + "\n")
    return ok, out


# ---------------------------------------------------------------------------------------------


def fig_a_rows(cells):
    order = ([c for c in sorted(cells["KV4"]) if c.endswith("_cuda")] + [c for c in sorted(cells["KV4"]) if c.endswith("_mps")])
    rows = []
    for cid in order:
        rows.append(fig_a.cell_row(cells["KV4"][cid], B=B, seed=SEED))
    for exp in ("KV6", "KV7", "KV8"):
        for cid in sorted(cells[exp]):
            rows.append(fig_a.cell_row(cells[exp][cid], B=B, seed=SEED))
    for r in rows:
        r["engine"] = ENGINE
        r["caveat"] = ENGINE_CAVEAT
        r["group"] = (f"{r['exp']} {r['device']}") if r["exp"] == "KV4" else r["exp"]
    return rows


def _arm_of(cid):
    return cid.split("_", 1)[1].rsplit("_native", 1)[0].rsplit("_pooled", 1)[0]


def fig_b_rows(cells):
    rows, contrasts = [], []
    kv6_tools = fig_b.native_tools([e for c in ("4b_NONE_native_cuda", "8b_NONE_native_cuda")
                                    for e in cells["KV6"][c]["episodes"]])
    groups = []
    for mdl, cat in (("4b", "native"), ("8b", "native"), ("4b", "pooled")):
        arms = {a: cells["KV6"][f"{mdl}_{a}_{cat}_cuda"] for a in KV6_ARMS}
        groups.append(("KV6", f"{mdl} {cat}", arms, kv6_tools,
                       [("BLOCK", "STABLE"), ("BLOCK", "STEP")]))
    kv7_tools = fig_b.native_tools(cells["KV7"]["4b_NONE_native_mps"]["episodes"])
    groups.append(("KV7", "4b native", {a: cells["KV7"][f"4b_{a}_native_mps"] for a in KV7_ARMS}, kv7_tools,
                   [("P_BARE", "P_MASK"), ("P_GUIDE", "P_MASK"), ("P_BARE", "P_HIDE"), ("P_GUIDE", "P_HIDE")]))
    kv8_tools = fig_b.native_tools(cells["KV8"]["4b_BASE_native_mps"]["episodes"])
    groups.append(("KV8", "4b native", {a: cells["KV8"][f"4b_{a}_native_mps"] for a in KV8_ARMS}, kv8_tools,
                   [("P_BARE", "P_MASK"), ("P_GUIDE", "P_MASK"), ("P_BARE", "P_HIDE"), ("P_GUIDE", "P_HIDE"),
                    ("H_BARE", "H_MASK"), ("H_GUIDE", "H_MASK"), ("H_BARE", "H_HIDE"), ("H_GUIDE", "H_HIDE")]))
    for exp, label, arms, tools, pairs in groups:
        for a, c in arms.items():
            r = {"exp": exp, "group": label, "arm": a, "cell": c["cell"], **fig_b.arm_row(c["episodes"], tools, B=B, seed=SEED)}
            rows.append(r)
        for x, y in pairs:
            est, lo, hi, n = fig_b.contrast(arms[x]["episodes"], arms[y]["episodes"], tools, B=B, seed=SEED)
            contrasts.append({"exp": exp, "group": label, "contrast": f"{x} - {y}", "n_pairs": n,
                              "diff_share_gen_time": est, "lo": lo, "hi": hi, "excludes_0": lo > 0 or hi < 0})
    tool_sets = {"KV6": {k: sorted(v) for k, v in kv6_tools.items()}, "KV7": {k: sorted(v) for k, v in kv7_tools.items()},
                 "KV8": {k: sorted(v) for k, v in kv8_tools.items()}}
    return rows, contrasts, tool_sets


def fig_c_rows(cells, tok8b):
    tok = fig_c.load_tokenizer_4b()
    rows = []
    order = FOUR_NATIVE + [c for c in sorted(cells["KV4"]) if c not in FOUR_NATIVE]
    for cid in order:
        mdl = cid.split("_", 1)[0]
        if mdl == "8b" and tok8b != "4b":
            if cid in FOUR_NATIVE:
                rows.append({"exp": "KV4", "cell": cid, "status": "pending: 8B tokenizer not local (REQUEST §5.4)"})
            continue
        if mdl == "4b" or cid in FOUR_NATIVE:
            r = fig_c.cell_row(cells["KV4"][cid], tok)
            r["tokenizer"] = "Qwen3-4B-Instruct-2507 cdbee75f (local copy)"
            r["status"] = "computed" if mdl == "4b" else "computed with the 4B tokenizer (option b, REQUEST §5.4)"
            r["primary_cell"] = cid in FOUR_NATIVE
            rows.append(r)
    return rows


# ---------------------------------------------------------------------------------------------


def _rng(vals, nd):
    return (round(min(vals), nd), round(max(vals), nd))


def comparisons(a_rows, b_rows, c_rows):
    out = []
    A = {r["cell"]: r for r in a_rows if r["exp"] == "KV4"}
    four = [A[c] for c in FOUR_NATIVE]
    dec = [100 * r["decode_share"] for r in four]
    pre = [100 * r["prefill_share"] for r in four]
    res = [100 * r["residual_share"] for r in four]
    ms = [r["residual_ms_per_exec_call"] for r in four]

    def add(q, src, quoted, mine, rep):
        out.append({"quote": q, "source": src, "quoted": quoted, "mine": mine, "reproduced": rep})

    for name, vals, quoted, nd in (("decode share %", dec, (90, 96), 0), ("prefill share %", pre, (4, 9), 0)):
        r = _rng(vals, nd)
        add(name, "AGENTS.md (2026-11-15), four native KV4 CUDA cells", f"{quoted[0]}–{quoted[1]}",
            f"{min(vals):.2f}–{max(vals):.2f}", r == tuple(float(x) for x in quoted))
    r = _rng(res, 1)
    add("residual share % (tools + controller + Python)", "AGENTS.md", "0.1", f"{min(res):.3f}–{max(res):.3f}", r == (0.1, 0.1))
    add("residual per executed call < 5 ms", "AGENTS.md", "under 5 ms per call", ", ".join(f"{x:.2f}" for x in ms),
        all(x < 5 for x in ms))
    for name, vals, quoted, nd in (("decode share %", dec, (90.5, 95.6), 1), ("prefill share %", pre, (4.3, 9.4), 1),
                                   ("residual share %", res, (0.11, 0.13), 2), ("residual ms per executed call", ms, (4.5, 5.5), 1)):
        r = _rng(vals, nd)
        add(name, "read-only check (week of 2026-11-30)", f"{quoted[0]}–{quoted[1]}",
            f"{min(vals):.3f}–{max(vals):.3f}", r == quoted)
    quoted_b = {("KV7", "4b native", "P_BARE"): 19.0, ("KV7", "4b native", "P_GUIDE"): 14.0,
                ("KV7", "4b native", "P_HIDE"): 11.5, ("KV7", "4b native", "P_MASK"): 0.8,
                ("KV7", "4b native", "BASE"): 5.7, ("KV8", "4b native", "P_BARE"): 15.2,
                ("KV8", "4b native", "P_GUIDE"): 10.5, ("KV8", "4b native", "P_HIDE"): 8.4,
                ("KV8", "4b native", "P_MASK"): 0.4, ("KV6", "4b native", "BLOCK"): 4.8,
                ("KV6", "4b native", "STEP"): 5.4, ("KV6", "4b native", "STABLE"): 3.5,
                ("KV6", "4b native", "APPEND"): 2.9, ("KV6", "8b native", "BLOCK"): 13.2,
                ("KV6", "8b native", "STEP"): 16.2, ("KV6", "8b native", "STABLE"): 8.8,
                ("KV6", "8b native", "APPEND"): 9.5}
    Bm = {(r["exp"], r["group"], r["arm"]): r for r in b_rows}
    for k, q in quoted_b.items():
        m = 100 * Bm[k]["share_gen_time"]
        add(f"refused share of generation time, {k[0]} {k[1]} {k[2]}", "read-only check (definition unknown)",
            f"{q:.1f}", f"{m:.2f} (secondary {100 * Bm[k]['share_gen_time_secondary']:.2f})", round(m, 1) == q)
    hinted = [100 * Bm[("KV8", "4b native", a)]["share_gen_time"] for a in ("HINT", "H_BARE", "H_GUIDE", "H_HIDE", "H_MASK", "H_APPEND")]
    add("refused share of generation time, KV8 hinted arms (range)", "read-only check", "2.1–5.1",
        f"{min(hinted):.2f}–{max(hinted):.2f}", _rng(hinted, 1) == (2.1, 5.1))
    C = {r["cell"]: r for r in c_rows if r.get("status", "").startswith("computed")}
    have = [c for c in FOUR_NATIVE if c in C]
    for s in ("S1_wrapper_keys", "S2_wrapper_names_keys"):
        for suf in ("", "_majority", "_no_eot"):
            vals = [100 * C[c][s + suf] for c in have]
            if not vals:
                continue
            add(f"{s}{suf} % of output tokens over {len(have)} of the 4 native cells", "AGENTS.md (2026-11-15)", "40–58",
                f"{min(vals):.1f}–{max(vals):.1f}" + ("" if len(have) == 4 else " (8B pending)"),
                _rng(vals, 0) == (40.0, 58.0) if len(have) == 4 else None)
    return out


# ---------------------------------------------------------------------------------------------


def pct(x, nd=1):
    return "–" if x is None else f"{100 * x:.{nd}f}"


def tables_md(a_rows, b_rows, b_con, c_rows, comp, tok8b):
    L = ["# RV2 tables", "", f"Generated by `scripts/run_all.py figures` (B = {B}, seed {SEED}). Engine: {ENGINE}.",
         f"Caveat: {ENGINE_CAVEAT}", ""]
    L += ["## Figure A: where the time goes", "",
          "Shares of episode wall time (ratio of sums over the cell; 95% bootstrap over episodes). Residual R = wall − prefill − decode."
          " KV6–KV8 split R into R_gen (inside generate, outside the two timers) and R_loop (outside generate).", "",
          "| group | cell | model | device / GPU or host | prefix reuse | episodes | decisions | exec calls | wall s/ep | decode % | prefill % | residual % | prefill s/dec | decode s/dec | R ms/dec | R ms/exec call | R_gen % | R_loop % | R_gen ms/dec | R_loop ms/exec call |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    def num(x, nd=1):
        return "–" if x is None else f"{x:.{nd}f}"

    for r in a_rows:
        rg, rl = num(r["r_gen_ms_per_dec"]), num(r["r_loop_ms_per_exec_call"])
        L.append(f"| {r['group']} | {r['cell']} | {r['model']} | {r['device']} / {r['gpu_or_host']} | {r['prefix_reuse']} | "
                 f"{r['n_episodes']} | {r['n_decisions']} | {r['n_exec_calls']} | {r['wall_s_per_episode']:.1f} | "
                 f"{pct(r['decode_share'])} [{pct(r['decode_share_lo'])}, {pct(r['decode_share_hi'])}] | "
                 f"{pct(r['prefill_share'])} [{pct(r['prefill_share_lo'])}, {pct(r['prefill_share_hi'])}] | "
                 f"{pct(r['residual_share'], 2)} [{pct(r['residual_share_lo'], 2)}, {pct(r['residual_share_hi'], 2)}] | "
                 f"{r['prefill_s_per_dec']:.3f} | {r['decode_s_per_dec']:.2f} | {r['residual_ms_per_dec']:.1f} | "
                 f"{r['residual_ms_per_exec_call']:.1f} | {pct(r['r_gen_share'], 2)} | {pct(r['r_loop_share'], 2)} | "
                 f"{rg} | {rl} |")
    L += ["", "What the residual contains:", "", f"- KV4: {fig_a.RESIDUAL_CONTENTS['KV4']}",
          f"- KV6/KV7/KV8: {fig_a.RESIDUAL_CONTENTS['loop']}",
          "- KV4 executed calls = model-written calls ACORN executed + fast-forward steps; KV6–KV8 = decisions with outcome `executed`.", ""]
    L += ["## Figure B: cost of refused calls", "", fig_b.SCOPE, "",
          "Primary refusal = enforcer block, procedure refusal, or a call to a real tool the arm withheld; secondary adds invented names and other-domain tools. Shares are of the arm's totals (ratio of sums; 95% bootstrap over episodes).", "",
          "| exp | group | arm | episodes | decisions | dec/ep | refused (prim.) | refused (sec.) | mask override dec. | mask name-rewrite dec. | gen time % | output tok % | computed prompt % | gen time % (sec.) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in b_rows:
        L.append(f"| {r['exp']} | {r['group']} | {r['arm']} | {r['n_episodes']} | {r['n_decisions']} | {r['decisions_per_episode']:.2f} | "
                 f"{r['refused_primary']} | {r['refused_secondary']} | {r['mask_override_decisions']} | {r['mask_name_rewrite_decisions']} | "
                 f"{pct(r['share_gen_time'])} [{pct(r['share_gen_time_lo'])}, {pct(r['share_gen_time_hi'])}] | "
                 f"{pct(r['share_out_tokens'])} | {pct(r['share_computed_prompt'])} | {pct(r['share_gen_time_secondary'])} |")
    L += ["", "Paired contrasts (primary share of generation time, percentage points; paired by task, 95% bootstrap):", "",
          "| exp | group | contrast | pairs | difference | 95% CI | excludes 0 |", "|---|---|---|---|---|---|---|"]
    for r in b_con:
        L.append(f"| {r['exp']} | {r['group']} | {r['contrast']} | {r['n_pairs']} | {100 * r['diff_share_gen_time']:+.1f} | "
                 f"[{100 * r['lo']:+.1f}, {100 * r['hi']:+.1f}] | {'yes' if r['excludes_0'] else 'no'} |")
    L += ["", "## Figure C: output tokens fixed by the grammar (KV4)", "",
          "Share of output tokens per category (fractional assignment; majority in the CSV). S1 = wrapper + argument keys; S2 = wrapper + tool names + argument keys. End-of-turn is its own category.", "",
          "| cell | status | decisions | wrapper % | tool name % | arg key % | arg value % | free text % | malformed % | end-of-turn % | S1 % | S2 % | S1 % maj. | S2 % maj. | S2 % no eot | retok ≠ n_out |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in c_rows:
        if not r.get("status", "").startswith("computed"):
            L.append(f"| {r['cell']} | {r['status']} | | | | | | | | | | | | | | |")
            continue
        L.append(f"| {r['cell']}{' (primary)' if r['primary_cell'] else ''} | {r['status']} | {r['n_decisions']} | {pct(r['share_wrapper'])} | {pct(r['share_name'])} | "
                 f"{pct(r['share_key'])} | {pct(r['share_value'])} | {pct(r['share_free'])} | {pct(r['share_malformed'])} | "
                 f"{pct(r['share_end_of_turn'])} | {pct(r['S1_wrapper_keys'])} | {pct(r['S2_wrapper_names_keys'])} | "
                 f"{pct(r['S1_wrapper_keys_majority'])} | {pct(r['S2_wrapper_names_keys_majority'])} | "
                 f"{pct(r['S2_wrapper_names_keys_no_eot'])} | {r['fidelity_mismatch_decisions']} of {r['n_decisions']} |")
    L += ["", "## Earlier quoted numbers", "", "| quote | source | quoted | mine | reproduced |", "|---|---|---|---|---|"]
    for r in comp:
        rep = "pending" if r["reproduced"] is None else ("yes" if r["reproduced"] else "**no**")
        L.append(f"| {r['quote']} | {r['source']} | {r['quoted']} | {r['mine']} | {rep} |")
    return "\n".join(L) + "\n"


def run_figures(cells, tok8b):
    g = json.loads((RESULTS / "gates_A1.json").read_text())
    if not g["pass"] or g.get("protocol") != "A1":
        raise SystemExit("gates did not pass; figures not computed")
    if g["input_sha256"] != file_hashes(cells):
        raise SystemExit("inputs changed since the gates ran")
    a = fig_a_rows(cells)
    b, bc, tool_sets = fig_b_rows(cells)
    c = fig_c_rows(cells, tok8b)
    g4 = {r["cell"]: r["fidelity_mismatch_rate"] for r in c if r.get("status", "").startswith("computed")}
    g4_ok = all(v <= 0.10 for v in g4.values())
    comp = comparisons(a, b, c)
    write_csv(RESULTS / "fig_a_time.csv", a)
    write_csv(RESULTS / "fig_b_refusals.csv", b)
    write_csv(RESULTS / "fig_b_contrasts.csv", bc)
    write_csv(RESULTS / "fig_c_tokens.csv", c)
    write_csv(RESULTS / "comparisons.csv", comp)
    (RESULTS / "fig_b_native_tools.json").write_text(json.dumps(tool_sets, indent=1))
    (RESULTS / "tables.md").write_text(tables_md(a, b, bc, c, comp, tok8b))
    summ = {"run_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "B": B, "seed": SEED, "tok8b": tok8b,
            "G4": {"pass": g4_ok, "mismatch_rate": g4}, "fig_a": a, "fig_b": b, "fig_b_contrasts": bc, "fig_c": c,
            "comparisons": comp}
    (RESULTS / "summary.json").write_text(json.dumps(summ, indent=1, default=str))
    if not g4_ok:
        print("G4 FAILED: retokenization differs from n_out in > 10% of decisions in some cell", file=sys.stderr)
        return 1
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["gates", "figures"])
    ap.add_argument("--tok8b", default="pending", choices=["pending", "4b"])
    ap.add_argument("--protocol", default="A1", choices=["original", "A1"], help="gates only; original = REQUEST §5 before A1")
    args = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    cells = readers.load_all()
    if args.step == "gates":
        ok, out = run_gates(cells, args.protocol)
        print(f"gates: {'PASS' if ok else 'FAIL'}  G1 {out['G1']['n'] - len(out['G1']['failed'])}/{out['G1']['n']}  "
              f"G2 {out['G2']['n'] - len(out['G2']['failed'])}/{out['G2']['n']}  G3 {'PASS' if out['G3']['pass'] else 'FAIL'}")
        sys.exit(0 if ok else 1)
    sys.exit(run_figures(cells, args.tok8b))


if __name__ == "__main__":
    main()
