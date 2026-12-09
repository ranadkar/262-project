"""KV4 changes to common.py: model registry, per-model rendering, vendor guard."""

import importlib.util
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from common import MODELS, check_vendor, load_tokenizer, render  # noqa: E402

KV2_COMMON = Path(__file__).resolve().parents[2] / "KV2_acorn_kv_reuse" / "scripts" / "common.py"

SYS = "You are a careful agent."
TOOLS = [
    {"name": "alpha", "description": "first", "parameters": {"type": "object", "properties": {"x": {"type": "string"}}}},
    {"name": "beta", "description": "second", "parameters": {"type": "object", "properties": {}}},
]
M1 = [
    {"role": "user", "content": "Process item A-1."},
    {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "name": "alpha", "args": {"x": "A-1"}}]},
    {"role": "tool", "tool_call_id": "c1", "name": "alpha", "content": '{"ok": true}'},
]


def kv2_render(tok, system, messages, tools):
    # KV2's common.py prepends KV2's vendor dirs to sys.path on import; undo that so the
    # rest of the session keeps importing KV4's vendor copies.
    saved = list(sys.path)
    try:
        spec = importlib.util.spec_from_file_location("kv2_common_ro", KV2_COMMON)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.path[:] = saved
    return mod.render(tok, system, messages, tools)


@pytest.fixture(scope="module")
def tok():
    return load_tokenizer()


def test_models_registry():
    assert MODELS["4b"] == ("Qwen/Qwen3-4B-Instruct-2507", "cdbee75f17c01a7cc42f958dc650907174af0554")
    assert MODELS["8b"][0] == "Qwen/Qwen3-8B"


@pytest.mark.skipif(not KV2_COMMON.exists(), reason="KV2 folder only exists on the Mac")
def test_render_4b_unchanged(tok):
    assert render(tok, SYS, M1, TOOLS, model="4b") == kv2_render(tok, SYS, M1, TOOLS)


def test_vendor_is_local():
    check_vendor()


def _capture_load(monkeypatch, device):
    """Call load_model with from_pretrained stubbed; return the kwargs it was given."""
    import transformers

    import common

    seen = {}

    class Dummy:
        def to(self, dev):
            seen["to"] = dev
            return self

        def eval(self):
            return self

    def fake(mid, **kw):
        seen.update(kw)
        return Dummy()

    monkeypatch.setattr(transformers.AutoModelForCausalLM, "from_pretrained", fake)
    monkeypatch.setattr(common, "setup_device", lambda d: None)
    common.load_model("8b", device=device)
    return seen


def test_load_model_cuda_loads_straight_to_gpu(monkeypatch):
    # 8B fp32 (~32 GB) staged in host RAM was OOM-killed on the 32 GiB g6e.xlarge (2026-11-03)
    seen = _capture_load(monkeypatch, "cuda")
    assert seen.get("device_map") == "cuda"


def test_load_model_mps_path_unchanged(monkeypatch):
    seen = _capture_load(monkeypatch, "mps")
    assert "device_map" not in seen and seen["to"] == "mps"
