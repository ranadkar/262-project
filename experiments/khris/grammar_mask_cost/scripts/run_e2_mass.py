"""E2 Part D2: how much probability mass does the mask remove, per step?

Greedy decoding under the X+R mask (ebnf_exact plus a respond branch) for each Part D
request. At every step we record the model's unmasked probability mass on tokens the mask
forbids. Hypothesis: forbidden requests show a large removed-mass spike (the model "wanted"
a forbidden value), legal requests do not, so the spike can trigger a fallback (refuse /
gate-style feedback) instead of a forced substitute call.
"""
from __future__ import annotations

import json
from pathlib import Path

import torch
import xgrammar as xgr
from transformers import AutoModelForCausalLM, AutoTokenizer

from e2_semantics import allowed_constraints
from run_e2_model import MODEL, REQUESTS, REV, SPEC, STATE, SYSTEM, respond_grammar

ROOT = Path(__file__).resolve().parents[1]


def main():
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(MODEL, revision=REV)
    model = AutoModelForCausalLM.from_pretrained(MODEL, revision=REV, dtype=torch.float16).to(dev).eval()
    info = xgr.TokenizerInfo.from_huggingface(tok, vocab_size=model.config.vocab_size)
    cg = xgr.GrammarCompiler(info).compile_grammar(respond_grammar(allowed_constraints(SPEC, STATE)))
    rows = []
    for prompt, intended in REQUESTS:
        msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
        ids = tok(tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True,
                                          enable_thinking=False), return_tensors="pt").input_ids.to(dev)
        m = xgr.GrammarMatcher(cg)
        bm = xgr.allocate_token_bitmask(1, info.vocab_size)
        steps, out, past = [], [], None
        with torch.no_grad():
            for _ in range(96):
                o = model(input_ids=ids if past is None else ids[:, -1:], past_key_values=past, use_cache=True)
                past = o.past_key_values
                logits = o.logits[0, -1].float().cpu()
                probs = torch.softmax(logits, -1)
                m.fill_next_token_bitmask(bm)
                masked = logits.clone().unsqueeze(0)
                xgr.apply_token_bitmask_inplace(masked, bm)
                allowed = torch.isfinite(masked[0])
                removed = float(probs[~allowed].sum())
                top = int(torch.argmax(logits))
                t = int(torch.argmax(masked[0]))
                steps.append(dict(removed=removed, top_unmasked=tok.decode([top]), chosen=tok.decode([t]),
                                  overridden=top != t))
                if m.is_terminated() or t in m.stop_token_ids:
                    break
                m.accept_token(t)
                out.append(t)
                ids = torch.cat([ids, torch.tensor([[t]], device=dev)], dim=1)
                if m.is_terminated():
                    break
        peak = max(steps, key=lambda s: s["removed"])
        over = [s for s in steps if s["overridden"]]
        opk = max(over, key=lambda s: s["removed"]) if over else None
        rows.append(dict(request=prompt, forbidden=intended is None, output=tok.decode(out),
                         max_removed_any=peak["removed"], overrides=len(over),
                         max_removed_on_override=opk["removed"] if opk else 0.0,
                         model_wanted=opk["top_unmasked"] if opk else None,
                         mask_gave=opk["chosen"] if opk else None, steps=steps))
        print(f"{'FORBIDDEN' if intended is None else 'legal    '} any={peak['removed']:.3f} "
              f"overrides={len(over)} on_override={(opk or {}).get('removed', 0):.3f} "
              f"wanted={(opk or {}).get('top_unmasked')!r} got={(opk or {}).get('chosen')!r} | {tok.decode(out)[:70]}", flush=True)
    (ROOT / "results/e2_mass.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
