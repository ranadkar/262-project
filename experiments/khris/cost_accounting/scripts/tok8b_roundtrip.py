"""Evidence for REQUEST §5.4 option (b): every prompt KV4 logged for the two 8B native CUDA cells
(token ids written by the Qwen3-8B tokenizer) is decoded with the local Qwen3-4B-Instruct-2507 tokenizer and
re-encoded; the ids must come back identical.

    python -I -B scripts/tok8b_roundtrip.py      -> results/tok8b_roundtrip.json
"""
from __future__ import annotations

import gzip
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fig_c  # noqa: E402
from common import RESULTS, SRC, sha256  # noqa: E402

CELLS = ["8b_STEP_M_native_na_cuda", "8b_STABLE_native_far_cuda"]


def main():
    tok = fig_c.load_tokenizer_4b()
    out = {"run_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "tokenizer": "Qwen/Qwen3-4B-Instruct-2507 cdbee75f (local copy)", "cells": {}}
    for c in CELLS:
        p = SRC["KV4"] / "results" / "cells" / f"{c}.prompts.jsonl.gz"
        n = same = toks = 0
        max_id = 0
        first_diff = None
        with gzip.open(p, "rt") as f:
            for line in f:
                r = json.loads(line)
                ids = json.loads(r["ids"]) if isinstance(r["ids"], str) else r["ids"]
                back = tok(tok.decode(ids, skip_special_tokens=False), add_special_tokens=False)["input_ids"]
                n += 1
                toks += len(ids)
                max_id = max(max_id, max(ids))
                if back == ids:
                    same += 1
                elif first_diff is None:
                    first_diff = {"domain": r["domain"], "key": r["key"], "i": r["i"]}
        out["cells"][c] = {"file": str(p.relative_to(SRC["KV4"])), "sha256": sha256(p), "prompts": n,
                           "identical": same, "tokens": toks, "max_id": max_id, "first_difference": first_diff}
    out["prompts"] = sum(v["prompts"] for v in out["cells"].values())
    out["identical"] = sum(v["identical"] for v in out["cells"].values())
    out["tokens"] = sum(v["tokens"] for v in out["cells"].values())
    out["all_identical"] = out["prompts"] == out["identical"]
    (RESULTS / "tok8b_roundtrip.json").write_text(json.dumps(out, indent=1))
    print(f"8B prompts round-tripped through the 4B tokenizer: {out['identical']} of {out['prompts']} identical, "
          f"{out['tokens']} tokens")
    sys.exit(0 if out["all_identical"] else 1)


if __name__ == "__main__":
    main()
