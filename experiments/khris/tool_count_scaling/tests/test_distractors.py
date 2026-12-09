"""Far-arm distractor pool and inventory construction (REQUEST §3.3)."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from common import DOMAINS, SOPBENCH, load_tokenizer, render  # noqa: E402
from distractors import build_inventory, far_pool, from_bfcl, from_sop_toolspec, norm, real_positions  # noqa: E402


def tool(name):
    return {"name": name, "description": f"does {name}", "parameters": {"type": "object", "properties": {}}}


REAL = [tool(f"Real{i}") for i in range(6)]
POOL = [tool(f"pool_{i}") for i in range(300)]


def real_names(domain):
    specs = json.load(open(SOPBENCH / f"{domain}_sop" / "toolspecs.json"))
    return [from_sop_toolspec(s)["name"] for s in specs]


def names(tools):
    return [t["name"] for t in tools]


def test_native_is_identity():
    assert build_inventory(REAL, POOL, len(REAL), "d", "far") == REAL


def test_sizes_and_nesting():
    i25 = build_inventory(REAL, POOL, 25, "d", "far")
    i50 = build_inventory(REAL, POOL, 50, "d", "far")
    i200 = build_inventory(REAL, POOL, 200, "d", "far")
    assert (len(i25), len(i50), len(i200)) == (25, 50, 200)
    assert [n for n in names(i50) if n in names(i25)] == names(i25)
    assert [n for n in names(i200) if n in names(i50)] == names(i50)


def test_real_keep_registry_order():
    inv = build_inventory(REAL, POOL, 50, "d", "far")
    assert [n for n in names(inv) if n in names(REAL)] == names(REAL)


def test_real_tools_spread_out():
    pos = real_positions(build_inventory(REAL, POOL, 200, "d", "far"), REAL)
    assert len(pos) == len(REAL) and pos == sorted(pos) and pos[-1] - pos[0] > 50


def test_deterministic_and_domain_seeded():
    assert build_inventory(REAL, POOL, 50, "d", "far") == build_inventory(REAL, POOL, 50, "d", "far")
    assert build_inventory(REAL, POOL, 50, "d", "far") != build_inventory(REAL, POOL, 50, "e", "far")


def test_too_large_raises():
    with pytest.raises(ValueError):
        build_inventory(REAL, POOL[:3], 50, "d", "far")


def test_n_below_native_raises():
    with pytest.raises(ValueError):
        build_inventory(REAL, POOL, 3, "d", "far")


def test_no_normalized_collision():
    pool = far_pool("aircraft_inspection", ["VerifyAircraftClearance"])
    assert all(norm(t["name"]) != "verifyaircraftclearance" for t in pool)
    assert len({norm(t["name"]) for t in pool}) == len(pool)


def test_own_domain_tools_excluded():
    pool = far_pool("aircraft_inspection", real_names("aircraft_inspection"))
    own = {norm(n) for n in real_names("aircraft_inspection")}
    assert not own & {norm(t["name"]) for t in pool}


def test_bfcl_dict_becomes_object():
    t = from_bfcl(
        {
            "name": "f",
            "description": "x",
            "parameters": {"type": "dict", "properties": {"a": {"type": "dict", "properties": {}}}},
            "response": {},
        }
    )
    assert t["parameters"]["type"] == "object"
    assert t["parameters"]["properties"]["a"]["type"] == "object"
    assert "response" not in t


def test_sop_toolspec_conversion():
    t = from_sop_toolspec({"toolSpec": {"name": "n", "description": "d", "inputSchema": {"json": {"type": "object", "properties": {}}}}})
    assert t == {"name": "n", "description": "d", "parameters": {"type": "object", "properties": {}}}


def test_far_pool_reaches_200_for_every_domain():
    for d in DOMAINS:
        assert len(far_pool(d, real_names(d))) >= 200 - len(real_names(d))


def test_small_n_mixes_sources():
    real = [tool(n) for n in real_names("content_flagging")]
    pool = far_pool("content_flagging", real_names("content_flagging"))
    inv = build_inventory(real, pool, 50, "content_flagging", "far")
    assert {"sopbench", "bfcl"} <= {t.get("source") for t in inv if t not in real}


def test_renders():
    tok = load_tokenizer()
    pool = far_pool("content_flagging", real_names("content_flagging"))[:200]
    text = render(tok, "s", [{"role": "user", "content": "hi"}], pool)
    assert all(t["name"] in text for t in pool)


def test_registry_tools_include_submit():
    from distractors import registry_tools

    reg = registry_tools("aircraft_inspection")
    assert "submit_result" in names(reg)
    assert set(real_names("aircraft_inspection")) <= set(names(reg))
    assert all(set(t) >= {"name", "description", "parameters"} for t in reg)
