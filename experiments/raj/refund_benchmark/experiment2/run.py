"""Six conditions x 20 tasks x three repetitions, using Experiment 1's loop."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import platform
import random
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
sys.path.insert(0, str(PARENT))
import benchmark as original
from common_loop import run_episode

CONDITIONS = ("contragent", "mask_only", "acorn_full")
CACHES = ("cache_off", "cache_on")
CONFIGS = tuple(itertools.product(CONDITIONS, CACHES))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


class Model(original.LocalModel):
    def __init__(self):
        super().__init__()
        self.cache_enabled = False

    def erase(self):
        t0 = time.perf_counter()
        response = self.client.post(self.base_url.removesuffix("/v1") + "/slots/0?action=erase", json={})
        response.raise_for_status()
        result = response.json()
        assert result["id_slot"] == 0 and "n_erased" in result
        return {"response": result, "wall_s": time.perf_counter() - t0}

    def _post(self, body):
        # Same settings as Experiment 1; cache controls and explicit slot are added.
        body.update(seed=original.SEED, max_tokens=384, top_p=1.0, top_k=0, min_p=0.0,
                    parallel_tool_calls=False, cache_prompt=self.cache_enabled, stream=False,
                    id_slot=0, n_cache_reuse=0)
        t0 = time.perf_counter()
        response = self.client.post(f"{self.base_url}/chat/completions", json=body)
        elapsed = time.perf_counter() - t0
        response.raise_for_status()
        raw = response.json()
        timing, usage = raw["timings"], raw["usage"]
        assert timing["prompt_n"] + timing["cache_n"] == usage["prompt_tokens"], (timing, usage)
        assert raw["choices"][0]["finish_reason"] != "length", "Truncated model response"
        if not self.cache_enabled:
            assert timing["cache_n"] == 0
        self.records.append({"request": body, "response": raw, "http_wall_s": elapsed,
                             "schemas_exposed": len(body.get("tools", [])),
                             "input_tokens": usage["prompt_tokens"], "output_tokens": usage["completion_tokens"],
                             **{k: timing[k] for k in ("cache_n", "prompt_n", "prompt_ms", "predicted_ms")}})
        return raw


def validate_cache(model):
    """Exact repeated prefix, followup extension, and cold reset in both modes."""
    evidence = {}
    content = "A refund requires identity verification followed by one refund and its receipt. " * 64
    for cache in CACHES:
        model.cache_enabled = cache == "cache_on"
        model.records = []
        initial_reset = model.erase()
        body = {"model": original.MODEL, "temperature": 0,
                "messages": [{"role": "system", "content": "Reply only OK."}, {"role": "user", "content": content}]}
        first = model._post(dict(body))
        second = model._post(dict(body))
        followup = {**body, "messages": body["messages"] + [first["choices"][0]["message"], {"role": "user", "content": "Confirm once more."}]}
        third = model._post(followup)
        post_reset = model.erase()
        fourth = model._post(dict(body))
        assert first["timings"]["cache_n"] == fourth["timings"]["cache_n"] == 0
        if model.cache_enabled:
            assert second["timings"]["cache_n"] > 0 and third["timings"]["cache_n"] > 0
        else:
            assert all(r["cache_n"] == 0 for r in model.records)
        evidence[cache] = {"initial_reset": initial_reset, "post_reset": post_reset, "requests": model.records}
        print("Cache validation", cache, [(r["cache_n"], r["prompt_n"]) for r in model.records], flush=True)
    save(HERE / "results/cache_validation.json", evidence)
    model.erase()


def measured_episode(model, task, condition, cache, shared):
    model.cache_enabled = cache == "cache_on"
    model.records = []
    reset = model.erase()  # outside episode wall time, identical protocol in all cells
    episode = run_episode(task, condition, model, shared)
    records = episode["model_requests"]
    assert records and records[0]["cache_n"] == 0, "Cross-episode contamination"
    assert episode["llm_calls"] == len(records)
    assert condition != "mask_only" or episode["symbolic_actions"] == 0
    assert (episode["native_replay"]["verdict"] == "PASS") == episode["procedural_compliance"]
    episode.update(cache=cache, cache_reset=reset,
                   cache_tokens=sum(r["cache_n"] for r in records),
                   prefill_tokens=sum(r["prompt_n"] for r in records),
                   prompt_ms=sum(r["prompt_ms"] for r in records),
                   generation_ms=sum(r["predicted_ms"] for r in records))
    episode["other_ms"] = episode["wall_s"] * 1000 - episode["prompt_ms"] - episode["generation_ms"]
    return episode


def metadata():
    def command(*args):
        return subprocess.check_output(args, cwd=PARENT, stderr=subprocess.STDOUT, text=True).strip()
    save(HERE / "results/environment.json", {
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(), "python": platform.python_version(),
        "seed": original.SEED, "max_steps": original.MAX_STEPS, "model": original.MODEL,
        "procedure": original.PROCEDURE, "gpu": command("nvidia-smi"),
        "framework_commits": {r: (original.FRAMEWORKS / r / "REVISION").read_text().strip() for r in ("ACORN", "ContrAgent")},
        "llama_cpp_commit": command("git", "-C", "vendor/llama.cpp", "rev-parse", "HEAD"),
        "llama_cpp_version": command("vendor/llama.cpp/build-cuda/bin/llama-server", "--version"),
        "server_script": (HERE / "serve.sh").read_text(),
        "packages": command("uv", "pip", "freeze"),
        "source_sha256": {str(p.relative_to(PARENT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in
                          [PARENT / "benchmark.py", PARENT / "tasks.json", PARENT / "policy.yaml", HERE / "run.py", HERE / "common_loop.py"]},
        "model_manifest": json.loads((PARENT / "results/model_manifest.json").read_text()),
        "timing_protocol": "Episode wall excludes slot erase, independent audit and file IO; reset duration saved separately. One inference slot, serial requests, per-request exact-prefix caching switch, no RAM prompt cache or KV shifting."})


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repetitions", type=int, default=3)
    p.add_argument("--validate-only", action="store_true")
    args = p.parse_args()
    assert not (HERE / "results/episodes.jsonl").exists(), "Refusing to overwrite measured data"
    model = Model()
    validate_cache(model)
    shared = original.library()
    verification = shared.verify()
    assert verification.ok
    save(HERE / "results/library_verification.json", {"report": verification.render()})
    warm = []
    warm_task = {"id": "warmup", "group": "warmup", "prompt": "Please process my refund using the standard procedure."}
    for condition, cache in CONFIGS:
        episode = measured_episode(model, warm_task, condition, cache, shared)
        assert episode["task_success"], (condition, cache, episode)
        if condition == "mask_only":
            receipt = [a for a in episode["attempts"] if a["tool"] == "send_receipt" and a["executed"]]
            assert len(receipt) == 1 and receipt[0]["source"] == "model"
            assert any(t["schema_names"] == ["send_receipt"] for t in episode["turns"] if t["kind"] == "model")
        warm.append(episode)
    save(HERE / "results/warmup.json", warm)
    if args.validate_only:
        return
    metadata()
    tasks = json.loads((PARENT / "tasks.json").read_text())
    # Balanced Latin square, six configurations, with every cell in each position
    # exactly 10 times across 60 matched task/repetition blocks.
    base = [0, 1, 5, 2, 4, 3]
    schedule = []
    block = 0
    for repetition in range(args.repetitions):
        shuffled = list(tasks)
        random.Random(original.SEED + repetition).shuffle(shuffled)
        for task in shuffled:
            order = [CONFIGS[(x + block) % 6] for x in base]
            schedule.extend((repetition, task, c, cache) for c, cache in order)
            block += 1
    save(HERE / "results/schedule.json", [{"repetition": r, "task_id": t["id"], "condition": c, "cache": k} for r, t, c, k in schedule])
    with (HERE / "results/episodes.jsonl").open("x") as out:
        for i, (rep, task, condition, cache) in enumerate(schedule):
            ep = measured_episode(model, task, condition, cache, shared)
            ep.update(repetition=rep, run_index=i, episode_id=f"r{rep}:{task['id']}:{condition}:{cache}")
            out.write(json.dumps(ep) + "\n")
            out.flush()
            print(f"{i+1:03d}/{len(schedule)} rep={rep+1} {task['id']} {condition}/{cache} success={ep['task_success']} calls={ep['llm_calls']} symbolic={ep['symbolic_actions']} prefill={ep['prefill_tokens']} reused={ep['cache_tokens']} wall={ep['wall_s']:.3f}s", flush=True)
    model.erase()
    print("Completed", len(schedule), "episodes", flush=True)


if __name__ == "__main__":
    main()
