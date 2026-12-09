"""KV4 adapter conditions and cell runner (PLAN Task 4). ACORN behaviour is tested with
scripted stub models (no LLM); the decode mask with a tiny random Qwen3 on CPU."""

import json
import sys
from pathlib import Path

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from common import SOPBENCH, check_vendor, load_tokenizer, render  # noqa: E402
from distractors import build_inventory, far_pool, registry_tools  # noqa: E402

DOM = "aircraft_inspection"
DISTRACTOR = "RevokeAircraftClearance"


def pack_and_row(i=0):
    from benchmarks.amazon_sopbench.pack import load_pack

    pack = load_pack(SOPBENCH / f"{DOM}_sop")
    return pack, pack.rows[i]


class Scripted:
    """acorn Model stand-in: returns turns from ``script(n_call, tools)`` and records inputs."""

    def __init__(self, script):
        self.script = script
        self.calls = []  # (messages, tool names)
        self.full_tools = None
        self.log = []

    def generate(self, messages, tools, system=None):
        from acorn.models.base import ModelTurn, ToolCall

        self.calls.append((json.loads(json.dumps(messages, default=str)), [t["name"] for t in tools]))
        name, args = self.script(len(self.calls) - 1, tools)
        if name is None:
            return ModelTurn(text="done", tool_calls=[], usage={})
        return ModelTurn(text="", tool_calls=[ToolCall(name=name, args=args)], usage={})


@pytest.fixture(scope="module")
def tok():
    return load_tokenizer()


@pytest.fixture(scope="module")
def tiny(tok):
    from transformers import Qwen3Config, Qwen3ForCausalLM

    from engine import Engine

    torch.manual_seed(0)
    cfg = Qwen3Config(vocab_size=len(tok), hidden_size=64, intermediate_size=128, num_hidden_layers=2,
                      num_attention_heads=4, num_key_value_heads=2, head_dim=16, tie_word_embeddings=True)
    return Engine(Qwen3ForCausalLM(cfg).eval(), tok, q_chunk=64)


def test_vendor_is_local():
    check_vendor()


def test_conds_table():
    from closedloop import CONDS

    assert CONDS == {
        "STEP": ("step", False, "step"),
        "STEP_M": ("step", True, "step"),
        "FULLINV": ("full", False, "step"),
        "STABLE": ("full", True, "step"),
        "HINT": ("step", False, "hint"),
    }


def test_cell_id():
    from closedloop import cell_id

    assert cell_id("4b", "STABLE", 50, "far", "cuda") == "4b_STABLE_50_far_cuda"
    assert cell_id("4b", "STEP_M", "native", "na", "mps") == "4b_STEP_M_native_na_mps"


def test_prompt_tools_by_list_mode(tiny):
    from closedloop import KV4ACORN

    real = registry_tools(DOM)
    inv = build_inventory(real, far_pool(DOM, [t["name"] for t in real]), 25, DOM, "far")
    allowed = real[:1]
    full = KV4ACORN(tiny, "FULLINV", max_new=4)
    full.full_tools = inv
    step = KV4ACORN(tiny, "STEP", max_new=4)
    step.full_tools = inv
    assert full.prompt_tools(allowed) == inv
    assert step.prompt_tools(allowed) == allowed


def test_fullinv_renders_distractors(tok):
    real = registry_tools(DOM)
    inv = build_inventory(real, far_pool(DOM, [t["name"] for t in real]), 25, DOM, "far")
    text = render(tok, "sys", [{"role": "user", "content": "go"}], inv)
    assert all(t["name"] in text for t in inv)


def test_stable_mask_never_emits_distractor(tok):
    from closedloop import LoggingNameConstraint

    out = tok('<tool_call>\n{"name": "', add_special_tokens=False)["input_ids"]
    revoke, verify = tok("Revoke", add_special_tokens=False)["input_ids"][0], tok("Verify", add_special_tokens=False)["input_ids"][0]
    logits = torch.zeros(len(tok))
    logits[revoke], logits[verify] = 10.0, 5.0  # the model "wants" the distractor
    con = LoggingNameConstraint(tok, ["VerifyAircraftClearance"])
    choice = con(out, logits)
    assert choice == verify
    assert con.overridden == [(len(out), tok.decode([revoke]))]
    assert con.masked_steps == 1
    con2 = LoggingNameConstraint(tok, ["VerifyAircraftClearance"])
    logits[verify] = 20.0
    assert con2(out, logits) == verify and con2.overridden == []


def test_distractor_call_is_blocked():
    from collect import run_episode

    pack, row = pack_and_row()
    stub = Scripted(lambda n, tools: (DISTRACTOR, {"aircraft_id": "x"}) if n == 0 else (None, None))
    rec = run_episode(DOM, pack, row, stub)
    # ACORN's own blocked_proposals does not count unknown-tool calls (loop.py:363); KV4
    # counts them from the trace.
    assert rec["unknown_called"] == [DISTRACTOR]
    assert rec["blocked_reasons"]["unknown"] == 1
    second_msgs = stub.calls[1][0]
    assert any(m["role"] == "tool" and "unknown tool" in str(m.get("content")) for m in second_msgs)


def test_distractor_loop_ends():
    from collect import run_episode

    pack, row = pack_and_row()
    stub = Scripted(lambda n, tools: (DISTRACTOR, {}))
    rec = run_episode(DOM, pack, row, stub)
    assert rec["ok"] is False
    assert rec["status"] in ("max_steps", "dead_end", "StepKind.DEAD_END") or "max_steps" in rec["status"]
    assert rec["model_calls"] == rec["blocked_reasons"]["unknown"] == len(rec["unknown_called"]) >= 2


def test_inventory_injection_checks_real_order():
    from collect import run_episode

    pack, row = pack_and_row()
    real = registry_tools(DOM)
    stub = Scripted(lambda n, tools: (None, None))
    with pytest.raises(ValueError):
        run_episode(DOM, pack, row, stub, inventory=list(reversed(real)))
    inv = build_inventory(real, far_pool(DOM, [t["name"] for t in real]), 25, DOM, "far")
    run_episode(DOM, pack, row, stub, inventory=inv)
    assert stub.full_tools == inv


def test_hint_exposes_stage_and_nudges():
    from collect import run_episode

    pack, row = pack_and_row()
    stub = Scripted(lambda n, tools: (None, None))
    run_episode(DOM, pack, row, stub, mask_granularity="hint")
    msgs, exposed = stub.calls[0]
    nudges = [m for m in msgs if "[ACORN] Currently permitted tools:" in str(m.get("content"))]
    assert nudges, "hint mode should append the permitted-tools message"
    permitted = str(nudges[-1]["content"]).split(":", 1)[1].strip(" .").split(", ")
    assert set(permitted) < set(exposed)


def _fake_cell(tmp_path, script_for, rows=3):
    from closedloop import run_cell

    out = tmp_path / "cell.jsonl"

    def make_adapter():
        return Scripted(script_for)

    return out, (lambda: run_cell(out, [DOM], rows, make_adapter, inventory_for=None, mask_granularity="step", meta={"cell": "t"}))


def test_resume_skips_done(tmp_path):
    out, run = _fake_cell(tmp_path, lambda n, tools: (None, None), rows=3)
    pack, _ = pack_and_row()
    keys = [str(r[pack.key_field]) for r in pack.rows[:3]]
    out.write_text("".join(json.dumps({"domain": DOM, "key": k, "ok": True}) + "\n" for k in keys[:2]))
    assert run() == 0
    recs = [json.loads(line) for line in out.read_text().splitlines()]
    assert [r["key"] for r in recs] == keys
    assert recs[-1]["cell"] == "t"


def test_oom_stops_cell(tmp_path):
    def script(n, tools):
        raise torch.cuda.OutOfMemoryError("CUDA out of memory")

    out, run = _fake_cell(tmp_path, script, rows=3)
    assert run() == 3
    recs = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(recs) == 1 and recs[0]["ok"] is False and "OutOfMemory" in recs[0]["error"]


def test_native_stable_prompt_equals_kv2(tok):
    real = registry_tools(DOM)
    inv = build_inventory(real, far_pool(DOM, [t["name"] for t in real]), len(real), DOM, "far")
    msgs = [{"role": "user", "content": "go"}]
    assert tok(render(tok, "s", msgs, inv))["input_ids"] == tok(render(tok, "s", msgs, real))["input_ids"]


@pytest.mark.parametrize("reuse", [False, True])
def test_kv4acorn_end_to_end_tiny(tiny, reuse):
    from closedloop import KV4ACORN
    from collect import run_episode

    pack, row = pack_and_row()
    real = registry_tools(DOM)
    inv = build_inventory(real, far_pool(DOM, [t["name"] for t in real]), 25, DOM, "far")
    ad = KV4ACORN(tiny, "STABLE", prefix_reuse=reuse, max_new=6)
    rec = run_episode(DOM, pack, row, ad, inventory=inv)
    assert ad.log and all(d["n_shown"] == 25 and d["cond"] == "STABLE" for d in ad.log)
    assert len(ad.prompt_log) == len(ad.log) and ad.prompt_log[0]["ids"]
    assert all(d["computed"] == d["n_prompt"] - d["lcp"] for d in ad.log)
    assert "blocked_reasons" in rec
