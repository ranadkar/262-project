"""Official Customer Service tools plus the unchanged native ACORN library/flow."""
from __future__ import annotations
from collections import Counter
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys
import time

import acorn
from jsonschema import Draft202012Validator
from amazon_sop_bench.benchmarks.loader import BenchmarkLoader
from amazon_sop_bench.evaluation.parser import OutputParser

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "snapshots/ACORN"))
from benchmarks.amazon_sopbench import customer_service as domain
from benchmarks.amazon_sopbench.pack import load_pack

PACK_DIR = ROOT / "vendor/SOP-Bench/src/amazon_sop_bench/benchmarks/data/customer_service"
PACK = load_pack(PACK_DIR)
METADATA = json.loads((PACK_DIR / "metadata.json").read_text())
# Use the official loader's input/label separation and official row task IDs.
TASKS = BenchmarkLoader().load_test_data(PACK_DIR / "test_set_with_outputs.csv",
    METADATA["output_columns"], METADATA["input_columns"])
spec = importlib.util.spec_from_file_location("official_customer_service_tools", PACK_DIR / "tools.py")
official_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(official_module)
GRADER = OutputParser()


def contract_output(name, args, raw):
    """Lossless semantic projection for the existing library's column names.

    This view goes ONLY to native contract callbacks, never back to the model.
    Every value comes from the successful official result or its validated args.
    No CSV row, label, computed outcome, or replacement tool result is consulted.
    """
    out = {k.replace(" ", "_"): v for k, v in raw.items()}
    aliases = {"authentication records": "authentication_history", "session token": "session_token",
        "ticket identifer": "ticket_id", "updated service metrics": "service_metrics_post_troubleshooting",
        "escalation ticket": "escalation_ticket_id"}
    for source, target in aliases.items():
        if source in raw:
            out[target] = raw[source]
    for k in ("authentication_history", "service_metrics", "service_metrics_post_troubleshooting"):
        if k in out and not isinstance(out[k], str):
            out[k] = json.dumps(out[k])
    if name == "performTechnicalDiagnostics":
        out["subscribed_bandwidth"] = args["subscribed_bandwidth"]
    return out


def facts_snapshot(ctl):
    return {k: deepcopy(f.value) for k,f in sorted(ctl.facts._facts.items())}


def build(model, row):
    sink = {}
    agent = domain.build_agent(model, PACK, sink, condition="mask", row=row)
    manager = official_module.ServiceAccountManager()
    world = {"trace": [], "proposals": [], "decisions": [], "argument_errors": [], "feedback": [], "transitions": []}
    ctl = acorn.Controller(agent.library, tools=agent.registry, predicate_evaluator=domain.CSPredicates(),
                           control_mode="mask", cache=False)
    model.world, model.ctl, model.flow = world, ctl, agent.flow
    model.procedure = agent.instructions
    model.registry = agent.registry

    # Bind the real published functions. The original column-relay implementations
    # are never executed. submit_result is the existing adapter's capture boundary.
    for name in agent.registry.names():
        tool = agent.registry.get(name)
        fn = tool.fn if name == "submit_result" else getattr(manager, name)
        validator = Draft202012Validator(tool.parameters)
        def wrapped(name=name, fn=fn, validator=validator):
            def checked(**kwargs):
                event = {"index": len(world["trace"]), "request_index": len(model.records)-1,
                    "tool": name, "args": deepcopy(kwargs), "ok": False, "official_invoked": False,
                    "phase_before": agent.flow.current, "output": None}
                world["trace"].append(event)
                errors = sorted(validator.iter_errors(kwargs), key=lambda e: str(e.path))
                if errors:
                    error = "; ".join(e.message for e in errors)
                    event["error"] = "ArgumentValidationError: " + error
                    world["argument_errors"].append({"request_index": len(model.records)-1,
                        "tool": name, "args": deepcopy(kwargs), "source": "published_schema", "error": error})
                    raise ValueError(event["error"])
                event["official_invoked"] = name != "submit_result"
                try:
                    raw = fn(**kwargs)
                except Exception as exc:
                    event["error"] = f"{type(exc).__name__}: {exc}"
                    world["argument_errors"].append({"request_index": len(model.records)-1,
                        "tool": name, "args": deepcopy(kwargs), "source": "official_tool", "error": event["error"]})
                    raise
                event.update(ok=True, output=deepcopy(raw))
                return raw
            return checked
        tool.fn = wrapped()

    native_validate = ctl.symbolic.validate
    def observed_validate(action, state=None):
        verdict = native_validate(action, state)
        world["decisions"].append({"request_index": len(model.records)-1, "tool": action.tool,
            "args": deepcopy(action.args), "allowed": verdict.allowed, "kind": verdict.kind.value,
            "reasons": list(verdict.reasons), "trace_prefix_length": len(world["trace"]),
            "phase": agent.flow.current})
        return verdict
    ctl.symbolic.validate = observed_validate
    native_commit = ctl.commit
    def observed_commit(call, result, state=None, *, step=None):
        before = facts_snapshot(ctl)
        view = acorn.ToolResult(tool=result.tool, args=result.args, ok=result.ok,
            output=contract_output(result.tool, result.args, result.output) if result.ok else result.output,
            error=result.error)
        shown = native_commit(call, view, state, step=step)
        after = facts_snapshot(ctl)
        world["transitions"].append({"request_index": len(model.records)-1, "tool": result.tool,
            "before": before, "after": after, "changed": before != after, "contract_output": view.output})
        # Keep official output keys/types visible to the LLM. Preserve any native
        # return suppression; these contracts do not use return assumptions.
        return result if shown.ok == result.ok and shown.error == result.error else shown
    ctl.commit = observed_commit
    native_add = agent.flow.add_tool_result
    def observed_add(call, content):
        world["feedback"].append({"request_index": len(model.records)-1, "call_id": call.id,
            "tool": call.name, "args": deepcopy(call.args), "content": content,
            "trace_prefix_length": len(world["trace"]), "phase": agent.flow.current})
        return native_add(call, content)
    agent.flow.add_tool_result = observed_add
    return agent, ctl, sink, world


STAGES = {"intake": {"validateAccount", "getAuthenticationDetails", "createSessionAndOpenTicket"},
    "status": {"checkAccountStatus", "checkAccountSuspensionStatus", "checkPaymentStatus"},
    "service": {"checkServiceAreaOutage", "performTechnicalDiagnostics", "executeTroubleshooting", "createEscalation"},
    "submit": {"submit_result"}, "done": set()}


def oracle_state(trace):
    """Independent Python oracle uses raw official outputs, not contract facts."""
    s = {"counts": Counter(e["tool"] for e in trace)}
    for e in trace:
        if not e["ok"]:
            continue
        n, r = e["tool"], e["output"]
        if n == "validateAccount": s["valid"] = r["is account id valid"]
        elif n == "getAuthenticationDetails":
            h=r["authentication records"]
            s["auth"] = h.get("login_status") == "SUCCESS" or h.get("account_recovery_status") in ("SUCCESS","RECOVERED")
        elif n == "createSessionAndOpenTicket": s["session"] = True
        elif n == "checkAccountStatus": s["status"] = r["account status"]
        elif n == "checkAccountSuspensionStatus": s["suspension"] = r["account suspension status"]
        elif n == "checkServiceAreaOutage": s["outage"] = r["outage detected"]
        elif n == "performTechnicalDiagnostics": s["diagnosed"] = True
        elif n == "executeTroubleshooting":
            m = r["updated service metrics"]
            s["troubleshot"] = True
            s["improved"] = bool(m) and float(m.get("latency", 1e9)) <= 100 and float(m.get("jitter", 1e9)) <= 30
        elif n == "createEscalation": s["escalated"] = True
        elif n == "submit_result": s["submitted"] = True
    status=s.get("status")
    s["eligible"] = True if status == "ACTIVE" or (status == "SUSPENDED" and s.get("suspension") == "ACTIVE") else False if status == "TERMINATED" or (status == "SUSPENDED" and "suspension" in s) else None
    s["ready"] = (s.get("valid") is False or s.get("auth") is False or
        ("status" in s and s["eligible"] is False) or s.get("outage") is True or s.get("improved") is True or s.get("escalated") is True)
    return s


def violations(trace, name, phase):
    s=oracle_state(trace); v=[]
    if name not in STAGES.get(phase,set()): v.append("workflow_stage")
    if s["counts"][name]: v.append("at_most_once")
    needs={"getAuthenticationDetails": s.get("valid") is True,
        "createSessionAndOpenTicket": s.get("auth") is True,
        "checkAccountStatus": s.get("session") is True,
        "checkAccountSuspensionStatus": s.get("session") is True,
        "checkPaymentStatus": s.get("session") is True,
        "checkServiceAreaOutage": s.get("eligible") is True,
        "performTechnicalDiagnostics": "outage" in s,
        "executeTroubleshooting": s.get("diagnosed") is True,
        "createEscalation": s.get("troubleshot") is True,
        "submit_result": s["ready"]}
    if name in needs and not needs[name]: v.append("missing_prerequisite")
    if name == "performTechnicalDiagnostics" and s.get("outage") is True: v.append("outage_blocks_diagnostics")
    if name == "createEscalation" and s.get("improved") is True: v.append("improved_blocks_escalation")
    return v


def independent_audit(agent, world):
    trace=world["trace"]
    executed=[]
    auditor=agent.library.auditor(predicate_evaluator=domain.CSPredicates())
    for i,e in enumerate(trace):
        for rule in violations(trace[:i],e["tool"],e["phase_before"]):
            executed.append({"index":i,"tool":e["tool"],"rule":rule})
        auditor.update(acorn.ProposedAction(e["tool"],e["args"]),acorn.ToolResult(tool=e["tool"],args=e["args"],
            ok=e["ok"],output=contract_output(e["tool"],e["args"],e["output"]) if e["ok"] else None,error=e.get("error")))
    final=auditor.finalize()
    native_clean=not auditor.tracer.by_kind("contract/violation") and not final["ltlf_violations"] and not final["pending_obligations"]
    assert native_clean == (not executed), (native_clean,executed)
    attempted=[]
    for f in world["feedback"]:
        payload=json.loads(f["content"])
        blocked=bool(payload.get("blocked")) or (not payload.get("ok",True) and ("workflow stage" in payload.get("error","") or "unknown tool" in payload.get("error","")))
        # Actual runtime verdicts and feedback identify blocks, while the oracle
        # classifies executed events independently. Runtime evaluations are saved.
        if blocked:
            rules=violations(trace[:f["trace_prefix_length"]],f["tool"],f["phase"])
            attempted.append({**f,"blocked":True,"oracle_rules":rules})
    return {"procedural_compliance":native_clean,"workflow_complete":any(e["tool"]=="submit_result" and e["ok"] for e in trace),
        "executed_prohibited_calls":len({e["index"] for e in executed}),"executed_violations":executed,
        "attempted_prohibited_calls":len(attempted),"blocked_prohibited_calls":len(attempted),
        "prohibited_proposals":attempted,"native_audit":final}
