"""Gate G1, equivalence (REQUEST.md §6). Every variant and the oracle must give the same verdict
for every tool at every position of generated traces, for

  (a) the admissible set, on ONE long-lived session per variant that keeps committing the trace
      after each probe (so a probe that leaks state shows up later), and
  (b) verify of every tool on a fresh session built to that position, and for CA_G also in the
      cold state (right after a probe that was undone).

Battery: templates PREC / ATMOST / OBL / mixed x N in {8, 32} x K in {1, 4, 16, 64 (N=32)} x
3 seeds, traces of 40 calls. Pass = 0 disagreements.

    python -I -B scripts/gate_g1.py  ->  results/gates/g1.json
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

VARIANTS = ["AC", "AC_LTL", "CA_G", "CA_L"]
MIXES = {"PREC": ("PREC",), "ATMOST": ("ATMOST",), "OBL": ("OBL",), "MIX": G.MIX}
T_LEN = 40
VERIFY_AT = (0, 1, 5, 20, 40)


def main():
    common.use_rv1_vendor()
    common.check_vendor()
    t0 = time.time()
    cases, fails = 0, []
    checks = 0
    pairs = blocked = 0
    tmp = Path(tempfile.mkdtemp(prefix="rv1_g1_"))
    for mix_name, mix in MIXES.items():
        for n in (8, 32):
            for k in (1, 4, 16, 64):
                if k == 64 and n == 8:
                    continue
                for seed in (1, 2, 3):
                    ts = G.tools(n)
                    rs = G.rules(n, k, seed, mix=mix)
                    tr = G.trace(rs, ts, T_LEN, seed)
                    want = [oracle.admissible(rs, tr[:t], ts) for t in range(T_LEN + 1)]
                    cases += 1
                    pairs += sum(len(ts) for _ in want)
                    blocked += sum(len(ts) - len(w) for w in want)
                    for v in VARIANTS:
                        ck = C.make(v)
                        wd = tmp / f"{mix_name}_{n}_{k}_{seed}_{v}"
                        ck.prepare(rs, wd)
                        comp = ck.setup(rs, wd)
                        if ck.n_contracts(comp) != k:
                            fails.append({"case": [mix_name, n, k, seed], "variant": v, "what": "contract count",
                                          "got": ck.n_contracts(comp)})
                        st = ck.session(comp)
                        for t in range(T_LEN + 1):
                            got = ck.admissible(st, ts)
                            checks += len(ts)
                            if got != want[t]:
                                fails.append({"case": [mix_name, n, k, seed], "variant": v, "what": "admissible",
                                              "T": t, "got": got, "want": want[t]})
                            if t < T_LEN:
                                ck.commit(st, tr[t])
                        for t in VERIFY_AT:
                            for tool in ts:
                                modes = ["warm", "cold"] if v == "CA_G" else ["warm"]
                                for mode in modes:
                                    s2 = ck.build(comp, tr[:t])
                                    if mode == "cold":
                                        ck.make_cold(s2, tr[t])
                                    got = ck.verify(s2, tool)
                                    checks += 1
                                    if got != (tool in want[t]):
                                        fails.append({"case": [mix_name, n, k, seed], "variant": v,
                                                      "what": f"verify_{mode}", "T": t, "tool": tool,
                                                      "got": got})
                    print(f"{mix_name:6s} N={n:2d} K={k:2d} seed={seed}: failures so far {len(fails)}", flush=True)
    blocked_share = blocked / pairs
    out = {"PASS": not fails, "cases": cases, "checks": checks, "n_fail": len(fails), "failures": fails[:50],
           "variants": VARIANTS, "seconds": time.time() - t0, "oracle_blocked_share": blocked_share}
    (common.RESULTS / "gates").mkdir(parents=True, exist_ok=True)
    (common.RESULTS / "gates" / "g1.json").write_text(json.dumps(out, indent=1))
    print(f"G1 {'PASS' if not fails else 'FAIL'}: {cases} rule sets x {len(VARIANTS)} variants, {checks} verdicts, "
          f"{len(fails)} disagreements, oracle blocks {blocked_share:.1%} of (position, tool) pairs, {out['seconds']:.0f} s")


if __name__ == "__main__":
    main()
