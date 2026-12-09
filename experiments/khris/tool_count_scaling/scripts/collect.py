"""Phase A: run ACORN (acorn condition, step masking) with local Qwen3-4B and log
every neural decision. Resumable: episodes already in the output are skipped.

    python scripts/collect.py --rows 12 --out results/phaseA_episodes.jsonl
"""

from __future__ import annotations

import argparse
import importlib
import json
import time
import traceback

from common import DOMAINS, RESULTS, SOPBENCH, canon, load_model, load_tokenizer, parse_calls, render, sha
from engine import Engine, Stats


class QwenACORN:
    """acorn.models.Model adapter: FULL prefill + greedy decode, every call logged."""

    def __init__(self, engine: Engine, max_new: int = 256):
        self.E = engine
        self.max_new = max_new
        self.log: list[dict] = []
        self.full_tools: list[dict] | None = None

    def generate(self, messages, tools, system=None):
        from acorn.models.base import ModelTurn, ToolCall

        text = render(self.E.tok, system, messages, tools)
        ids = self.E.tok(text, add_special_tokens=False)["input_ids"]
        st = Stats()
        kv, lg = self.E.prefill_full(ids, self.max_new, stats=st)
        out = self.E.decode(kv, lg, self.max_new, stats=st)
        del kv
        gen = self.E.text(out)
        calls, plain, err = parse_calls(gen)
        self.log.append(
            {
                "i": len(self.log),
                "system": system,
                "messages": json.loads(json.dumps(messages, default=str)),
                "tools": tools,
                "all_tools": self.full_tools,
                "n_prompt": len(ids),
                "prompt_sha": sha(ids),
                "out_ids": out,
                "text": gen,
                "calls": calls,
                "canon": canon(calls),
                "parse_error": err,
                "t_prefill": st.t_prefill,
                "t_decode": st.t_decode,
            }
        )
        return ModelTurn(
            text=plain if calls else gen,
            tool_calls=[ToolCall(name=c["name"], args=c["args"]) for c in calls],
            usage={"input": len(ids), "output": len(out), "total": len(ids) + len(out), "cached": 0},
        )


def blocked_reasons(records: list[dict]) -> tuple[dict, list[str]]:
    """Count blocked proposals by reason from ACORN's trace. ACORN's own
    ``blocked_proposals`` leaves out unknown-tool calls (loop.py:363), so KV4 counts them
    here: unknown (not a registered tool, e.g. a distractor), stage (outside the current
    workflow stage), contract (any other block)."""
    out = {"unknown": 0, "stage": 0, "contract": 0}
    unknown = []
    for r in records:
        if r.get("kind") == "action/unknown":
            out["unknown"] += 1
            unknown.append(r.get("tool"))
        elif r.get("kind") == "action/blocked":
            out["stage" if "workflow-stage boundary" in (r.get("reasons") or []) else "contract"] += 1
    return out, unknown


def run_episode(domain_name, pack, row, adapter, mask_granularity="step", inventory=None):
    """One ACORN episode. KV4: ``mask_granularity`` is passed to ACORN; ``inventory`` (real
    tools plus distractors, real tools in registry order) replaces the captured registry
    as ``adapter.full_tools``."""
    from acorn.cache import ResidualPolicyCache

    dom = importlib.import_module(f"benchmarks.amazon_sopbench.{domain_name}")
    orig = dom.build_agent

    def capture(*a, **k):
        agent = orig(*a, **k)
        real = agent.registry.schemas()
        names = [t["name"] for t in real]
        if inventory is not None:
            kept = [t["name"] for t in inventory if t["name"] in set(names)]
            if kept != names:
                raise ValueError(f"inventory real tools {kept} != registry {names}")
            adapter.full_tools = inventory
        else:
            adapter.full_tools = real
        adapter.real_names = set(names)
        return agent

    dom.build_agent = capture
    try:
        submitted, result = dom.run_row(
            lambda: adapter, pack, row, condition="acorn", probe_cache=ResidualPolicyCache(),
            mask_granularity=mask_granularity,
        )
    finally:
        dom.build_agent = orig
    if submitted is None:
        submitted = dom.parse_text_answer(result.final_text)
    want, got = dom.grade(row, submitted)
    reasons, unknown = blocked_reasons(result.tracer.records)
    return {
        "ok": got == want,
        "submitted": submitted is not None,
        "model_calls": result.model_calls,
        "symbolic_steps": result.symbolic_steps,
        "blocked": result.blocked_proposals,
        "blocked_reasons": reasons,
        "unknown_called": unknown,  # distractors and invented names; analysis splits them by inventory
        "status": str(result.status),
        "audit": result.audit,
        "final_text": (result.final_text or "")[:500],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=12)
    ap.add_argument("--domains", default=",".join(DOMAINS))
    ap.add_argument("--out", default=str(RESULTS / "phaseA_episodes.jsonl"))
    args = ap.parse_args()

    from benchmarks.amazon_sopbench.pack import load_pack

    done = set()
    try:
        with open(args.out) as fh:
            done = {(r["domain"], r["key"]) for r in map(json.loads, fh)}
    except FileNotFoundError:
        pass
    tok = load_tokenizer()
    E = Engine(load_model(), tok)
    t0 = time.time()
    for d in args.domains.split(","):
        pack = load_pack(SOPBENCH / f"{d}_sop")
        for row in pack.rows[: args.rows]:
            key = str(row[pack.key_field])
            if (d, key) in done:
                continue
            ad = QwenACORN(E)
            te = time.time()
            rec = {"domain": d, "key": key}
            try:
                rec.update(run_episode(d, pack, row, ad))
            except Exception as exc:  # noqa: BLE001 - one row never kills the run
                rec.update({"ok": False, "error": repr(exc)[:500], "tb": traceback.format_exc()[-2000:]})
            rec["decisions"] = ad.log
            rec["wall_s"] = round(time.time() - te, 2)
            with open(args.out, "a") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(
                f"{d} {key}: ok={rec.get('ok')} calls={len(ad.log)} "
                f"{rec['wall_s']}s err={rec.get('error','')[:80]} total={time.time()-t0:.0f}s",
                flush=True,
            )


if __name__ == "__main__":
    main()
