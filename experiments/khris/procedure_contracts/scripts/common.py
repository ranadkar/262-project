"""KV6 shared helpers: model registry, model/tokenizer loading, chat-template rendering, call
parsing. Every function below is copied VERBATIM from KV5
(`Experiments/KV5_fastforward_ablation/scripts/common.py`, sha256 in configs/provenance.json);
only the module header and the paths are KV6's (HF cache = KV6's runtime clone).
`tests/test_copies.py` checks the copies against the source.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime"
HF_CACHE = RUNTIME / "hf"
os.environ.setdefault("HF_HUB_OFFLINE", "1")

# model key -> (HF id, pinned revision): KV5's registry, verbatim
MODELS = {
    "4b": ("Qwen/Qwen3-4B-Instruct-2507", "cdbee75f17c01a7cc42f958dc650907174af0554"),
    "8b": ("Qwen/Qwen3-8B", "b968826d9c46dd6066d109eabc6255188de91218"),
}

_CALL = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.S)


def load_tokenizer(model="4b"):
    from transformers import AutoTokenizer

    mid, rev = MODELS[model]
    return AutoTokenizer.from_pretrained(mid, revision=rev, cache_dir=HF_CACHE)


def setup_device(device: str) -> None:
    """Keep float32 exact on CUDA (TF32 off). No-op elsewhere."""
    import torch

    if device.startswith("cuda"):
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.set_float32_matmul_precision("highest")


def load_model(model="4b", dtype="float32", device="mps"):
    import torch
    from transformers import AutoModelForCausalLM

    setup_device(device)
    mid, rev = MODELS[model]
    # On CUDA, load the weights straight onto the GPU: 8B fp32 (~32 GB) staged in host RAM
    # first is OOM-killed on the 32 GiB g6e.xlarge. Same weights and dtype, so no numeric change.
    extra = {"device_map": device} if device.startswith("cuda") else {}
    m = AutoModelForCausalLM.from_pretrained(
        mid,
        revision=rev,
        cache_dir=HF_CACHE,
        dtype=getattr(torch, dtype),
        attn_implementation="eager",
        **extra,
    )
    if not extra:
        m = m.to(device)
    return m.eval()


def to_hf_tools(schemas: list[dict]) -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": s["name"],
                "description": s.get("description", ""),
                "parameters": s.get("parameters", {"type": "object", "properties": {}}),
            },
        }
        for s in schemas
    ]


def to_hf_messages(system: str | None, messages: list[dict]) -> list[dict]:
    out = []
    if system:
        out.append({"role": "system", "content": system})
    for m in messages:
        if m["role"] == "assistant":
            calls = [
                {"type": "function", "function": {"name": c["name"], "arguments": c.get("args", {})}}
                for c in m.get("tool_calls") or []
            ]
            msg = {"role": "assistant", "content": m.get("content") or ""}
            if calls:
                msg["tool_calls"] = calls
            out.append(msg)
        elif m["role"] == "tool":
            out.append({"role": "tool", "content": m["content"]})
        else:
            out.append({"role": m["role"], "content": m["content"]})
    return out


def render(tok, system, messages, tools, model="4b") -> str:
    extra = {"enable_thinking": False} if model == "8b" else {}
    return tok.apply_chat_template(
        to_hf_messages(system, messages),
        tools=to_hf_tools(tools) if tools else None,
        add_generation_prompt=True,
        tokenize=False,
        **extra,
    )


def tool_line(tool_schema: dict) -> str:
    """The exact line the Qwen template emits for one tool (without newline)."""
    return json.dumps(to_hf_tools([tool_schema])[0], ensure_ascii=False)


def parse_calls(text: str) -> tuple[list[dict], str | None, bool]:
    """Returns (calls, plain_text, parse_error)."""
    calls, err = [], False
    for blob in _CALL.findall(text):
        try:
            obj = json.loads(blob)
            calls.append({"name": obj["name"], "args": obj.get("arguments", {}) or {}})
        except (ValueError, KeyError, TypeError):
            err = True
    if "<tool_call>" in text and not calls:
        err = True
    plain = _CALL.sub("", text).replace("<tool_call>", "").strip() or None
    return calls, plain, err


def canon(calls: list[dict]) -> str:
    return json.dumps([[c["name"], c["args"]] for c in calls], sort_keys=True, ensure_ascii=False)


def sha(obj) -> str:
    if not isinstance(obj, (bytes, str)):
        obj = json.dumps(obj, sort_keys=True, ensure_ascii=False)
    if isinstance(obj, str):
        obj = obj.encode()
    return hashlib.sha256(obj).hexdigest()
