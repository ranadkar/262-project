"""Memory and speed check before the pilot (dev episode only): load Qwen3-4B fp32 on MPS, render
the first prompt of one dev episode with the native and with the pooled catalog, prefill it with
engine.Engine.prefill_full, decode 16 tokens, then prefill_reuse a prompt extended by a fake tool
turn (the pattern of the next decision). Reports tokens, seconds and MPS memory.

    python -I -B scripts/memcheck.py --id bank:transfer_funds#0  ->  results/pilot/memcheck.json
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
import warnings  # noqa: E402

warnings.simplefilter("ignore")
import torch  # noqa: E402

import arms as A  # noqa: E402
import catalog as C  # noqa: E402
import common  # noqa: E402
import decoding as D  # noqa: E402
import loop as L  # noqa: E402
import sopenv as E  # noqa: E402
from engine import Engine, Stats  # noqa: E402


def gb(x):
    return round(x / 2**30, 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", default="bank:transfer_funds#0")
    args = ap.parse_args()
    d, i = args.id.split(":")
    t = E.task_by_id(d, i)
    env = E.TaskEnv(d, t)
    tok = common.load_tokenizer("4b")
    t0 = time.time()
    model = common.load_model("4b", "float32", "mps")
    eng = Engine(model, tok)
    out = {"episode": args.id, "load_s": time.time() - t0, "after_load_gb": gb(torch.mps.driver_allocated_memory())}
    msgs = [{"role": "user", "content": env.first_user}]
    for cat in ("native", "pooled"):
        tools = C.tools_for(cat, d)
        txt = L.render_release(tok, env.instructions, msgs, tools)
        ids = tok(txt, add_special_tokens=False)["input_ids"]
        st = Stats()
        kv, lg = eng.prefill_full(ids, 1024, stats=st)
        peak1 = torch.mps.driver_allocated_memory()
        outi, cap = D.decode_until(eng, kv, lg, 16, {tok.convert_tokens_to_ids("</tool_call>")}, stats=st)
        gen = eng.text(outi)
        msgs2 = msgs + [{"role": "assistant", "content": "", "tool_calls": [{"name": "login_user", "args": {"username": "x"}}]},
                        {"role": "tool", "content": "False"}]
        txt2 = L.render_release(tok, env.instructions, msgs2, tools)
        ids2 = tok(txt2, add_special_tokens=False)["input_ids"]
        st2 = Stats()
        kv2, lg2, lcp = eng.prefill_reuse(kv, ids + outi[: kv.n - len(ids)], ids2, 1024, stats=st2)
        peak2 = torch.mps.driver_allocated_memory()
        del kv
        o2, _ = D.decode_until(eng, kv2, lg2, 16, set(), stats=st2)
        out[cat] = {"n_prompt": len(ids), "prefill_s": st.t_prefill, "decode16_s": st.t_decode,
                    "decode_s_per_token": st.t_decode / max(1, len(outi)), "first_tokens": gen,
                    "mem_after_prefill_gb": gb(peak1), "n_prompt2": len(ids2), "reused": lcp,
                    "prefill_reuse_s": st2.t_prefill, "mem_with_two_caches_gb": gb(peak2),
                    "decode16_s_at_2": st2.t_decode}
        del kv2
        torch.mps.empty_cache()
        print(cat, json.dumps(out[cat]), flush=True)
    out["recommended_max_gb"] = gb(torch.mps.recommended_max_memory())
    (P.KV6 / "results" / "pilot" / "memcheck.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
