"""Shared paths for KV6 recon scripts. Puts KV6's vendored ContrAgent and ACORN, the
ContrAgent SOPBench harness, and the SOPBench release first on sys.path, and checks that
imports resolve to KV6's copies (KV2's venv carries editable installs of KV2's vendor).

Run every script with `python -I -B` so nothing is written into vendor/ or the release.
"""
import sys
from pathlib import Path

KV6 = Path(__file__).resolve().parent.parent
VENDOR = KV6 / "vendor"
CONTRAGENT = VENDOR / "ContrAgent"
ACORN = VENDOR / "ACORN"
CA_EVAL = CONTRAGENT / "benchmarks" / "SOPBench" / "contragent_eval"
YAML_DIR = CONTRAGENT / "contragent" / "contracts" / "sopbench"
SOPBENCH = (KV6 / ".runtime" / "src" / "SOPBench").resolve()
RECON = KV6 / "results" / "recon"
DOMAINS = ["bank", "dmv", "healthcare", "hotel", "library", "online_market", "university"]


def setup():
    for p in (str(SOPBENCH), str(CA_EVAL), str(ACORN), str(CONTRAGENT)):
        if p in sys.path:
            sys.path.remove(p)
        sys.path.insert(0, p)
    import acorn
    import contragent

    for mod, root in ((contragent, CONTRAGENT), (acorn, ACORN)):
        f = Path(mod.__file__).resolve()
        assert str(f).startswith(str(root.resolve())), f"{mod.__name__} resolved to {f}"


def sop_actions(domain):
    """The assistant tool schemas the release defines (env.domains.<d>.<d>_assistant.actions)."""
    import importlib

    asst = importlib.import_module(f"env.domains.{domain}.{domain}_assistant")
    return asst.actions


def prompt_tool_names(domain):
    """Tool names create_assistant() exposes in env_mode=prompt, tool_list=full, plus
    run_simulation's exit_conversation (env/task.py create_assistant; run_simulation.py)."""
    return [a["name"] for a in sop_actions(domain) if a["name"] != "internal_get_database"] + [
        "exit_conversation"
    ]


def load_tasks(domain):
    import json

    raw = json.loads((SOPBENCH / "data" / f"{domain}_tasks.json").read_text())
    out = []
    for goal, lst in raw.items():
        for i, t in enumerate(lst):
            t = dict(t)
            t.setdefault("user_goal", goal)
            t["_id"] = f"{goal}#{i}"
            out.append(t)
    return out
