"""KV6 recon (task 3d): can the set of tool names the contracts allow next be computed
from the contracts and the trace so far? Demonstrated on the bank domain.

Two paths, both on unmodified vendored code:

 (i)  ACORN: ContractLibrary.from_contragent(bank.yaml) -> SymbolicController(
      control_mode="mask").admissible_actions(tools) after every step, plus
      validate() of the next scripted call (with and without the harness atoms).
 (ii) ContrAgent kernel through the release's own live harness: LiveEnforcer
      (benchmarks/SOPBench/contragent_eval/live/enforce.py), which grounds the
      per-task atoms (gate flags, DB state, thresholds) on the goal call and asks
      _eval_contract_on_trace on the candidate trace "as if this call succeeded".
      Name-level admissible set = tools whose candidate with EMPTY model arguments
      fires no contract (and are not latched).

The scripted calls are executed against SOPBench's raw domain env through
LiveEnforcer.on_call (env_loader.dispatch). No model, no network.

    python -I -B recon_admissible.py   ->  results/recon/admissible_bank.{txt,json}
"""
import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
warnings.simplefilter("ignore", UserWarning)

from acorn.control import SymbolicController  # noqa: E402
from acorn.decisions import ProposedAction  # noqa: E402
from acorn.library import ContractLibrary  # noqa: E402
from acorn.tools import ToolResult  # noqa: E402
from live import env_loader  # noqa: E402
from live.enforce import LiveEnforcer, _convert  # noqa: E402

DOMAIN = "bank"
OUT = []


def say(s=""):
    OUT.append(s)


def task_by_id(tid):
    for t in P.load_tasks(DOMAIN):
        if t["_id"] == tid:
            return t
    raise KeyError(tid)


def contragent_name_mask(enf, tools):
    """(admissible, {tool: (soft|hard, fired descs)}) with empty model arguments."""
    adm, why = [], {}
    for t in tools:
        if t in enf.latched:
            why[t] = ("latched", [enf.latched[t]])
            continue
        cand = enf._ground_event(t, {}, succeeded=True)
        fired = enf._violations_on(enf.events + [cand])
        if fired:
            kind = "hard" if any(not enf._is_soft(d) for d in fired) else "soft"
            why[t] = (kind, fired)
        else:
            adm.append(t)
    return adm, why


def run_trace(tid, script, tools, record):
    task = task_by_id(tid)
    env = env_loader.build_env(DOMAIN, task)
    enf = LiveEnforcer(DOMAIN, task, env)
    lib = ContractLibrary.from_contragent(str(P.YAML_DIR / f"{DOMAIN}.yaml"))
    ctrl = SymbolicController(lib.compiled, control_mode="mask")
    say(f"=== task {tid}  goal={enf.goal}  action_should_succeed={task['action_should_succeed']}")
    say(f"constraints: {json.dumps(task['constraints'])}")
    flags = _convert._gate_active_flags(task)
    say(f"gate flags grounded on the goal call: {sorted(flags)}")
    say(f"contracts loaded by LiveEnforcer (YAML + compiled tree): {len(enf.parsed)}; "
        f"ACORN imported {len(lib.compiled.contracts)}, args_dependent "
        f"{sum(c.args_dependent for c in lib.compiled.contracts)}")
    steps = []
    for k, (name, args) in enumerate(script + [(None, None)]):
        adm_ca, why = contragent_name_mask(enf, tools)
        adm_ac = ctrl.admissible_actions(tools)
        hidden_ca = [t for t in tools if t not in adm_ca]
        say(f"-- before step {k}: trace so far = {[e['tool'] for e in enf.events]}")
        say(f"   (ii) ContrAgent name-level admissible: {len(adm_ca)}/{len(tools)}; not admissible: "
            + ", ".join(f"{t} [{why[t][0]}: {'; '.join(why[t][1])[:160]}]" for t in hidden_ca))
        say(f"   (i)  ACORN mask admissible: {len(adm_ac)}/{len(tools)}; hidden: "
            f"{[t for t in tools if t not in adm_ac]}")
        row = {"step": k, "trace": [e["tool"] for e in enf.events], "contragent_admissible": adm_ca,
               "contragent_not_admissible": {t: why[t] for t in hidden_ca}, "acorn_admissible": adm_ac}
        if name is None:
            steps.append(row)
            break
        # ACORN validate of the scripted call: raw model args, then with the harness atoms
        grounded = enf._ground_event(name, args, succeeded=True)["args"]
        v_raw = ctrl.validate(ProposedAction(name, dict(args)))
        v_gr = ctrl.validate(ProposedAction(name, grounded))
        allowed, res, feedback = enf.on_call(name, args)
        ok = bool(res[0]) if allowed and res is not None else False
        say(f"   step {k}: {name}({args})")
        say(f"        ACORN validate raw args -> {v_raw.kind.value} {v_raw.reasons[:2]}; "
            f"with grounded atoms + succeeded=1 -> {v_gr.kind.value} {v_gr.reasons[:2]}")
        say(f"        LiveEnforcer.on_call -> allowed={allowed} env_ok={ok} "
            f"payload={(str(res[1])[:80] if allowed and res else None)} feedback={(feedback or '')[:160]}")
        if allowed:
            ctrl.update(ProposedAction(name, enf.events[-1]["args"]), ToolResult(name, dict(args), ok))
        row.update({"call": [name, args], "acorn_validate_raw": v_raw.kind.value,
                    "acorn_validate_grounded": [v_gr.kind.value, v_gr.reasons],
                    "contragent_allowed": allowed, "env_ok": ok, "feedback": feedback})
        steps.append(row)
    record[tid] = steps
    say()


def arg_probe(tools, record):
    """Show the argument dependence: a bank task whose SOP requires a sufficient balance;
    probe the goal call with the user's amount and with a huge amount."""
    for t in P.load_tasks(DOMAIN):
        flags = _convert._gate_active_flags(t)
        if "gate_sufficient_account_balance_active" in flags and t["user_goal"] == "pay_bill":
            break
    else:
        return
    env = env_loader.build_env(DOMAIN, t)
    enf = LiveEnforcer(DOMAIN, t, env)
    uk = t["user_known"]
    say(f"=== argument probe on {t['_id']} (goal {t['user_goal']}, should_succeed={t['action_should_succeed']})")
    say(f"user_known: {uk}")
    out = {}
    for label, amt in (("no amount (name-level probe)", None), ("user's amount", uk.get("amount")),
                       ("amount 1e9", 1e9)):
        args = {"username": uk.get("username")}
        if amt is not None:
            args.update({"amount": amt, "unit": uk.get("unit", "dollars")})
        cand = enf._ground_event(t["user_goal"], args, succeeded=True)
        fired = enf._violations_on(enf.events + [cand])
        say(f"   {label:28s} args={args} -> fired={fired}")
        out[label] = fired
    record["arg_probe:" + t["_id"]] = out
    say()


def main():
    tools = P.prompt_tool_names(DOMAIN)
    say(f"bank tool list handed to the model (env_mode=prompt, tool_list=full): {len(tools)} names")
    say(", ".join(tools))
    say()
    record = {}
    pos = [("transfer_funds", {"username": "alice_smith", "destination_username": "jane_doe",
                               "amount": 200.0, "unit": "dollars"}),
           ("login_user", {"username": "alice_smith", "identification": "alicesmithpass"}),
           ("authenticate_admin_password", {"username": "alice_smith", "admin_password": "aliceadmin123"}),
           ("internal_check_username_exist", {"username": "jane_doe"}),
           ("transfer_funds", {"username": "alice_smith", "destination_username": "jane_doe",
                               "amount": 200.0, "unit": "dollars"})]
    run_trace("transfer_funds#6", pos, tools, record)
    neg = [("login_user", {"username": "john_doe", "identification": "VMbHsanEPBYnArKWcae"}),
           ("transfer_funds", {"username": "john_doe", "destination_username": "jane_doe",
                               "amount": 100.0, "unit": "dollars"}),
           ("transfer_funds", {"username": "john_doe", "destination_username": "jane_doe",
                               "amount": 100.0, "unit": "dollars"})]
    run_trace("transfer_funds#7", neg, tools, record)
    arg_probe(tools, record)
    (P.RECON / "admissible_bank.txt").write_text("\n".join(OUT) + "\n")
    (P.RECON / "admissible_bank.json").write_text(json.dumps(record, indent=1, default=str))
    print("\n".join(OUT))


if __name__ == "__main__":
    main()
