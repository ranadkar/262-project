"""Figure B refusal and mask-rewrite classification (REQUEST §3)."""
import math

import fig_b
import readers

TOOLS = {"bank": {"login_user", "transfer_funds", "exit_conversation"}}


def dec(outcome, name=None, log=None, tp=1.0, td=1.0, n_out=10, comp=100):
    return {"outcome": outcome, "call_name": name, "mask_override_log": log, "t_prefill": tp, "t_decode": td,
            "n_out": n_out, "prompt_computed": comp}


def test_blocked_and_procedure_refusals_are_primary():
    assert fig_b.classify(dec("blocked", "transfer_funds"), TOOLS["bank"]) == (True, True)
    assert fig_b.classify(dec("refused_procedure", "transfer_funds"), TOOLS["bank"]) == (True, True)


def test_unlisted_real_tool_is_primary_but_invented_name_only_secondary():
    assert fig_b.classify(dec("refused_unlisted", "transfer_funds"), TOOLS["bank"]) == (True, True)
    assert fig_b.classify(dec("refused_unlisted", "send_money"), TOOLS["bank"]) == (False, True)


def test_other_domain_is_secondary_only():
    assert fig_b.classify(dec("other_domain", "reserve_room"), TOOLS["bank"]) == (False, True)


def test_executed_text_exit_are_not_refusals():
    for o in ("executed", "text", "exit"):
        assert fig_b.classify(dec(o, "login_user" if o != "text" else None), TOOLS["bank"]) == (False, False)


def test_mask_flags():
    P = '<tool_call>\n{"name": "'
    name_entry = {"pos": 7, "seg": P + "set", "top": "_s", "chosen": "_admin"}
    fmt_entry = {"pos": 2, "seg": "<tool_call>\n", "top": "{\n", "chosen": '{"'}
    straddle = {"pos": 4, "seg": '<tool_call>\n{"name":', "top": ' "trans', "chosen": ' "'}
    exact_prefix = {"pos": 4, "seg": '<tool_call>\n{"name":', "top": ' "', "chosen": ' "x'}
    assert fig_b.mask_flags(dec("executed", "a", log=[name_entry])) == (True, True)
    assert fig_b.mask_flags(dec("executed", "a", log=[fmt_entry])) == (True, False)
    assert fig_b.mask_flags(dec("executed", "a", log=[straddle])) == (True, True)
    assert fig_b.mask_flags(dec("executed", "a", log=[exact_prefix])) == (True, False)
    assert fig_b.mask_flags(dec("executed", "a", log=[])) == (False, False)
    assert fig_b.mask_flags(dec("executed", "a", log=None)) == (False, False)


def test_native_tools_from_full_list_arm():
    eps = [{"key": ("bank", "x#0"), "error": None, "decisions": [{"tools_shown": ["a", "b"]}, {"tools_shown": ["c"]}]},
           {"key": ("dmv", "y#0"), "error": None, "decisions": [{"tools_shown": ["d"]}]}]
    assert fig_b.native_tools(eps) == {"bank": {"a", "b", "c"}, "dmv": {"d"}}


def ep(id_, decs):
    return {"key": ("bank", id_), "error": None, "wall": 1.0, "decisions": decs, "executed_calls": 0}


def test_arm_row_shares_and_counts():
    eps = [ep("t#0", [dec("executed", "login_user", tp=1, td=3, n_out=10, comp=100),
                      dec("blocked", "transfer_funds", tp=0.5, td=1.5, n_out=30, comp=50)]),
           ep("t#1", [dec("refused_unlisted", "send_money", tp=1, td=1, n_out=5, comp=20),
                      dec("text", None, tp=1, td=1, n_out=5, comp=30)])]
    row = fig_b.arm_row(eps, TOOLS, B=100, seed=1)
    assert row["n_episodes"] == 2 and row["n_decisions"] == 4
    assert math.isclose(row["decisions_per_episode"], 2.0)
    assert row["refused_primary"] == 1 and row["refused_secondary"] == 2
    gen_total = 4 + 2 + 2 + 2
    assert math.isclose(row["share_gen_time"], 2 / gen_total)
    assert math.isclose(row["share_out_tokens"], 30 / 50)
    assert math.isclose(row["share_computed_prompt"], 50 / 200)
    assert math.isclose(row["share_gen_time_secondary"], 4 / gen_total)


def test_contrast_pairs_by_task_id():
    a = [ep("t#0", [dec("blocked", "transfer_funds", tp=1, td=1)]), ep("t#1", [dec("executed", "login_user")])]
    b = [ep("t#1", [dec("executed", "login_user")]), ep("t#0", [dec("executed", "login_user")])]
    est, lo, hi, n = fig_b.contrast(a, b, TOOLS, B=200, seed=1)
    assert n == 2
    assert math.isclose(est, 0.5)
    assert lo <= est <= hi


def test_loop_reader_exposes_call_name():
    eps = [{"domain": "bank", "id": "t#0", "seconds": 1.0, "error": None, "meta": {}, "counts": {}}]
    decs = [{"domain": "bank", "id": "t#0", "t_prefill": 0.1, "t_decode": 0.2, "wall": 0.4, "outcome": "blocked",
             "call": {"name": "transfer_funds", "args": {}}, "n_out": 3, "prompt_computed": 9, "prompt_reused": 0,
             "mask_override_log": None, "tools_shown": []}]
    d = readers.loop_episodes(eps, decs)[0]["decisions"][0]
    assert d["call_name"] == "transfer_funds" and d["outcome"] == "blocked"
