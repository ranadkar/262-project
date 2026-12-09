"""Gate G1 on the rule sets added after the checkpoint (REQUEST.md §12), before they are timed.

The exact rule lists and traces the full grid times, checked against the oracle with the same
two checks as gate_g1.py (admissible set on one long-lived session at every position 0..T_max;
verify of every tool on fresh sessions at T in {0, 8, 16}, CA_G also cold):

  PRECM   m in {1, 2, 4, 8, 16}, N 32, K 16, seeds 1-3           AC, AC_LTL, CA_G, CA_L
  pure    PREC / ATMOST / OBL, N 32, K 256, seeds 1-3            AC, AC_LTL, CA_G, CA_L
          (K < 256 are prefixes of these lists on the same trace)
  K_ext   mixed, N 32, K 512 and 1024, seeds 1-3                 AC, AC_LTL
  AC_C    every list above with K <= 256, admissible only        AC_C

Pass = 0 disagreements.   python -I -B scripts/gate_g1_ext.py  ->  results/gates/g1_ext.json
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import checkers as C  # noqa: E402
import generator as G  # noqa: E402
import oracle  # noqa: E402

VERIFY_AT = (0, 8, 16)


def check(name, rs, ts, tr, variants, tmp, fails, counter):
    t_max = len(tr) - 1
    want = [oracle.admissible(rs, tr[:t], ts) for t in range(t_max + 1)]
    for v in variants:
        ck = C.make(v)
        wd = tmp / f"{name}_{v}"
        ck.prepare(rs, wd)
        comp = ck.setup(rs, wd)
        if ck.n_contracts(comp) != len(rs):
            fails.append({"case": name, "variant": v, "what": "contract count"})
        st = ck.session(comp)
        for t in range(t_max + 1):
            got = ck.admissible(st, ts)
            counter[0] += len(ts)
            if got != want[t]:
                fails.append({"case": name, "variant": v, "what": "admissible", "T": t})
            if t < t_max:
                ck.commit(st, tr[t])
        if v == "AC_C":
            continue
        for t in VERIFY_AT:
            for tool in ts:
                for mode in (["warm", "cold"] if v == "CA_G" else ["warm"]):
                    s2 = ck.build(comp, tr[:t])
                    if mode == "cold":
                        ck.make_cold(s2, tr[t])
                    counter[0] += 1
                    if ck.verify(s2, tool) != (tool in want[t]):
                        fails.append({"case": name, "variant": v, "what": f"verify_{mode}", "T": t, "tool": tool})
    counter[1] += sum(len(ts) - len(w) for w in want)
    counter[2] += sum(len(ts) for _ in want)


def main():
    common.use_rv1_vendor()
    common.check_vendor()
    t0 = time.time()
    tmp = Path(tempfile.mkdtemp(prefix="rv1_g1ext_"))
    fails, counter, cases = [], [0, 0, 0], 0
    ts = G.tools(32)
    all4 = ["AC", "AC_LTL", "CA_G", "CA_L"]
    for s in (1, 2, 3):
        for m in (1, 2, 4, 8, 16):
            rs = G.rules_precm(32, 16, m, s)
            check(f"precm_m{m}_s{s}", rs, ts, G.trace(rs, ts, 16, s), all4 + ["AC_C"], tmp, fails, counter)
            cases += 1
            print(f"PRECM m={m} seed={s}: failures so far {len(fails)}", flush=True)
        for tpl in ("PREC", "ATMOST", "OBL"):
            rs = G.rules(32, 256, s, mix=(tpl,))
            check(f"{tpl}_K256_s{s}", rs, ts, G.trace(rs, ts, 16, s), all4 + ["AC_C"], tmp, fails, counter)
            cases += 1
            print(f"{tpl} K=256 seed={s}: failures so far {len(fails)}", flush=True)
        rs1024 = G.rules(32, 1024, s)
        tr = G.trace(rs1024, ts, 16, s)
        for k in (512, 1024):
            check(f"kext_K{k}_s{s}", rs1024[:k], ts, tr, ["AC", "AC_LTL"], tmp, fails, counter)
            cases += 1
            print(f"K_ext K={k} seed={s}: failures so far {len(fails)}", flush=True)
        # AC_C on the mixed lists the one-factor sweeps use (main K_ref 256 trace; N sweep)
        rs = G.rules(32, 256, s)
        check(f"main_K256_s{s}", rs, ts, G.trace(rs, ts, 256, s)[:41], ["AC_C"], tmp, fails, counter)
        cases += 1
    out = {"PASS": not fails, "cases": cases, "checks": counter[0], "n_fail": len(fails), "failures": fails[:50],
           "oracle_blocked_share": counter[1] / counter[2], "seconds": time.time() - t0}
    (common.RESULTS / "gates" / "g1_ext.json").write_text(json.dumps(out, indent=1))
    print(f"G1-ext {'PASS' if not fails else 'FAIL'}: {cases} rule lists, {counter[0]} verdicts, {len(fails)} "
          f"disagreements, oracle blocks {out['oracle_blocked_share']:.1%} of pairs, {out['seconds']:.0f} s")


if __name__ == "__main__":
    main()
