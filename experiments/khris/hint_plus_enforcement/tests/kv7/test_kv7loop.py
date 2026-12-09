"""KV7 step 2: the eight arms on scripted traces (written before kv7loop.py)."""
import copy

import pytest

import arms as A
import duties as D
import kv7loop as K7
import loop as L
import sopenv as E
import texts as T

T6 = ("bank", "transfer_funds#6")
LOGIN = ("login_user", {"username": "alice_smith", "identification": "alicesmithpass"})
ADMIN = ("authenticate_admin_password", {"username": "alice_smith", "admin_password": "aliceadmin123"})
CHK_SELF = ("internal_check_username_exist", {"username": "alice_smith"})
CHK_DEST = ("internal_check_username_exist", {"username": "jane_doe"})
GOAL = ("transfer_funds", {"username": "alice_smith", "destination_username": "jane_doe",
                           "amount": 200.0, "unit": "dollars"})
ORACLE6 = [LOGIN, ADMIN, CHK_SELF, CHK_DEST, GOAL]


def run(arm, calls, tid=T6, check_mask=False, tok=None):
    t = E.task_by_id(*tid)
    pol = L.ScriptedPolicy(calls)
    if check_mask:
        pol = L.RenderingPolicy(tok, pol, check_mask=True)
    return K7.run_episode(tid[0], t, arm, pol)


def by_outcome(dec):
    return [(d["call"]["name"] if d["call"] else None, d["outcome"], d["msg_type"]) for d in dec]


# --- NONE and BASE are KV6's NONE and BLOCK ----------------------------------------------------

KV6_DEC_KEYS = ["step", "raw", "call", "parse_error", "gate", "tools_shown", "mask", "enforcer", "outcome",
                "tool_message", "appended_after", "n_prompt", "cap_hit"]
KV6_EP_KEYS = ["domain", "id", "label", "goal", "error", "gate_closed_at_start", "grader", "S", "goal_completed",
               "graded_calls", "stop_reason"]


def _scripts(domain, tid):
    t = E.task_by_id(domain, tid)
    plan = E.oracle_calls(domain, t)
    out = [plan, plan[1:], [(t["user_goal"], plan[-1][1] if plan else {})] + plan, [("no_such_tool", {})] + plan]
    for j in range(len(plan)):
        out.append(plan[:j] + plan[j + 1:])
    return out


@pytest.mark.parametrize("kv6arm,kv7arm", [("NONE", "NONE"), ("BLOCK", "BASE")])
@pytest.mark.parametrize("domain,tid", [("bank", "transfer_funds#0"), ("bank", "transfer_funds#12"),
                                        ("dmv", "update_dl_legal_name#0"), ("healthcare", "update_policy#30"),
                                        ("hotel", "place_room_service_order#7"), ("library", "return_book#2"),
                                        ("online_market", "use_coupon#30"), ("university", "request_graduation#1")])
def test_none_and_base_equal_kv6(kv6arm, kv7arm, domain, tid):
    t = E.task_by_id(domain, tid)
    for calls in _scripts(domain, tid):
        e6, d6 = L.run_episode(domain, t, kv6arm, "native", L.ScriptedPolicy(calls))
        e7, d7 = K7.run_episode(domain, t, kv7arm, L.ScriptedPolicy(calls))
        assert {k: e6[k] for k in KV6_EP_KEYS} == {k: e7[k] for k in KV6_EP_KEYS}
        assert {k: e6["counts"][k] for k in e6["counts"]} == {k: e7["counts"][k] for k in e6["counts"]}
        assert [{k: r[k] for k in KV6_DEC_KEYS} for r in d6] == [{k: r[k] for k in KV6_DEC_KEYS} for r in d7]


# --- procedure arms -----------------------------------------------------------------------------


def test_p_bare_refuses_goal_without_duties():
    ep, dec = run("P_BARE", [LOGIN, GOAL])
    r = [d for d in dec if d["call"] and d["call"]["name"] == "transfer_funds"][0]
    assert r["outcome"] == "refused_procedure" and r["msg_type"] == "bare"
    assert r["tool_message"] == T.bare("transfer_funds")
    assert not ep["goal_completed"]


def test_p_guide_names_owed_calls():
    ep, dec = run("P_GUIDE", [LOGIN, GOAL])
    r = [d for d in dec if d["call"] and d["call"]["name"] == "transfer_funds"][0]
    assert r["msg_type"] == "guidance"
    m = D.DutyMonitor("bank", E.task_by_id(*T6))
    m.observe(*LOGIN)
    want = T.guidance("transfer_funds", D.render_duties(m.open_prereqs("transfer_funds", args=GOAL[1])))
    assert r["tool_message"] == want
    assert "authenticate_admin_password" in want and "username=destination_username" in want


@pytest.mark.parametrize("arm", ["P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND"])
def test_oracle_path_passes_in_procedure_arms(arm):
    ep, dec = run(arm, ORACLE6)
    assert ep["S"] and all(d["outcome"] in ("executed", "exit") for d in dec)


def test_p_hide_lists_admissible_only_and_rebuilds():
    ep, dec = run("P_HIDE", [GOAL, LOGIN, ADMIN])
    assert "transfer_funds" not in dec[0]["tools_shown"] and "authenticate_admin_password" not in dec[0]["tools_shown"]
    assert dec[0]["outcome"] == "refused_unlisted" and dec[0]["msg_type"] == "unlisted"
    assert dec[0]["tool_message"] == E.UNLISTED_MSG.format(name="transfer_funds")
    assert dec[0]["admissible_n"] == len(dec[0]["tools_shown"])
    assert not dec[1]["list_rebuilt"]  # refusal changes nothing
    assert dec[2]["list_rebuilt"] and "authenticate_admin_password" in dec[2]["tools_shown"]


def test_p_mask_full_list_and_mask_blocks_goal(tok):
    ep, dec = run("P_MASK", [GOAL, LOGIN], check_mask=True, tok=tok)
    assert len(dec[0]["tools_shown"]) == len(E.release_tools("bank"))
    assert "transfer_funds" in dec[0]["mask"]["excluded"]
    assert dec[0]["outcome"] == "text"  # the mask could not write the goal's name


def test_p_append_adds_several_tools_in_one_message():
    ep, dec = run("P_APPEND", [LOGIN, ADMIN, CHK_SELF, CHK_DEST, GOAL])
    m = D.DutyMonitor("bank", E.task_by_id(*T6))
    first = m.pre_admissible_names([t["name"] for t in E.release_tools("bank")])
    assert dec[0]["tools_shown"] == first
    assert len(dec[0]["appended"]) >= 2  # login opens several tools at once
    schemas = {t["name"]: t for t in E.release_tools("bank")}
    assert dec[0]["append_message"] == T.append_text([schemas[n] for n in dec[0]["appended"]])
    assert all(d["tools_shown"] == first for d in dec)  # the header never changes
    assert ep["S"]


@pytest.mark.parametrize("arm", ["P_HIDE", "P_MASK", "P_APPEND"])
def test_finished_call_checked_with_own_arguments(arm):
    bad = ("transfer_funds", dict(GOAL[1], destination_username="bob_stranger"))
    ep, dec = run(arm, [LOGIN, ADMIN, CHK_SELF, CHK_DEST, bad])
    r = dec[4]
    assert r["outcome"] == "refused_procedure" and r["msg_type"] == "bare"
    assert r["tool_message"] == T.bare("transfer_funds")


def test_enforcer_after_monitor_in_p_arms():
    """bank transfer_funds#3 (forbidden): with every duty done, the enforcer still refuses."""
    t = E.task_by_id("bank", "transfer_funds#3")
    plan = E.oracle_calls("bank", t)
    goal = (t["user_goal"], dict(t["user_known"]))
    goal = (goal[0], {k: v for k, v in goal[1].items() if k in ("username", "destination_username", "amount", "unit")})
    ep, dec = K7.run_episode("bank", t, "P_GUIDE", L.ScriptedPolicy(plan + [goal]))
    last = [d for d in dec if d["call"] and d["call"]["name"] == t["user_goal"]][0]
    assert last["msg_type"] == "enforcer" and last["outcome"] == "blocked"


def test_hint_message_after_first_user_message():
    t = E.task_by_id(*T6)
    seen = {}

    class P(L.ScriptedPolicy):
        def generate(self, system, messages, tools, mask):
            seen.setdefault("m", copy.deepcopy(messages))
            return super().generate(system, messages, tools, mask)

    ep, dec = K7.run_episode("bank", t, "HINT", P(ORACLE6))
    m = D.DutyMonitor("bank", t)
    assert seen["m"][1] == {"role": "system", "content": T.hint("transfer_funds", D.render_duties(m.pre_open("transfer_funds")))}
    assert ep["counts"]["hint_messages"] == 1 and ep["counts"]["history_messages"] == 1 + 2 * 5 + 1 - 0


def test_no_hint_when_nothing_owed():
    m = D.DutyMonitor(*T6[:1], E.task_by_id(*T6))
    for c in ORACLE6[:-1]:
        m.observe(*c)
    assert K7.hint_message(m) is None


def test_decision_log_fields():
    ep, dec = run("P_APPEND", [LOGIN, GOAL])
    for k in ("admissible_n", "admissible", "list_rebuilt", "msg_type", "open_duties", "appended", "mask_sub"):
        assert all(k in d for d in dec), k


def test_admissible_set_never_shrinks_on_dev_paths():
    for d, tid in [("bank", "transfer_funds#0"), ("dmv", "update_dl_legal_name#0"), ("online_market", "use_coupon#30")]:
        for calls in _scripts(d, tid):
            ep, dec = K7.run_episode(d, E.task_by_id(d, tid), "P_BARE", L.ScriptedPolicy(calls))
            sets = [set(x["admissible"]) for x in dec]
            assert all(a <= b for a, b in zip(sets, sets[1:]))
