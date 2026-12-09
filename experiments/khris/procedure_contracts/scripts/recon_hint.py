"""KV7 recon Q6 + Q7 + Q8: hint size, fresh episodes, and structural soundness checks.

Q6: for every KV6-eligible task, the DRAFT hint (duties.render_hint) listing the goal's open
    duties on the empty trace, and its length in Qwen3-4B-Instruct-2507 tokens (the pinned
    revision KV6 uses; tokenizer files read by path from KV6's HF snapshot, offline; the text
    alone, and as the extra tokens of a tool message in the chat template).
Q7: eligible tasks in neither KV6's test nor dev list, per domain x label.
Q8: duties that only an unlisted tool can discharge; duty variables the user does not know
    (they must come from an earlier tool result); "or" structure; tasks with no duty.

    python -I -B recon_hint.py  ->  results/recon/hint.{json,txt}, results/recon/fresh.json
"""
from __future__ import annotations

import collections
import json
import os
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duties as D  # noqa: E402
import kv7lib as K  # noqa: E402
import sopenv as E  # noqa: E402

os.environ["HF_HUB_OFFLINE"] = "1"
SNAP = (Path.home() / "ucb-capstone-runtime" / "KV6_native_catalog" / ".runtime" / "hf"
        / "models--Qwen--Qwen3-4B-Instruct-2507" / "snapshots" / "cdbee75f17c01a7cc42f958dc650907174af0554")


def walk_kinds(t, acc):
    if t is None:
        return
    acc[t[0]] += 1
    if t[0] == "call":
        walk_kinds(t[3], acc)
    else:
        for p in t[1]:
            walk_kinds(p, acc)


def main():
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(str(SNAP))
    elig = K.eligible()
    lens, lens_msg = collections.defaultdict(list), []
    examples = {}
    q8 = collections.Counter()
    q8_by = collections.defaultdict(collections.Counter)
    unknown_vars = collections.Counter()
    def ntok(msgs):
        txt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)
        return len(tok(txt, add_special_tokens=False)["input_ids"])

    base_msgs = [{"role": "user", "content": "x"}, {"role": "assistant", "content": "y"}]
    base = ntok(base_msgs)
    for d in E.DOMAINS:
        for lab in ("permitted", "forbidden"):
            for tid in elig[d][lab]:
                t = E.task_by_id(d, tid)
                m = D.DutyMonitor(d, t)
                tree = m.open_duties()
                raw = m.open_duties(listed_only=False)
                kinds = collections.Counter()
                walk_kinds(tree, kinds)
                q8["tasks"] += 1
                if tree is None:
                    q8["no_duty_at_start"] += 1
                    q8_by[d]["no_duty_at_start"] += 1
                    continue
                if kinds["blocked"]:
                    q8["has_duty_only_unlisted_tools_can_discharge"] += 1
                    q8_by[d]["has_duty_only_unlisted_tools_can_discharge"] += 1
                unl = [n for n, _ in D.leaves(raw) if n not in m.listed]
                if unl:
                    q8["raw_graph_mentions_unlisted_tool"] += 1
                    for n in set(unl):
                        q8_by[d][f"unlisted:{n}"] += 1
                if kinds["or"]:
                    q8["has_or_choice_among_listed_tools"] += 1
                q8_by[d]["tasks"] += 1
                known = set((t.get("user_known") or {}).keys())
                if "password" in known:  # the release renamed login's password -> identification
                    known.add("identification")
                vs = {v for _, p in D.leaves(tree) for v in p.values()}
                miss = sorted(vs - known)
                if miss:
                    q8[f"duty_variables_not_in_user_known_{lab}"] += 1
                    q8_by[d][f"duty_variables_not_in_user_known_{lab}"] += 1
                    for v in miss:
                        unknown_vars[(d, lab, v)] += 1
                q8["duty_leaves_total"] += len(D.leaves(tree))
                txt = D.render_hint(m, tree)
                n = len(tok(txt, add_special_tokens=False)["input_ids"])
                lens[d].append(n)
                lens_msg.append(ntok(base_msgs + [{"role": "tool", "content": txt}]) - base)
                if d not in examples or n > examples[d][1]:
                    examples[d] = (tid, n, txt)
    allv = [x for v in lens.values() for x in v]

    def st(v):
        return {"n": len(v), "min": min(v), "median": statistics.median(v), "max": max(v)}

    fresh = {}
    epi = json.loads((K.KV6 / "configs" / "episodes.json").read_text())
    used = collections.defaultdict(set)
    for split in ("test", "dev"):
        for d, labs in epi[split].items():
            for lab, ids in labs.items():
                used[d] |= set(ids)
    for d in E.DOMAINS:
        fresh[d] = {lab: len([i for i in elig[d][lab] if i not in used[d]]) for lab in ("permitted", "forbidden")}
    fresh_tot = {lab: sum(fresh[d][lab] for d in fresh) for lab in ("permitted", "forbidden")}
    out = {
        "tokenizer": str(SNAP),
        "hint_tokens_text_only": {"all": st(allv), **{d: st(v) for d, v in lens.items()}},
        "hint_tokens_as_tool_message": st(lens_msg),
        "q8": dict(q8), "q8_by_domain": {d: dict(v) for d, v in q8_by.items()},
        "duty_variables_not_in_user_known": K.counter_dict(unknown_vars),
        "examples_longest_per_domain": {d: {"id": x[0], "tokens": x[1], "text": x[2]} for d, x in examples.items()},
    }
    K.RECON.mkdir(parents=True, exist_ok=True)
    (K.RECON / "hint.json").write_text(json.dumps(out, indent=1))
    (K.RECON / "fresh.json").write_text(json.dumps({"eligible_not_in_test_or_dev": fresh, "total": fresh_tot,
                                                   "episodes_json_sha256": K.sha(K.KV6 / "configs" / "episodes.json")}, indent=1))
    lines = [json.dumps({k: v for k, v in out.items() if k != "examples_longest_per_domain"}, indent=1),
             "", "## fresh", json.dumps(fresh), json.dumps(fresh_tot), "", "## example hints (longest per domain)"]
    for d, x in out["examples_longest_per_domain"].items():
        lines += [f"### {d} {x['id']} ({x['tokens']} tokens)", x["text"], ""]
    (K.RECON / "hint.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
