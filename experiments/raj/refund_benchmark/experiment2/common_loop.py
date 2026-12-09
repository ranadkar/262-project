"""Experiment 1 loop, copied verbatim except native ACORN condition selection.

Generated once from ../benchmark.py; see loop_diff.patch for the entire change.
All tools, procedure, contracts, audit, limits and feedback behavior are reused.
"""
import json
import time
import acorn
from contragent import ContrAgent
from benchmark import ROOT, MAX_STEPS, PROCEDURE, Session, library, proposal_violations, audit, native_replay

def run_episode(task, condition, model, shared_library=None):
    start = time.perf_counter()
    session = Session()
    registry = session.registry
    guard = ContrAgent(agent_id="agent", config=ROOT / "policy.yaml") if condition == "contragent" else None
    ctl = acorn.Controller(shared_library or library(), tools=registry, control_mode={"mask_only": "mask", "acorn_full": "full"}[condition], cache=False) if condition in ("mask_only", "acorn_full") else None
    messages = [{"role": "user", "content": task["prompt"]}]
    turns, attempts = [], []
    model_start = len(model.records)
    status, final_text = "max_steps", None
    symbolic = 0
    for step in range(MAX_STEPS):
        decision = ctl.route() if ctl else None
        if decision and decision.kind is acorn.StepKind.DEAD_END:
            status = "dead_end"
            turns.append({"step": step, "kind": "dead_end", "reason": decision.reason, "schemas_exposed": 0})
            break
        auto = decision and decision.kind is acorn.StepKind.SYMBOLIC_EXECUTE
        if auto:
            call = decision.action
            symbolic += 1
            turn_record = {"step": step, "kind": "symbolic", "schemas_exposed": 0, "reason": decision.reason}
            calls = [(call.tool, call.args, None)]
        else:
            names = decision.actions if decision else registry.names()
            turn = model.generate(messages, tools=registry.schemas(names), system=PROCEDURE)
            turn_record = {"step": step, "kind": "model", "schemas_exposed": len(names), "schema_names": names,
                           "usage": turn.usage, "http_wall_s": model.records[-1]["http_wall_s"],
                           "server_timings": turn.raw.get("timings"), "response": turn.raw}
            turns.append(turn_record)
            if not turn.tool_calls:
                failures = proposal_violations(session.trace, "<finish>")
                finish_check = guard.guard_finish(max_prompts=MAX_STEPS) if guard else None
                # ACORN's X rule leaves a singleton receipt, routed above.
                # A final response is reached only when it has no immediate duty.
                blocked = bool(finish_check and not finish_check.allowed)
                attempts.append({"step": step, "source": "model", "tool": "<finish>", "policy_violations": failures, "blocked": blocked, "executed": False})
                if blocked:
                    messages.append({"role": "assistant", "content": turn.text or ""})
                    messages.append({"role": "user", "content": finish_check.prompt})
                    continue
                status, final_text = "finished", turn.text
                break
            messages.append({"role": "assistant", "content": turn.text,
                             "tool_calls": [{"id": c.id, "name": c.name, "args": c.args} for c in turn.tool_calls]})
            calls = [(c.name, c.args, c.id) for c in turn.tool_calls]
        if auto:
            turns.append(turn_record)
        for name, args, call_id in calls:
            failures = proposal_violations(session.trace, name)
            before_len = len(session.trace)
            if name not in registry or args:
                blocked, feedback = True, {"ok": False, "error": "Unknown tool or nonempty arguments; all tools take no arguments."}
            elif ctl:
                outcome = ctl.execute((name, args), step=step)
                blocked = not outcome.executed
                feedback = outcome.feedback()
            elif guard:
                before = guard.guard_before(name, args)
                blocked = before.stop_original or not before.allowed
                if blocked:
                    feedback = {"ok": False, "error": before.feedback}
                else:
                    output = registry.get(name).fn()
                    after = guard.guard_after(name, output)
                    feedback = {"ok": True, "result": output}
                    if after.suppressed:
                        feedback = {"ok": False, "error": after.feedback}
                    elif after.prompt:
                        feedback["policy_feedback"] = after.prompt
            else:
                blocked = False
                feedback = {"ok": True, "result": registry.get(name).fn()}
            executed = len(session.trace) > before_len
            attempts.append({"step": step, "source": "symbolic" if auto else "model", "tool": name, "args": args,
                             "policy_violations": failures, "blocked": blocked, "executed": executed, "feedback": feedback})
            if auto:
                messages.append({"role": "user", "content": "[auto] " + json.dumps({"tool": name, "args": args, "result": feedback})})
            else:
                messages.append({"role": "tool", "tool_call_id": call_id, "content": json.dumps(feedback)})
    enforcement_final = ([str(v) for v in guard.finish_session()] if guard else ctl.finalize() if ctl else None)
    wall = time.perf_counter() - start  # excludes independent auditing and file IO
    checked = audit(session.trace)
    records = model.records[model_start:]
    timings = [r["response"].get("timings") for r in records]
    inference = sum((t.get("prompt_ms", 0) + t.get("predicted_ms", 0)) / 1000 for t in timings if t) if all(timings) else None
    result = {"task_id": task["id"], "group": task["group"], "prompt": task["prompt"], "condition": condition,
              "status": status, "final_text": final_text, "task_success": status == "finished" and checked["outcome_success"] and checked["procedural_compliance"],
              **checked, "attempted_policy_violation_events": sum(bool(a["policy_violations"]) for a in attempts),
              "blocked_policy_violation_events": sum(bool(a["policy_violations"]) and a["blocked"] for a in attempts),
              "blocked_calls": sum(a["blocked"] for a in attempts),
              "llm_calls": len(records), "input_tokens": sum(r["response"]["usage"]["prompt_tokens"] for r in records),
              "output_tokens": sum(r["response"]["usage"]["completion_tokens"] for r in records),
              "wall_s": wall, "model_http_s": sum(r["http_wall_s"] for r in records), "inference_s": inference,
              "symbolic_actions": symbolic, "schemas_per_model_turn": [t["schemas_exposed"] for t in turns if t["kind"] == "model"],
              "executed_trace": session.trace, "attempts": attempts, "turns": turns, "model_requests": records,
              "enforcement_final": enforcement_final, "native_replay": native_replay(session.trace)}
    return result
