"""On the box: compare the rerun gates G2-G5 (results/gates/*.json) and the episodes hash with
the Mac's counts (configs/gates_expected.json). Exit 1 on any difference.
    python -I -B scripts/compare_gates.py
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
exp = json.loads((ROOT / "configs" / "gates_expected.json").read_text())
g = ROOT / "results" / "gates"
g2 = json.loads((g / "g2.json").read_text())
g3 = json.loads((g / "g3.json").read_text())
g4 = json.loads((g / "g4.json").read_text())
g5 = json.loads((g / "g5.json").read_text())
have = {"g2": {"PASS": g2["PASS"], "n_runs": g2["n_runs"], "n_fail": g2["n_fail"]},
        "g3": {"PASS": g3["PASS"], "n": g3["n"], "n_gate_closed_at_start": g3["n_gate_closed_at_start"],
               "n_fail": len(g3["failures"])},
        "g4": {"PASS": g4["PASS"], "n_gate_evaluations_compared": g4["n_gate_evaluations_compared"],
               "n_diff": len(g4["differences"]), "closed_at_step0": g4["closed_at_step0"],
               "closed_at_step0_all_eligible": g4["closed_at_step0_all_eligible"]},
        "g5": {"PASS": g5["PASS"], "n_violations": g5["n_violations"], "step_openings_tested": g5["step_openings_tested"]},
        "episodes_sha256": hashlib.sha256((ROOT / "configs" / "episodes.json").read_bytes()).hexdigest()}
diff = [k for k in exp if exp[k] != have[k]]
(g / "compare.json").write_text(json.dumps({"same": not diff, "diff": diff, "have": have, "expected": exp}, indent=1))
print("GATES_SAME" if not diff else f"GATES_DIFFER {diff}")
sys.exit(1 if diff else 0)
