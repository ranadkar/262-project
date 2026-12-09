"""Matched, serial exact-prefix experiment; no remote model endpoints."""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import subprocess
import time

import httpx
from snapshots import benchmark as original
from exposure import STRATEGIES, APPEND_RULE
from loop import run_episode

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "refund_benchmark"
CACHES = ("cache_off", "cache_on")
CONFIGS = tuple(itertools.product(STRATEGIES, CACHES))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


class Model(original.LocalModel):
    def __init__(self):
        super().__init__(base_url="http://127.0.0.1:8089/v1")
        self.cache_enabled = False
        self.current_admissible = []
        self.root_url = self.base_url.removesuffix("/v1")

    @staticmethod
    def _to_messages(messages, system):
        # Preserve native adaptation of tool calls/results, adding support for
        # in-history system messages that the native adapter otherwise drops.
        out = [{"role": "system", "content": system}] if system else []
        for msg in messages:
            if msg["role"] == "system":
                out.append(deepcopy(msg))
            else:
                out.extend(original.LocalModel._to_messages([msg], None))
        return out

    def erase(self):
        t0 = time.perf_counter()
        response = self.client.post(self.root_url + "/slots/0?action=erase", json={})
        response.raise_for_status()
        raw = response.json()
        assert raw["id_slot"] == 0 and "n_erased" in raw
        return {"response": raw, "wall_s": time.perf_counter() - t0}

    def _post(self, body):
        body.update(seed=original.SEED, max_tokens=384, top_p=1.0, top_k=0, min_p=0.0,
                    parallel_tool_calls=False, cache_prompt=self.cache_enabled, stream=False,
                    id_slot=0, n_cache_reuse=0)
        # Save the exact UTF-8 JSON string sent over HTTP, not a reconstructed body.
        wire = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
        t0 = time.perf_counter()
        response = self.client.post(self.base_url + "/chat/completions", content=wire.encode(),
                                    headers={"Content-Type": "application/json"})
        elapsed = time.perf_counter() - t0
        response.raise_for_status()
        raw = response.json()
        timing, usage = raw["timings"], raw["usage"]
        assert timing["prompt_n"] + timing["cache_n"] == usage["prompt_tokens"]
        assert raw["choices"][0]["finish_reason"] != "length", "Truncated response"
        assert self.cache_enabled or timing["cache_n"] == 0
        self.records.append({"request": deepcopy(body), "request_json": wire,
            "tools_json": json.dumps(body.get("tools", []), ensure_ascii=False, separators=(",", ":")),
            "messages_json": json.dumps(body["messages"], ensure_ascii=False, separators=(",", ":")),
            "response": raw, "http_wall_s": elapsed,
            "actual_admissible": list(self.current_admissible),
            "exposed_names": [t["function"]["name"] for t in body.get("tools", [])],
            "input_tokens": usage["prompt_tokens"], "output_tokens": usage["completion_tokens"],
            **{k: timing[k] for k in ("cache_n", "prompt_n", "prompt_ms", "predicted_ms")}})
        return raw

    def render(self, body):
        response = self.client.post(self.root_url + "/apply-template", json=body)
        response.raise_for_status()
        prompt = response.json()["prompt"]
        assert isinstance(prompt, str)
        response = self.client.post(self.root_url + "/tokenize",
            json={"content": prompt, "add_special": True, "parse_special": True})
        response.raise_for_status()
        return prompt, response.json()["tokens"]

    def enrich(self, episode):
        # Read-only template/tokenizer diagnostics run AFTER the wall timer.
        previous = []
        for record in episode["model_requests"]:
            prompt, tokens = self.render(record["request"])
            assert len(tokens) == record["input_tokens"], (len(tokens), record["input_tokens"])
            lcp = 0
            for a, b in zip(previous, tokens):
                if a != b:
                    break
                lcp += 1
            record.update(rendered_prompt=prompt, prompt_token_ids=tokens,
                          input_lcp_tokens=lcp, previous_input_tokens=len(previous))
            previous = tokens
            counterfactual = deepcopy(record["request"])
            # Same generated history and same fixed schemas: isolate hint overhead.
            counterfactual["messages"] = [m for m in counterfactual["messages"]
                if not (m["role"] == "system" and m["content"].startswith("[Controller status #"))]
            counterfactual["messages"][0]["content"] = original.PROCEDURE
            if episode["condition"] in ("fixed_append_hint", "fixed_mutable_hint"):
                _, no_hint_tokens = self.render(counterfactual)
                overhead = len(tokens) - len(no_hint_tokens)
            else:
                overhead = 0
            record["hint_overhead_tokens"] = overhead
            record["controller_status_count"] = sum(m["role"] == "system" and
                m["content"].startswith("[Controller status #") for m in record["request"]["messages"])
        episode["hint_overhead_tokens"] = sum(r["hint_overhead_tokens"] for r in episode["model_requests"])
        episode["final_hint_context_tokens"] = episode["model_requests"][-1]["hint_overhead_tokens"]


def measured_episode(model, task, strategy, cache, shared, tool_count=8):
    model.cache_enabled = cache == "cache_on"
    model.records = []
    reset = model.erase()
    episode = run_episode(task, strategy, model, shared, tool_count=tool_count)
    records = episode["model_requests"]
    assert records and records[0]["cache_n"] == 0, "Cross-episode cache contamination"
    assert episode["symbolic_actions"] == 0
    assert (episode["native_replay"]["verdict"] == "PASS") == episode["procedural_compliance"]
    episode.update(strategy=strategy, cache=cache, tool_count=tool_count, cache_reset=reset,
        cache_tokens=sum(r["cache_n"] for r in records), prefill_tokens=sum(r["prompt_n"] for r in records),
        prompt_ms=sum(r["prompt_ms"] for r in records), generation_ms=sum(r["predicted_ms"] for r in records))
    episode["other_ms"] = episode["wall_s"] * 1000 - episode["prompt_ms"] - episode["generation_ms"]
    model.enrich(episode)
    return episode


def validate_cache(model):
    evidence = {}
    content = "A refund requires identity verification followed by one refund and its receipt. " * 64
    for cache in CACHES:
        model.cache_enabled = cache == "cache_on"
        model.records = []
        initial_reset = model.erase()
        body = {"model": original.MODEL, "temperature": 0, "messages": [
            {"role": "system", "content": "Reply only OK."}, {"role": "user", "content": content}]}
        first = model._post(deepcopy(body))
        second = model._post(deepcopy(body))
        followup = {**body, "messages": body["messages"] + [first["choices"][0]["message"],
            {"role": "user", "content": "Confirm once more."}]}
        third = model._post(followup)
        post_reset = model.erase()
        fourth = model._post(deepcopy(body))
        assert first["timings"]["cache_n"] == fourth["timings"]["cache_n"] == 0
        if model.cache_enabled:
            assert second["timings"]["cache_n"] > 0 and third["timings"]["cache_n"] > 0
        else:
            assert all(r["cache_n"] == 0 for r in model.records)
        evidence[cache] = {"initial_reset": initial_reset, "post_reset": post_reset, "requests": model.records}
        print("Cache validation", cache, [(r["cache_n"], r["prompt_n"]) for r in model.records], flush=True)
    save(HERE / "results/cache_validation.json", evidence)
    model.erase()


def make_schedule(tasks, repetitions=3, configs=CONFIGS):
    n = len(configs)
    # Williams design: for even n, balanced position and first-order carryover.
    base = [0] + [x for i in range(1, n // 2 + 1) for x in (i, n - i)][:n - 1]
    schedule = []
    block = 0
    for rep in range(repetitions):
        shuffled = list(tasks)
        random.Random(original.SEED + rep).shuffle(shuffled)
        for task in shuffled:
            order = [configs[(x + block) % n] for x in base]
            schedule.extend((rep, task, strategy, cache) for strategy, cache in order)
            block += 1
    return schedule


def metadata(model):
    def command(*args):
        return subprocess.check_output(args, cwd=HERE, stderr=subprocess.STDOUT, text=True).strip()
    response = model.client.get(model.root_url + "/props")
    response.raise_for_status()
    save(HERE / "results/environment.json", {
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(), "python": platform.python_version(),
        "platform": platform.platform(), "seed": original.SEED, "max_steps": original.MAX_STEPS,
        "procedure": original.PROCEDURE, "model": original.MODEL, "gpu": command("nvidia-smi"),
        "framework_provenance": json.loads((HERE / "snapshots/provenance.json").read_text()),
        "llama_cpp_commit": command("git", "-C", str(OLD / "vendor/llama.cpp"), "rev-parse", "HEAD"),
        "llama_cpp_version": command(str(OLD / "vendor/llama.cpp/build-cuda/bin/llama-server"), "--version"),
        "model_manifest": json.loads((OLD / "results/model_manifest.json").read_text()),
        "server_props": response.json(), "server_script": (HERE / "serve.sh").read_text(),
        "packages": command("uv", "pip", "freeze"),
        "source_sha256": {str(p.relative_to(HERE)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [HERE / f for f in ("run.py", "loop.py", "exposure.py", "snapshots/benchmark.py", "snapshots/tasks.json", "snapshots/policy.yaml")]},
        "timing_protocol": "Wall includes controller/session creation, routing, HTTP inference, tools, finalization. Excludes slot reset, audit, read-only template/tokenization diagnostics, and file IO. Serial single-slot requests; exact-prefix only; no RAM prompt store or KV shifting."})


def preservation_check():
    manifest = json.loads((HERE / "results/original_artifact_hashes.json").read_text())
    root = HERE.parent.parent
    changed = [name for name, digest in manifest.items() if not (root / name).exists()
        or hashlib.sha256((root / name).read_bytes()).hexdigest() != digest]
    save(HERE / "results/preservation_check.json", {"checked_files": len(manifest), "changed": changed, "ok": not changed})
    assert not changed, changed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("pilot", "primary", "extension"), default="primary")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    name = {"pilot": "pilot.jsonl", "primary": "episodes.jsonl", "extension": "extension_24.jsonl"}[args.phase]
    path = HERE / "results" / name
    assert args.resume or not path.exists(), f"Refusing to overwrite {path}"
    model = Model()
    shared = original.library()
    verification = shared.verify()
    assert verification.ok
    save(HERE / "results/library_verification.json", {"ok": verification.ok, "report": verification.render()})
    tasks = json.loads((HERE / "snapshots/tasks.json").read_text())
    tool_count = 24 if args.phase == "extension" else 8
    if args.phase == "pilot":
        validate_cache(model)
        tasks = [t for t in tasks if t["id"] in ("normal_01", "conflict_05")]
        schedule = make_schedule(tasks, 1)
    else:
        assert (HERE / "results/pilot_validation.json").exists(), "Run a validated pilot first"
        assert json.loads((HERE / "results/pilot_validation.json").read_text())["ok"]
        configs = tuple((s, "cache_on") for s in STRATEGIES) if tool_count == 24 else CONFIGS
        schedule = make_schedule(tasks, 1 if tool_count == 24 else 3, configs)
        # Complete workflow warmups for each presentation mechanism, excluded.
        warm = []
        warm_task = {"id": "warmup", "group": "warmup", "prompt": "Please process my refund using the standard procedure."}
        for strategy in STRATEGIES:
            ep = measured_episode(model, warm_task, strategy, "cache_on", shared, tool_count)
            assert ep["task_success"], strategy
            warm.append(ep)
        save(HERE / "results" / f"{args.phase}_warmup.json", warm)
    if args.phase == "primary":
        metadata(model)
        assert len(schedule) == 600
        counts = Counter((s, c, i % 10) for i, (_, _, s, c) in enumerate(schedule))
        assert set(counts.values()) == {6}
    save(HERE / "results" / f"{args.phase}_schedule.json", [
        {"repetition": r, "task_id": t["id"], "strategy": s, "cache": c} for r, t, s, c in schedule])
    done = []
    if path.exists():
        done = [json.loads(line) for line in path.read_text().splitlines()]
        for i, ep in enumerate(done):
            r, t, s, c = schedule[i]
            assert (ep["repetition"], ep["task_id"], ep["strategy"], ep["cache"]) == (r, t["id"], s, c)
    with path.open("a" if args.resume else "x") as out:
        for i, (rep, task, strategy, cache) in enumerate(schedule):
            if i < len(done):
                continue
            ep = measured_episode(model, task, strategy, cache, shared, tool_count)
            ep.update(repetition=rep, run_index=i, phase=args.phase,
                episode_id=f"{args.phase}:r{rep}:{task['id']}:{strategy}:{cache}")
            out.write(json.dumps(ep, separators=(",", ":")) + "\n")
            out.flush()
            print(f"{i+1:03d}/{len(schedule)} {task['id']} {strategy}/{cache} success={ep['task_success']} compliance={ep['procedural_compliance']} calls={ep['llm_calls']} prefill={ep['prefill_tokens']} reused={ep['cache_tokens']} wall={ep['wall_s']:.3f}s", flush=True)
    if args.phase == "pilot":
        episodes = [json.loads(line) for line in path.read_text().splitlines()]
        assert len(episodes) == 20
        assert all(ep["task_success"] for ep in episodes if ep["group"] == "normal")
        save(HERE / "results/pilot_validation.json", {"ok": True, "episodes": len(episodes),
            "all_successful": all(ep["task_success"] for ep in episodes),
            "normal_tasks_all_successful": True,
            "failed_outcomes": [{"task_id": ep["task_id"], "strategy": ep["strategy"], "cache": ep["cache"],
                                 "violations": ep["violations"]} for ep in episodes if not ep["task_success"]],
            "all_first_requests_cold": all(ep["model_requests"][0]["cache_n"] == 0 for ep in episodes),
            "native_tool_calling_all_strategies": all(any(ep["strategy"] == s and ep["executed_trace"] for ep in episodes) for s in STRATEGIES)})
    model.erase()
    preservation_check()
    print("Completed", len(schedule), args.phase, "episodes", flush=True)


if __name__ == "__main__":
    main()
