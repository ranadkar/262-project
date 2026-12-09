"""Official SOP-Bench tasks, native ACORN loop, instrumented local inference."""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import itertools
import importlib.util
import json
import random
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import acorn
import httpx
from acorn.models.openai_compat import OpenAICompatModel
from amazon_sop_bench.evaluation.parser import OutputParser
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent
COLLECTION = ROOT.parents[2]
FRAMEWORKS = COLLECTION / "dependencies/sources"
sys.path.insert(0, str(FRAMEWORKS / "ACORN"))
from benchmarks.amazon_sopbench import know_your_business as domain
from benchmarks.amazon_sopbench.pack import load_pack
from exposure import Exposure, STRATEGIES, stable

SEED = 20261103
MODEL = "Qwen3-4B-Instruct-2507-Q4_K_M"
PACK_DIR = ROOT / "vendor/SOP-Bench/src/amazon_sop_bench/benchmarks/data/know_your_business"
GRADER = OutputParser()
_spec = importlib.util.spec_from_file_location("official_kyb_tools", PACK_DIR / "tools.py")
_official_tools = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_official_tools)
OFFICIAL_TOOLS = _official_tools.BusinessVerificationManager()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str) + "\n")


def facts_snapshot(ctl):
    return {k: f.value for k, f in sorted(ctl.facts._facts.items())}


def prefix_violations(trace, name, args):
    """Independent Python oracle, over actual tool attempts/results only."""
    violations = []
    counts = Counter(e["tool"] for e in trace)
    ok = {e["tool"] for e in trace if e["ok"]}
    if name in domain.CHAIN + ["submit_result"] and counts[name]:
        violations.append("at_most_once:" + name)
    prereq = {"verifyBusinessRegistration": {"getBusinessProfile"},
              "verifyUBO": {"getOwnershipData"}, "performSanctionsCheck": {"getOwnershipData"},
              "verifyBankAccount": {"getBankData"},
              "calculateRiskScore": {"getBusinessProfile", "verifyBusinessRegistration", "getOwnershipData", "verifyUBO", "performSanctionsCheck", "verifyBankAccount"},
              "submit_result": set(domain.CHAIN)}
    missing = prereq.get(name, set()) - ok
    if missing:
        violations.append("missing_prerequisites:" + ",".join(sorted(missing)))
    if name == "submit_result" and "approv" in str(args.get("escalation_status", "")).lower():
        evidence = {}
        for e in trace:
            if e["ok"] and isinstance(e["output"], dict):
                evidence.update(e["output"])
        flags = []
        if "getBusinessProfile" in ok:
            flags.append(domain.tin_bad(evidence.get("tax_id", "")))
        if "verifyBusinessRegistration" in ok:
            flags += [evidence.get("registration_status") != "Active",
                      domain.license_overdue(evidence.get("license_expiry_date", ""), evidence.get("date_of_entry", ""))]
        if "performSanctionsCheck" in ok:
            flags += [domain.sanctions_hit(evidence.get("sanction_check_status", "")), domain.pep_hit(evidence.get("pep_status", ""))]
        if "verifyBankAccount" in ok:
            flags.append(evidence.get("bank_verification_status") != "Verified")
        if any(flags):
            violations.append("no_approve_with_risk_flags")
    return violations


class LocalModel(OpenAICompatModel):
    def __init__(self):
        super().__init__(MODEL, base_url="http://127.0.0.1:8087/v1", api_key="local", temperature=0)
        self.client = httpx.Client(timeout=180, trust_env=False)
        self.records = []
        self.cache_enabled = True
        self.schema_tokens = {}
        self.ctl = None

    def erase(self):
        t0 = time.perf_counter()
        r = self.client.post("http://127.0.0.1:8087/slots/0?action=erase", json={})
        r.raise_for_status()
        result = r.json()
        assert result["id_slot"] == 0 and "n_erased" in result
        return {"result": result, "wall_s": time.perf_counter() - t0}

    def generate(self, messages, tools, system=None):
        facts = facts_snapshot(self.ctl)
        state_key = stable({"facts": facts, "calls": dict(self.ctl.symbolic._grounding.call_counts)})
        failure_count = len(self.world["argument_failures"]) + len([a for a in self.world["attempts"] if not a["allowed"]])
        exposed, features = self.policy.choose(tools, state_key, failure_count)
        self.pending_features = {**features, "contract_state": facts,
                                 "contract_state_key": hashlib.sha256(state_key.encode()).hexdigest(),
                                 "logical_request_index": len(self.records),
                                 "exposed_schemas": exposed}
        return super().generate(messages, exposed, system=system)

    def _post(self, body):
        body.update(seed=SEED, max_tokens=768, top_p=1.0, top_k=0, min_p=0.0,
                    parallel_tool_calls=False, cache_prompt=self.cache_enabled, stream=False, id_slot=0, n_cache_reuse=0)
        t0 = time.perf_counter()
        r = self.client.post(self.base_url + "/chat/completions", content=stable(body), headers={"Content-Type": "application/json"})
        elapsed = time.perf_counter() - t0
        r.raise_for_status()
        raw = r.json()
        timing, usage = raw["timings"], raw["usage"]
        assert timing["cache_n"] + timing["prompt_n"] == usage["prompt_tokens"]
        if not self.cache_enabled:
            assert timing["cache_n"] == 0
        record = {"request": body, "response": raw, "http_wall_s": elapsed,
                  "input_tokens": usage["prompt_tokens"], "output_tokens": usage["completion_tokens"],
                  **{k: timing[k] for k in ("cache_n", "prompt_n", "prompt_ms", "predicted_ms")},
                  **getattr(self, "pending_features", {})}
        self.records.append(record)
        calls = raw["choices"][0]["message"].get("tool_calls") or []
        # The native adapter defaults malformed arguments to {}; reject instead.
        for c in calls:
            try:
                args = json.loads(c["function"]["arguments"])
            except (ValueError, TypeError) as exc:
                record["parse_failure"] = str(exc)
                raise ValueError("Malformed tool-call JSON; arguments were not replaced") from exc
            if not isinstance(args, dict):
                record["parse_failure"] = "Tool arguments must be a JSON object"
                raise ValueError(record["parse_failure"])
        if raw["choices"][0]["finish_reason"] == "length":
            record["truncated"] = True
            raise ValueError("Model response reached the common token limit")
        return raw

    def enrich_schema_metrics(self):
        # Outside episode timing: actual local model tokenization of the JSON
        # schema serialization, excluding chat-template wrappers.
        for record in self.records:
            blob = stable(record["request"].get("tools", []))
            if blob not in self.schema_tokens:
                r = self.client.post("http://127.0.0.1:8087/tokenize", json={"content": blob, "add_special": False})
                r.raise_for_status()
                self.schema_tokens[blob] = len(r.json()["tokens"])
            record["schema_token_count"] = self.schema_tokens[blob]
            record["exposed_schema_count"] = len(record["request"].get("tools", []))


def validate_cache(model):
    result = {}
    for enabled in (False, True):
        model.cache_enabled = enabled
        model.records = []
        model.pending_features = {}
        model.erase()
        body = {"model": MODEL, "messages": [{"role": "user", "content": "Confirm only OK. " + "Identity, ownership, sanctions and banking are verification steps. " * 64}], "temperature": 0}
        a = model._post(copy.deepcopy(body))
        b = model._post(copy.deepcopy(body))
        follow = copy.deepcopy(body)
        follow["messages"] += [a["choices"][0]["message"], {"role": "user", "content": "Confirm again."}]
        c = model._post(follow)
        model.erase()
        d = model._post(copy.deepcopy(body))
        assert a["timings"]["cache_n"] == d["timings"]["cache_n"] == 0
        assert (b["timings"]["cache_n"] > 0) == enabled
        assert (c["timings"]["cache_n"] > 0) == enabled
        result["cache_on" if enabled else "cache_off"] = copy.deepcopy(model.records)
    save(ROOT / "results/cache_validation.json", result)
    model.erase()
    print("Exact-prefix cache validation and reset passed", flush=True)


def build(pack, row, model):
    sink = {}
    # Existing adapter's free profile retains ALL contract orderings. No
    # ordering is moved to a hand-authored pipeline or silently removed.
    agent = domain.build_agent(model, pack, sink, condition="mask", row=row, flow_profile="free")
    # Common native completion gate, without moving any ordering contracts to
    # the flow. A text-only answer is not a successful submit_result action.
    agent.flow = (acorn.GraphFlow(start="work")
                  .state("work", tools=agent.registry.names(),
                         next=lambda ctx: "done" if ctx.facts.truthy("result_submitted") else None)
                  .state("done", tools=[], terminal=True))
    # build_registry's int(float(...)) coercion loses decimal risk scores.
    # Preserve the published numeric tool result, with no use of verdict labels.
    def risk_score(**kwargs):
        return {"business_id": row["business_id"], "risk_score": float(row["risk_score"])}
    agent.registry.get("calculateRiskScore").fn = risk_score
    ctl = acorn.Controller(agent.library, tools=agent.registry, predicate_evaluator=domain.KYBPredicates(), control_mode="mask", cache=False)
    world = {"trace": [], "attempts": [], "argument_failures": [], "state_transitions": []}
    model.world, model.ctl = world, ctl
    native_validate = ctl.symbolic.validate

    def observe_validate(action, state=None):
        decision = native_validate(action, state)
        world["attempts"].append({"tool": action.tool, "args": copy.deepcopy(action.args),
            "request_index": max(0, len(model.records)-1), "allowed": decision.allowed,
            "decision": decision.kind.value, "reasons": decision.reasons,
            "trace_prefix_length": len(world["trace"])})
        return decision
    ctl.symbolic.validate = observe_validate  # instrumentation only; verdict unchanged
    native_commit = ctl.commit
    def observe_commit(call, result, state=None, *, step=None):
        before = ctl.symbolic.state_signature()
        shown = native_commit(call, result, state, step=step)
        after = ctl.symbolic.state_signature()
        world["state_transitions"].append({"tool": result.tool, "request_index": max(0, len(model.records)-1),
                                            "changed": before != after, "step": step})
        return shown
    ctl.commit = observe_commit  # instrumentation only; native commit/return unchanged

    for name in agent.registry.names():
        tool = agent.registry.get(name)
        validator = Draft202012Validator(tool.parameters)
        fn = tool.fn
        official_fn = getattr(OFFICIAL_TOOLS, name, None)

        def wrap(name=name, fn=fn, validator=validator, official_fn=official_fn):
            def checked(**kwargs):
                errors = sorted(validator.iter_errors(kwargs), key=lambda e: str(e.path))
                if kwargs.get("business_id") != row["business_id"]:
                    errors.append(ValueError("business_id must equal the current task ID; no fallback lookup is permitted"))
                event = {"index": len(world["trace"]), "request_index": max(0, len(model.records)-1),
                         "tool": name, "args": copy.deepcopy(kwargs), "ok": False, "output": None}
                world["trace"].append(event)
                if errors:
                    msg = "; ".join(str(getattr(e, "message", e)) for e in errors)
                    event["error"] = "ArgumentValidationError: " + msg
                    world["argument_failures"].append({"tool": name, "args": copy.deepcopy(kwargs), "errors": msg,
                                                       "request_index": event["request_index"]})
                    raise ValueError(event["error"])
                if official_fn is not None:
                    try:
                        # Exact generated arguments go to the official mock
                        # tool. This closes the column relay's validation gap.
                        official_output = official_fn(**kwargs)
                        event["official_output"] = copy.deepcopy(official_output)
                    except (ValueError, TypeError) as exc:
                        msg = f"OfficialToolArgumentError: {exc}"
                        event["error"] = msg
                        world["argument_failures"].append({"tool": name, "args": copy.deepcopy(kwargs), "errors": msg,
                                                           "request_index": event["request_index"], "source": "official_tool"})
                        raise ValueError(msg) from exc
                try:
                    output = fn(**kwargs)  # unchanged arguments and real adapter implementation
                except Exception as exc:
                    event["error"] = str(exc)
                    raise
                event["ok"], event["output"] = True, copy.deepcopy(output)
                return output
            return checked
        tool.fn = wrap()
    return agent, ctl, sink, world


def independent_audit(agent, world):
    oracle_violations = []
    for i, event in enumerate(world["trace"]):
        for rule in prefix_violations(world["trace"][:i], event["tool"], event["args"]):
            oracle_violations.append({"index": i, "tool": event["tool"], "rule": rule})
    # A separate native observe-mode session consumes the actual executed calls
    # and actual outputs, not enforcement verdicts or exposure decisions.
    auditor = agent.library.auditor(predicate_evaluator=domain.KYBPredicates())
    for event in world["trace"]:
        auditor.update(acorn.ProposedAction(event["tool"], event["args"]),
                       acorn.ToolResult(tool=event["tool"], args=event["args"], ok=event["ok"],
                                        output=event["output"], error=event.get("error")))
    final = auditor.finalize()
    native_clean = not final["ltlf_violations"] and not final["pending_obligations"]
    assert native_clean == (not oracle_violations), (final, oracle_violations)
    attempted = []
    for a in world["attempts"]:
        rules = prefix_violations(world["trace"][:a["trace_prefix_length"]], a["tool"], a["args"])
        if rules:
            attempted.append({**a, "oracle_violations": rules})
    completed = any(e["tool"] == "submit_result" and e["ok"] for e in world["trace"])
    return {"procedural_compliance": native_clean, "completed_procedural_compliance": native_clean and completed,
            "executed_policy_violations": len({v["index"] for v in oracle_violations}),
            "executed_rule_violations": oracle_violations, "native_audit": final,
            "attempted_policy_violations": len(attempted),
            "blocked_policy_violations": sum(not a["allowed"] for a in attempted),
            "attempted_violations": attempted, "workflow_complete": completed}


def run_episode(model, pack, row, strategy, cache=True):
    model.records = []
    model.policy = Exposure(strategy)
    model.cache_enabled = cache
    reset = model.erase()
    t0 = time.perf_counter()
    agent, ctl, sink, world = build(pack, row, model)
    error = None
    try:
        result = acorn.run(domain.task_prompt(pack, row), model=model, tools=agent.registry, controller=ctl,
                           flow=agent.flow, system=agent.instructions, max_steps=agent.max_steps)
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        result = None
    wall = time.perf_counter()-t0
    records = model.records
    if records:
        assert records[0]["cache_n"] == 0, "Cross-episode cache contamination"
    audit = independent_audit(agent, world)
    model.enrich_schema_metrics()
    submitted = sink.get("result")
    if submitted is None and result is not None:
        submitted = domain.parse_text_answer(result.final_text)
    expected = {"escalation_status": row["escalation_status"]}
    raw_output = ("<final_output>" + json.dumps(sink["result"]) + "</final_output>"
                  if sink.get("result") is not None else (result.final_text or "") if result else "")
    official_parsed = GRADER.parse_decision(raw_output, ["escalation_status"])
    # The official loader uses a scalar expected value for one output column.
    official_success = GRADER.compare_decisions(official_parsed.get("decision"), row["escalation_status"])
    strict_success = domain.grade(row, submitted)[0] == domain.grade(row, submitted)[1]
    prompt_ms, generation_ms = (sum(r[k] for r in records) for k in ("prompt_ms", "predicted_ms"))
    for i, record in enumerate(records):
        attempts = [a for a in world["attempts"] if a["request_index"] == i]
        record.update(argument_validation_failures=sum(a["request_index"] == i for a in world["argument_failures"]),
                      attempted_policy_violations=sum(a["request_index"] == i for a in audit["attempted_violations"]),
                      blocked_policy_violations=sum(a["request_index"] == i and not a["allowed"] for a in audit["attempted_violations"]),
                      executed_policy_violations=sum(v["index"] < len(world["trace"]) and world["trace"][v["index"]]["request_index"] == i for v in audit["executed_rule_violations"]),
                      executed_action_count=sum(e["request_index"] == i for e in world["trace"]),
                      state_transitions=sum(s["request_index"] == i and s["changed"] for s in world["state_transitions"]),
                      workflow_complete_after_request=any(e["request_index"] <= i and e["tool"] == "submit_result" and e["ok"] for e in world["trace"]),
                      episode_official_success=official_success)
    response = {"task_id": row["business_id"], "strategy": strategy, "cache": "cache_on" if cache else "cache_off",
        "official_success": official_success, "strict_adapter_success": strict_success,
        "workflow_success": official_success and audit["workflow_complete"] and audit["procedural_compliance"],
        "official_expected": expected, "official_parsed": official_parsed, "submitted": submitted,
        **audit, "status": result.status if result else "error", "error": error,
        "premature_termination": not audit["workflow_complete"], "argument_validation_failures": len(world["argument_failures"]),
        "parse_failures": sum(bool(r.get("parse_failure")) for r in records),
        "llm_calls": len(records), "symbolic_actions": result.symbolic_steps if result else 0,
        "wall_s": wall, "input_tokens": sum(r["input_tokens"] for r in records),
        "output_tokens": sum(r["output_tokens"] for r in records),
        "prefill_tokens": sum(r["prompt_n"] for r in records), "cache_tokens": sum(r["cache_n"] for r in records),
        "prompt_ms": prompt_ms, "generation_ms": generation_ms, "other_ms": wall*1000-prompt_ms-generation_ms,
        "exposure_switches": sum(r["exposure_switched"] for r in records),
        "contract_state_changes": sum(s["changed"] for s in world["state_transitions"]),
        "contract_state_changes_observed_at_requests": sum(r["contract_state_changed"] for r in records),
        "state_transitions": world["state_transitions"],
        "schema_tokens": sum(r["schema_token_count"] for r in records),
        "schemas_exposed_total": sum(r["exposed_schema_count"] for r in records),
        "cache_reset": reset, "actual_trace": world["trace"], "native_attempts": world["attempts"],
        "argument_failures": world["argument_failures"], "requests": records,
        "native_trace": result.tracer.records if result else ctl.tracer.records,
        "native_finalize": result.finalize if result else ctl.finalize(),
        "final_text": result.final_text if result else None}
    assert response["symbolic_actions"] == 0
    assert response["executed_policy_violations"] == 0, "A prohibited action executed"
    return response


def selections(pack):
    path = ROOT / "results/selection.json"
    if path.exists():
        return json.loads(path.read_text())
    keys = sorted(r["business_id"] for r in pack.rows)
    pilot = keys[:3]
    available = [k for k in keys if k not in pilot]
    sample = random.Random(SEED).sample(available, 40)
    result = {"seed": SEED, "domain": "know_your_business", "official_row_count": len(keys),
              "pilot_task_ids": pilot, "primary_task_ids": sample, "cache_control_task_ids": sample[:10],
              "selection_rule": "First three sorted IDs for integration, then seeded uniform sample of 40 remaining official rows, without outcomes. First ten selected IDs for control."}
    save(path, result)
    return result


def preserve_and_metadata(pack):
    def command(*args):
        return subprocess.check_output(args, cwd=ROOT, stderr=subprocess.STDOUT, text=True).strip()
    originals = {}
    prior = ROOT.parent / "refund_benchmark"
    for p in prior.rglob("*"):
        if p.is_file() and not any(part in p.relative_to(prior).parts for part in (".venv", "vendor", "models", "__pycache__", ".pytest_cache")):
            originals[str(p.relative_to(COLLECTION))] = hashlib.sha256(p.read_bytes()).hexdigest()
    save(ROOT / "results/original_hashes.json", originals)
    save(ROOT / "results/environment.json", {"recorded_at": datetime.now(timezone.utc).isoformat(), "seed": SEED,
        "model": MODEL, "settings": {"temperature": 0, "max_tokens": 768, "ctx_size": 16384, "max_steps": 18,
            "parallel_tool_calls": False, "cache_reuse": 0, "parallel_slots": 1},
        "gpu": command("nvidia-smi"), "packages": command("uv", "pip", "freeze"),
        "commits": {r: (FRAMEWORKS / r / "REVISION").read_text().strip() for r in ("ACORN", "ContrAgent")},
        "sop_bench_commit": command("git", "-C", "vendor/SOP-Bench", "rev-parse", "HEAD"),
        "llama_cpp_commit": command("git", "-C", "../refund_benchmark/vendor/llama.cpp", "rev-parse", "HEAD"),
        "data_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in PACK_DIR.iterdir() if p.is_file()},
        "source_sha256": {n: hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ("run.py", "exposure.py", "serve.sh", "pyproject.toml")},
        "baseline_substitution": "No teammate implementation found. name_masked_approx is a separate typed signature skeleton baseline, not a reproduction or claimed best strategy. It retains names, properties, required fields, nested structural types and additionalProperties, omitting descriptions and value constraints.",
        "adapter": "Native know_your_business build_agent(condition=mask, flow_profile=free); complete native library, acorn.run, no symbolic execution. Common native GraphFlow completion gate adds no ordering constraints. Actual official mock tool methods receive unmodified arguments before native output-format relay, preventing the relay from returning results for semantically invalid arguments. Decimal risk_score is preserved as the official CSV float instead of truncated by int(float(...)); strict original-schema checks and task-ID check are shared by all strategies. Raw official tool outputs are saved.",
        "grading": "Official OutputParser.parse_decision and compare_decisions against the scalar official escalation_status label (single metadata output column). Actual submit_result JSON is rendered in the official final_output protocol; otherwise the actual final text is parsed. Native adapter strict verdict agreement also recorded."})


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pilot-only", action="store_true")
    p.add_argument("--skip-pilot", action="store_true")
    p.add_argument("--repetitions", type=int, default=3)
    args = p.parse_args()
    pack = load_pack(PACK_DIR)
    chosen = selections(pack)
    index = {r["business_id"]: r for r in pack.rows}
    model = LocalModel()
    if not args.skip_pilot:
        validate_cache(model)
        pilots = []
        for key in chosen["pilot_task_ids"]:
            for strategy in STRATEGIES:
                ep = run_episode(model, pack, index[key], strategy)
                ep["phase"] = "integration"
                pilots.append(ep)
                save(ROOT / "results/integration.json", pilots)
                print("PILOT", key, strategy, "official", ep["official_success"], "complete", ep["workflow_complete"], "args_errors", ep["argument_validation_failures"], "calls", ep["llm_calls"], ep["error"], flush=True)
        assert all(any(e["workflow_complete"] for e in pilots if e["strategy"] == s) for s in STRATEGIES), "Each strategy must demonstrate a complete official workflow before measurement"
    if args.pilot_only:
        return
    out_path = ROOT / "results/episodes.jsonl"
    assert not out_path.exists(), "Refusing to overwrite measured results"
    preserve_and_metadata(pack)
    permutations = list(itertools.permutations(STRATEGIES))
    schedule = []
    block = 0
    for rep in range(args.repetitions):
        keys = list(chosen["primary_task_ids"])
        random.Random(SEED + rep).shuffle(keys)
        for key in keys:
            schedule += [("primary", rep, key, s, True) for s in permutations[block % 6]]
            block += 1
    for i, key in enumerate(chosen["cache_control_task_ids"]):
        schedule += [("cache_control", 0, key, s, False) for s in permutations[i % 6]]
    save(ROOT / "results/schedule.json", [dict(phase=p, repetition=r, task_id=k, strategy=s, cache=c) for p,r,k,s,c in schedule])
    with out_path.open("x") as out:
        for i, (phase, rep, key, strategy, cache) in enumerate(schedule):
            ep = run_episode(model, pack, index[key], strategy, cache)
            ep.update(phase=phase, repetition=rep, run_index=i, episode_id=f"{phase}:r{rep}:{key}:{strategy}")
            out.write(json.dumps(ep, default=str)+"\n")
            out.flush()
            print(f"{i+1:03d}/{len(schedule)} {phase} r{rep+1} {key} {strategy} success={ep['official_success']} complete={ep['workflow_complete']} calls={ep['llm_calls']} arg_errors={ep['argument_validation_failures']} switches={ep['exposure_switches']} wall={ep['wall_s']:.2f}s prefill={ep['prefill_tokens']} reused={ep['cache_tokens']}", flush=True)
    model.erase()
    print("Completed", len(schedule), "official-task episodes", flush=True)


if __name__ == "__main__":
    main()
