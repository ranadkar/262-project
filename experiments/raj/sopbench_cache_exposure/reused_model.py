"""Model instrumentation copied from cache_friendly_exposure; see saved diff."""
from copy import deepcopy
import json,time
from snapshots import benchmark as original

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
        body.update(seed=original.SEED, max_tokens=768, top_p=1.0, top_k=0, min_p=0.0,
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
            counterfactual["messages"][0]["content"] = self.procedure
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
