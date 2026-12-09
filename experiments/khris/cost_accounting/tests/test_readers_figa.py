"""Readers and Figure A on hand-made records (REQUEST §2)."""
import math

import fig_a
import readers


def kv4_rec(key, wall, decs, blocked=0, unknown=0, symbolic=0, error=None):
    r = {"domain": "d", "key": key, "cell": "4b_X_native_na_cuda", "prefix_reuse": True,
         "machine": {"device": "cuda", "gpu": "NVIDIA L40S", "host": "h"},
         "blocked": blocked, "blocked_reasons": {"unknown": unknown, "stage": 0, "contract": blocked},
         "symbolic_steps": symbolic, "wall_s": wall, "decisions": decs}
    if error:
        r["error"] = error
    return r


def kv4_dec(tp, td, ncalls, n_out=10, text="x", overridden=()):
    return {"t_prefill": tp, "t_decode": td, "calls": [{"name": "a", "args": {}}] * ncalls,
            "n_out": n_out, "text": text, "overridden": list(overridden)}


def test_kv4_episode_counts_executed_calls():
    rec = kv4_rec("k1", 10.0, [kv4_dec(1.0, 6.0, 3), kv4_dec(0.5, 2.0, 1)], blocked=1, unknown=1, symbolic=2)
    ep = readers.kv4_episode(rec)
    assert ep["written_calls"] == 4
    # 4 written - 1 blocked - 1 unknown + 2 fast-forward steps
    assert ep["executed_calls"] == 4
    assert ep["wall"] == 10.0
    assert len(ep["decisions"]) == 2
    assert ep["error"] is None


def test_kv4_episode_keeps_error_flag():
    ep = readers.kv4_episode(kv4_rec("k2", 1.0, [], error="boom"))
    assert ep["error"] == "boom"


def loop_ep(id_, seconds, error=None):
    return {"domain": "bank", "id": id_, "arm": "BLOCK", "catalog": "native", "seconds": seconds,
            "error": error, "meta": {"machine": {"device": "cuda", "host": "h"}, "gpu": "NVIDIA L40S",
                                     "prefix_reuse": True, "dtype": "float32"}, "counts": {}}


def loop_dec(id_, tp, td, wall, outcome, name=None, n_out=5, comp=100, reused=0, log=None):
    return {"domain": "bank", "id": id_, "t_prefill": tp, "t_decode": td, "wall": wall, "outcome": outcome,
            "call": None if name is None else {"name": name, "args": {}}, "n_out": n_out,
            "prompt_computed": comp, "prompt_reused": reused, "mask_override_log": log,
            "tools_shown": ["a", "b"]}


def test_loop_episode_joins_decisions_by_id():
    eps = [loop_ep("t#0", 10.0), loop_ep("t#1", 4.0)]
    decs = [loop_dec("t#0", 1.0, 5.0, 6.5, "executed", "a"), loop_dec("t#0", 0.5, 1.0, 1.6, "blocked", "b"),
            loop_dec("t#1", 0.2, 2.0, 2.3, "text")]
    out = readers.loop_episodes(eps, decs)
    assert [e["key"] for e in out] == [("bank", "t#0"), ("bank", "t#1")]
    assert out[0]["executed_calls"] == 1
    assert len(out[0]["decisions"]) == 2 and len(out[1]["decisions"]) == 1
    assert out[1]["executed_calls"] == 0


def test_fig_a_sums_shares_and_residual_split():
    eps = [loop_ep("t#0", 10.0), loop_ep("t#1", 4.0)]
    decs = [loop_dec("t#0", 1.0, 5.0, 6.5, "executed", "a"), loop_dec("t#0", 0.5, 1.0, 1.6, "blocked", "b"),
            loop_dec("t#1", 0.2, 2.0, 2.3, "text")]
    cell = {"exp": "KV6", "cell": "c", "episodes": readers.loop_episodes(eps, decs)}
    row = fig_a.cell_row(cell, B=200, seed=1)
    W, P, D = 14.0, 1.7, 8.0
    assert row["n_episodes"] == 2 and row["n_decisions"] == 3 and row["n_exec_calls"] == 1
    assert math.isclose(row["decode_share"], D / W)
    assert math.isclose(row["prefill_share"], P / W)
    assert math.isclose(row["residual_share"], (W - P - D) / W)
    assert math.isclose(row["prefill_s_per_dec"], P / 3)
    assert math.isclose(row["decode_s_per_dec"], D / 3)
    assert math.isclose(row["residual_ms_per_dec"], 1000 * (W - P - D) / 3)
    assert math.isclose(row["residual_ms_per_exec_call"], 1000 * (W - P - D) / 1)
    gen_wall = 6.5 + 1.6 + 2.3
    assert math.isclose(row["r_gen_share"], (gen_wall - P - D) / W)
    assert math.isclose(row["r_loop_share"], (W - gen_wall) / W)
    assert row["decode_share_lo"] <= row["decode_share"] <= row["decode_share_hi"]


def test_fig_a_drops_errored_episodes():
    eps = [loop_ep("t#0", 10.0), loop_ep("t#1", 4.0, error="X")]
    decs = [loop_dec("t#0", 1.0, 5.0, 6.5, "executed", "a"), loop_dec("t#1", 0.2, 2.0, 2.3, "text")]
    cell = {"exp": "KV6", "cell": "c", "episodes": readers.loop_episodes(eps, decs)}
    row = fig_a.cell_row(cell, B=50, seed=1)
    assert row["n_episodes"] == 1 and row["n_errored"] == 1
    assert math.isclose(row["decode_share"], 0.5)


def test_fig_a_kv4_has_no_split():
    recs = [kv4_rec("k1", 10.0, [kv4_dec(1.0, 6.0, 2)]), kv4_rec("k2", 5.0, [kv4_dec(0.5, 3.0, 1)])]
    cell = {"exp": "KV4", "cell": "c", "episodes": [readers.kv4_episode(r) for r in recs]}
    row = fig_a.cell_row(cell, B=50, seed=1)
    assert math.isclose(row["residual_ms_per_exec_call"], 1000 * (15 - 1.5 - 9) / 3)
    assert math.isclose(row["residual_ms_per_written_call"], 1000 * (15 - 1.5 - 9) / 3)
    assert row["r_gen_share"] is None and row["r_loop_share"] is None


def test_read_cell_files_from_fixtures():
    from conftest import FIX

    c4 = readers.read_kv4_cell(FIX / "kv4_cell.jsonl")
    assert c4["exp"] == "KV4" and c4["cell"] == "kv4_cell"
    assert c4["meta"]["device"] == "cuda" and c4["meta"]["prefix_reuse"] is True
    assert [e["executed_calls"] for e in c4["episodes"]] == [2, 1]
    assert c4["episodes"][0]["decisions"][0]["overridden"] == [[2, "{\n"]]
    cl = readers.read_loop_cell(FIX / "loop_cell.episodes.jsonl", FIX / "loop_cell.decisions.jsonl.gz", exp="KV6")
    assert cl["cell"] == "loop_cell" and cl["meta"]["gpu"] == "NVIDIA L40S"  # meta logged as a Python repr
    assert cl["episodes"][0]["decisions"][0]["call_name"] == "transfer_funds"
    assert cl["episodes"][0]["wall"] == 5.0
