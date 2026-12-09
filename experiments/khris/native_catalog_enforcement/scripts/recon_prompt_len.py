"""KV6 recon (3g, context budget): token length of the release's own assistant system prompt
per task (env_mode=prompt, tool_list=full, constraint_descr_format=structured,
default_constraint_option=full, as in the README rows), built by the release's
task_default_dep_full + task_initializer. Qwen3-4B-Instruct-2507 tokenizer, offline.

    python -I -B recon_prompt_len.py  ->  results/recon/prompt_len.txt
"""
import os
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
os.environ["HF_HUB_OFFLINE"] = "1"
HF = Path.home() / "ucb-capstone-runtime" / "KV5_fastforward_ablation" / ".runtime" / "hf"


def main():
    from transformers import AutoTokenizer

    from env.task import task_default_dep_full, task_initializer

    tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-4B-Instruct-2507",
                                        revision="cdbee75f17c01a7cc42f958dc650907174af0554", cache_dir=str(HF))
    lines = []
    for d in P.DOMAINS:
        dif, ddf, ddfd = task_default_dep_full(d, "full", "structured")
        lens = []
        for t in P.load_tasks(d):
            t = {k: v for k, v in t.items() if k != "_id"}
            _sys, _u, ai, _ti = task_initializer(d, t, dif, ddf, ddfd, None, "prompt", False, "structured")
            lens.append(len(tok(ai["instructions"], add_special_tokens=False)["input_ids"]))
        lines.append(f"{d:14s} system prompt tokens (SOP included): min={min(lens)} median={statistics.median(lens)} "
                     f"max={max(lens)} over {len(lens)} tasks")
    (P.RECON / "prompt_len.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
