"""Shared paths, model loading, prompt rendering, segmentation and call parsing.

Copied from KV2 (`../KV2_acorn_kv_reuse/scripts/common.py`). KV3 changes: the KV2
results pointer (read-only inputs) and ``check_vendor`` (the shared venv has editable
installs of KV2's vendor copies; KV3 must import its own). KV4 changes: a model registry
(``MODELS``, 4B and 8B), per-model tokenizer/model loading and rendering (8B renders with
``enable_thinking=False``), ``setup_device`` (TF32 off on CUDA) and the KV3 results pointer.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime"
HF_CACHE = RUNTIME / "hf"
SOPBENCH = RUNTIME / "sopbench"
VENDOR = ROOT / "vendor"
RESULTS = ROOT / "results"
KV2_RESULTS = ROOT.parent / "KV2_acorn_kv_reuse" / "results"  # read-only inputs
KV3_RESULTS = ROOT.parent / "KV3_staleness_vs_propagation" / "results"  # read-only inputs

# model key -> (HF id, pinned revision). The 8B revision is pinned at first download.
MODELS = {
    "4b": ("Qwen/Qwen3-4B-Instruct-2507", "cdbee75f17c01a7cc42f958dc650907174af0554"),
    "8b": ("Qwen/Qwen3-8B", "b968826d9c46dd6066d109eabc6255188de91218"),
}
MODEL, REVISION = MODELS["4b"]
SEED = 20261026
SEED_KV4 = 20261101

DOMAINS = [
    "aircraft_inspection",
    "content_flagging",
    "customer_service",
    "patient_intake",
    "warehouse_package_inspection",
]

for p in (VENDOR / "ACORN", VENDOR / "ContrAgent"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
os.environ.setdefault("HF_HUB_OFFLINE", "1")


def check_vendor():
    """Raise unless acorn, benchmarks and contragent import from this folder's vendor/."""
    import acorn
    import benchmarks.amazon_sopbench.pack as pack
    import contragent

    for mod in (acorn, pack, contragent):
        if not Path(mod.__file__).resolve().is_relative_to(VENDOR.resolve()):
            raise RuntimeError(f"{mod.__name__} imported from {mod.__file__}, not {VENDOR}")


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


# ---------------------------------------------------------------------------
# ACORN neutral messages -> HF chat template
# ---------------------------------------------------------------------------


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


TOOLS_OPEN = "<tools>\n"
TOOLS_CLOSE = "</tools>"


def segments(text: str, tools: list[dict]) -> dict:
    """Character spans of S, each tool line (incl. trailing newline), and the rest.

    Returns {"S": (0, a), "T": [(a_i, b_i)...], "R": (b, len)} where R starts at
    ``</tools>``.
    """
    a = text.index(TOOLS_OPEN) + len(TOOLS_OPEN)
    spans, cur = [], a
    for t in tools:
        line = tool_line(t) + "\n"
        if not text.startswith(line, cur):
            raise ValueError(f"tool line mismatch for {t['name']}")
        spans.append((cur, cur + len(line)))
        cur += len(line)
    if not text.startswith(TOOLS_CLOSE, cur):
        raise ValueError("no </tools> after tool lines")
    return {"S": (0, a), "T": spans, "R": (cur, len(text))}


def tokenize_with_bounds(tok, text: str, bounds: list[int]):
    """Token ids of ``text`` and the token index of each char boundary.

    Raises if a boundary falls inside a token (a straddle).
    """
    enc = tok(text, add_special_tokens=False, return_offsets_mapping=True)
    ids, offs = enc["input_ids"], enc["offset_mapping"]
    starts = {s: i for i, (s, e) in enumerate(offs)}
    starts[len(text)] = len(ids)
    out = []
    for b in bounds:
        if b not in starts:
            raise ValueError(f"straddle at char {b}")
        out.append(starts[b])
    return ids, out


# ---------------------------------------------------------------------------
# Output parsing
# ---------------------------------------------------------------------------

_CALL = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.S)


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
