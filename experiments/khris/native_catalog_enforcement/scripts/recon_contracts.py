"""KV6 recon (task 3c, part of 3d): what the seven ContrAgent SOPBench libraries contain.

For each domain YAML (vendor/ContrAgent/contragent/contracts/sopbench/<d>.yaml):
  * parse every entry with ContrAgent's own loader (load_config + resolve_entry);
  * list the tool names the formulas mention (called(T), arg_value(T, k)) and check them
    against the release's tool schemas (env.domains.<d>.<d>_assistant.actions) and the
    domain class's methods;
  * classify each contract by what its verdict reads:
      names    - only called(...) atoms
      result   - arg_value(T, succeeded): whether this call returned success
      auth     - prior_logged_in / prior_authenticated_admin: results of earlier calls
      task     - gate_* flags, state_*/param_*/env_* and other atoms the harness grounds
                 from the task's constraints tree, initial database and thresholds
      modelarg - an argument the model writes (a key of the tool's JSON schema)
      order    - an Until with called(other tool) on the right (ordering between tools)
  * import the same YAML with ACORN's ContractLibrary.from_contragent and count the
    contracts ACORN marks args_dependent (enforced at validate, never by the mask).

    python -I -B recon_contracts.py
"""
import collections
import json
import re
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()

from contragent.config import load_config  # noqa: E402
from contragent.eval_runner import resolve_entry  # noqa: E402

from acorn.library import ContractLibrary  # noqa: E402

CALLED = re.compile(r"called\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)")
ARGV = re.compile(r"arg_value\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*,\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)")
INJECTED_PREFIX = ("gate_", "state_", "param_", "env_")
AUTH = {"prior_logged_in", "prior_authenticated_admin"}


def entries(part):
    if part is None:
        return []
    return part if isinstance(part, list) else [part]


def ltl_text(e):
    for k in ("ltl", "formula", "raw"):
        v = getattr(e, k, None)
        if isinstance(v, str):
            return v
    return str(e)


def main():
    import importlib

    out = {}
    lines = []
    for d in P.DOMAINS:
        actions = P.sop_actions(d)
        schema = {a["name"]: set((a.get("parameters") or {}).get("properties", {}).keys()) for a in actions}
        dom = importlib.import_module(f"env.domains.{d}.{d}")
        methods = set()
        for name in dir(dom):
            obj = getattr(dom, name)
            if isinstance(obj, type) and obj.__module__ == dom.__name__:
                methods |= {m for m in dir(obj) if not m.startswith("_")}
        cfg = load_config(str(P.YAML_DIR / f"{d}.yaml"))
        agent = cfg.agents.get("*") or next(iter(cfg.agents.values()))
        rows = []
        parse_fail = 0
        for ce in agent.contracts:
            texts = []
            for part, tag in ((ce.assumption, "A"), (ce.guarantee, "G")):
                for e in entries(part):
                    _nl, parsed = resolve_entry(e)
                    if parsed is None:
                        parse_fail += 1
                    texts.append((tag, ltl_text(e)))
            txt = " ".join(t for _, t in texts)
            called = CALLED.findall(txt)
            argv = ARGV.findall(txt)
            tools = sorted(set(called) | {t for t, _ in argv})
            # the tool whose completion the rule scopes on: arg_value(T, succeeded)
            scoped = sorted({t for t, k in argv if k == "succeeded"})
            kinds = set()
            if not argv:
                kinds.add("names")
            for t, k in argv:
                if k == "succeeded":
                    kinds.add("result")
                elif k in AUTH:
                    kinds.add("auth")
                elif k in schema.get(t, set()):
                    kinds.add("modelarg")
                else:
                    kinds.add("task")
            if " U " in txt and any(c not in scoped for c in called):
                kinds.add("order")
            rows.append({
                "desc": getattr(ce, "desc", "") or "",
                "has_assumption": ce.assumption is not None,
                "tools": tools,
                "scoped_on": scoped,
                "attrs": sorted({f"{t}.{k}" for t, k in argv}),
                "modelargs": sorted({f"{t}.{k}" for t, k in argv if k in schema.get(t, set())}),
                "kinds": sorted(kinds),
            })
        mentioned = sorted({t for r in rows for t in r["tools"]})
        not_in_schema = [t for t in mentioned if t not in schema]
        not_in_methods = [t for t in mentioned if t not in methods]
        lib = ContractLibrary.from_contragent(str(P.YAML_DIR / f"{d}.yaml"))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compiled = lib.compiled.contracts
        kind_count = collections.Counter(k for r in rows for k in r["kinds"])
        combo = collections.Counter("+".join(r["kinds"]) for r in rows)
        out[d] = {
            "n_contracts": len(rows),
            "n_with_assumption": sum(r["has_assumption"] for r in rows),
            "parse_failures": parse_fail,
            "n_tools_mentioned": len(mentioned),
            "tools_mentioned": mentioned,
            "scoped_on_tools": sorted({t for r in rows for t in r["scoped_on"]}),
            "not_in_release_schemas": not_in_schema,
            "not_in_release_methods": not_in_methods,
            "kind_counts": dict(kind_count),
            "kind_combos": dict(combo),
            "n_name_only": sum(1 for r in rows if r["kinds"] == ["names"]),
            "n_reading_modelargs": sum(1 for r in rows if "modelarg" in r["kinds"]),
            "n_order": kind_count.get("order", 0),
            "acorn_imported": len(compiled),
            "acorn_args_dependent": sum(1 for c in compiled if c.args_dependent),
            "acorn_maskable": sum(1 for c in compiled if c.masking and not c.args_dependent),
            "acorn_recoverable": sum(1 for c in compiled if c.recoverable),
            "rows": rows,
        }
        o = out[d]
        lines.append(
            f"{d:14s} contracts={o['n_contracts']:3d} parse_fail={o['parse_failures']} "
            f"tools_mentioned={o['n_tools_mentioned']:2d} scoped_on={len(o['scoped_on_tools'])} "
            f"name_only={o['n_name_only']} order={o['n_order']} modelarg={o['n_reading_modelargs']} "
            f"kinds={o['kind_counts']} | ACORN imported={o['acorn_imported']} "
            f"args_dependent={o['acorn_args_dependent']} maskable={o['acorn_maskable']} "
            f"recoverable={o['acorn_recoverable']}\n"
            f"{'':14s} not_in_schemas={o['not_in_release_schemas']} not_in_methods={o['not_in_release_methods']}\n"
            f"{'':14s} combos={o['kind_combos']}"
        )
    (P.RECON / "contracts_inventory.json").write_text(json.dumps(out, indent=1))
    print("\n".join(lines))
    tot = {k: sum(out[d][k] for d in P.DOMAINS) for k in
           ("n_contracts", "n_name_only", "n_order", "n_reading_modelargs", "acorn_args_dependent", "acorn_maskable")}
    print("total", tot)


if __name__ == "__main__":
    main()
