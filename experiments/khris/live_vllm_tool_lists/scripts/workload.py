"""RV3 workload: KV4's logged prompts (token ids) and output lengths, copied unchanged into data/.

Each policy maps to one KV4 cell (4B, L40S closed-loop run):
  DYNAMIC   = KV4 STEP+M native   (4b_STEP_M_native_na_cuda): tool list = admissible tools, changes per step
  STABLE    = KV4 STABLE native   (4b_STABLE_native_far_cuda): full native list, same every step
  STABLE200 = KV4 STABLE @200 far (4b_STABLE_200_far_cuda): full list padded to 200 tools
The logged prompt count is ``n_prompt`` in the cell's decision records; the ids come from the
``.prompts.jsonl.gz`` sidecar (KV4's replay_vllm.load_cell format).
"""

from __future__ import annotations

import gzip
import json
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
POLICIES = {
    "DYNAMIC": "4b_STEP_M_native_na_cuda",
    "STABLE": "4b_STABLE_native_far_cuda",
    "STABLE200": "4b_STABLE_200_far_cuda",
}


def _logged(cell: str) -> dict:
    out = {}
    with open(DATA / f"{cell}.jsonl") as fh:
        for line in fh:
            ep = json.loads(line)
            for d in ep["decisions"]:
                out[(ep["domain"], ep["key"], d["i"])] = (d["n_prompt"], d["n_out"])
    return out


def load_episodes(policy: str, limit: int | None = None) -> list[dict]:
    cell = POLICIES[policy]
    logged = _logged(cell)
    eps: "OrderedDict[tuple, list]" = OrderedDict()
    with gzip.open(DATA / f"{cell}.prompts.jsonl.gz", "rt") as fh:
        for line in fh:
            r = json.loads(line)
            n_prompt, _ = logged[(r["domain"], r["key"], r["i"])]
            eps.setdefault((r["domain"], r["key"]), []).append(
                {"i": r["i"], "ids": r["ids"], "n_out": r["n_out"], "n_prompt_logged": n_prompt})
    out, seen = [], set()
    for idx, ((dom, key), decs) in enumerate(eps.items()):
        decs.sort(key=lambda d: d["i"])
        out.append({"domain": dom, "key": key, "ep_index": idx, "domain_first": dom not in seen, "decisions": decs})
        seen.add(dom)
    return out[:limit] if limit else out


def check_data() -> dict:
    """Logged n_prompt == len(ids) and logged n_out == sidecar n_out for every decision of every policy."""
    bad, n = [], 0
    for pol, cell in POLICIES.items():
        logged = _logged(cell)
        for e in load_episodes(pol):
            for d in e["decisions"]:
                n += 1
                lp, lo = logged[(e["domain"], e["key"], d["i"])]
                if lp != len(d["ids"]) or lo != d["n_out"] or d["n_out"] < 1:
                    bad.append((pol, e["key"], d["i"], lp, len(d["ids"]), lo, d["n_out"]))
    return {"ok": not bad, "decisions": n, "bad": bad[:20]}


if __name__ == "__main__":
    print(json.dumps(check_data()))
