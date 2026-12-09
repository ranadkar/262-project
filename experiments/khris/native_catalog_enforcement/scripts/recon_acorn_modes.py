"""KV6 recon (task 3e): what ACORN's controller does with the imported SOPBench libraries
in control_mode mask and full: obligations, exposed tools and symbolic (fast-forward) steps
at an empty trace, per domain. No registry is attached (no args_binder exists for UCSB
SOPBench in ACORN).   python -I -B recon_acorn_modes.py
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
warnings.simplefilter("ignore")
from acorn.control import SymbolicController  # noqa: E402
from acorn.library import ContractLibrary  # noqa: E402

for d in P.DOMAINS:
    lib = ContractLibrary.from_contragent(str(P.YAML_DIR / f"{d}.yaml"))
    cc = lib.compiled
    tools = P.prompt_tool_names(d)
    res = []
    for mode in ("mask", "full"):
        ctrl = SymbolicController(cc, control_mode=mode)
        sd = ctrl.next_decision(tools)
        res.append(f"{mode}: kind={getattr(sd, 'kind', None)} exposed={len(getattr(sd, 'actions', None) or getattr(sd, 'candidates', []) or [])}"
                   f" symbolic_action={getattr(sd, 'action', None)}")
    print(f"{d:14s} contracts={len(cc.contracts)} obligations={len(cc.obligations)} extractors={len(cc.extractors)} "
          f"fact_predicates={len(cc.fact_predicates)} | " + " | ".join(res))
