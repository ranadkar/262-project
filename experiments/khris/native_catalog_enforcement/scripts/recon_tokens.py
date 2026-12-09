"""KV6 recon (task 3g): pooled-catalog name collisions and tool-block token lengths.

Tool schemas are the ones the release hands the model in env_mode=prompt, tool_list=full:
env/task.py create_assistant(domain, shuffle_func=False, mode="prompt", included_functions=None)
(description = action_descriptions + action_returns, internal_get_database removed), plus
run_simulation.py's exit_conversation, rebuilt with the same shape swarm/util.py
function_to_json produces (swarm/ imports openai, so it is not imported here).

Token lengths use the Qwen3-4B-Instruct-2507 tokenizer at the pinned revision from KV5's
HF cache (tokenizer files only, offline; no weights loaded). The tool block is measured as
len(template(system, user, tools)) - len(template(system, user, no tools)), i.e. it
includes the template's tool preamble; per-tool lengths are the tokens of the exact line
the template writes for that tool (json.dumps of {"type": "function", "function": ...}).

    python -I -B recon_tokens.py  ->  results/recon/tokens.{json,txt}
"""
import collections
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
os.environ["HF_HUB_OFFLINE"] = "1"
HF = Path.home() / "ucb-capstone-runtime" / "KV5_fastforward_ablation" / ".runtime" / "hf"
MODEL, REV = "Qwen/Qwen3-4B-Instruct-2507", "cdbee75f17c01a7cc42f958dc650907174af0554"

def _exit_doc():
    """exit_conversation's raw __doc__, read from run_simulation.py with ast (not executed)."""
    import ast

    tree = ast.parse((P.SOPBENCH / "run_simulation.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "exit_conversation":
            return ast.get_docstring(node, clean=False)
    raise LookupError("exit_conversation")


def exit_tool():
    # run_simulation.py exit_conversation through swarm.util.function_to_json
    return {"type": "function", "function": {"name": "exit_conversation", "description": _exit_doc(),
                                             "parameters": {"type": "object", "properties": {}, "required": []}}}


def domain_tools(domain):
    from env.task import create_assistant

    a = create_assistant(domain, False, "prompt", None, None)
    tools = [t for t in a["tools"]] + [exit_tool()]
    # the release passes {"function": ..., "type": "function"}; the Qwen template reads tool["function"]
    return [{"type": "function", "function": t["function"]} for t in tools], a["instructions"]


def main():
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV, cache_dir=str(HF))
    msgs = [{"role": "system", "content": "S"}, {"role": "user", "content": "U"}]

    def n_tokens(tools):
        txt = tok.apply_chat_template(msgs, tools=tools or None, add_generation_prompt=True, tokenize=False)
        return len(tok(txt, add_special_tokens=False)["input_ids"])

    base = n_tokens(None)
    out, lines = {"tokenizer": [MODEL, REV], "domains": {}}, []
    pooled, owners = [], collections.defaultdict(list)
    sysprompt_tokens = {}
    for d in P.DOMAINS:
        tools, instr = domain_tools(d)
        per = {t["function"]["name"]: len(tok(json.dumps(t, ensure_ascii=False), add_special_tokens=False)["input_ids"])
               for t in tools}
        block = n_tokens(tools) - base
        sysprompt_tokens[d] = len(tok(instr, add_special_tokens=False)["input_ids"])
        out["domains"][d] = {"n_tools": len(tools), "tool_block_tokens": block,
                             "per_tool_line_tokens": per,
                             "per_tool_mean": sum(per.values()) / len(per), "max_tool": max(per.items(), key=lambda x: x[1]),
                             "release_system_prompt_tokens_no_task_sop": sysprompt_tokens[d]}
        lines.append(f"{d:14s} tools={len(tools):3d} tool_block={block:6d} tokens  mean/tool={sum(per.values())/len(per):6.1f} "
                     f"max={max(per.items(), key=lambda x: x[1])}  release system prompt (default SOP, no task)="
                     f"{sysprompt_tokens[d]}")
        for t in tools:
            owners[t["function"]["name"]].append((d, t))
    # collisions
    coll = {}
    for name, lst in owners.items():
        if len(lst) > 1:
            same = all(json.dumps(x[1], sort_keys=True) == json.dumps(lst[0][1], sort_keys=True) for x in lst)
            same_params = all(json.dumps(x[1]["function"]["parameters"], sort_keys=True)
                              == json.dumps(lst[0][1]["function"]["parameters"], sort_keys=True) for x in lst)
            coll[name] = {"domains": [x[0] for x in lst], "identical_schema": same, "identical_parameters": same_params}
    # pooled catalog: every domain's tools in domain order; colliding names kept once (first owner)
    seen = set()
    for d in P.DOMAINS:
        for t in domain_tools(d)[0]:
            n = t["function"]["name"]
            if n not in seen:
                seen.add(n)
                pooled.append(t)
    all_with_dupes = sum(out["domains"][d]["n_tools"] for d in P.DOMAINS)
    pooled_block = n_tokens(pooled) - base
    out["collisions"] = coll
    out["pooled"] = {"n_tools_with_duplicates": all_with_dupes, "n_unique_names": len(pooled),
                     "tool_block_tokens_unique_first_owner": pooled_block,
                     "sum_of_domain_blocks": sum(out["domains"][d]["tool_block_tokens"] for d in P.DOMAINS)}
    lines.append("")
    lines.append(f"pooled: {all_with_dupes} tool entries, {len(pooled)} unique names; pooled block (first owner kept) "
                 f"= {pooled_block} tokens; sum of the seven domain blocks = {out['pooled']['sum_of_domain_blocks']}")
    lines.append(f"name collisions ({len(coll)}):")
    for n, c in sorted(coll.items()):
        lines.append(f"   {n:40s} {c['domains']} identical_schema={c['identical_schema']} "
                     f"identical_parameters={c['identical_parameters']}")
    (P.RECON / "tokens.json").write_text(json.dumps(out, indent=1))
    (P.RECON / "tokens.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
