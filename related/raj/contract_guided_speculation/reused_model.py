"""Existing cache-friendly Model HTTP, settings, counters and reset methods."""
from copy import deepcopy
import json,time
from snapshots import benchmark as original

class Model(original.LocalModel):
    def __init__(self):
        super().__init__(base_url="http://127.0.0.1:8089/v1")
        self.cache_enabled = False
        self.current_admissible = []
        self.root_url = self.base_url.removesuffix("/v1")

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
