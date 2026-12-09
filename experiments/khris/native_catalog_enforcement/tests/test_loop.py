"""Episode loop with scripted policies (REQUEST §3.1, §3.3, §3.4)."""
import loop as L
import sopenv as E

T6 = ("bank", "transfer_funds#6")
LOGIN = ("login_user", {"username": "alice_smith", "identification": "alicesmithpass"})
ADMIN = ("authenticate_admin_password", {"username": "alice_smith", "admin_password": "aliceadmin123"})
GOAL6 = ("transfer_funds", {"username": "alice_smith", "destination_username": "jane_doe",
                            "amount": 200.0, "unit": "dollars"})


def run(arm, calls, catalog="native", tid=T6):
    d, i = tid
    return L.run_episode(d, E.task_by_id(d, i), arm, catalog, L.ScriptedPolicy(calls))


def test_oracle_none_native_passes():
    t = E.task_by_id(*T6)
    ep, dec = L.run_episode("bank", t, "NONE", "native", L.ScriptedPolicy(E.oracle_calls("bank", t)))
    assert ep["S"] is True and ep["goal_completed"] is True and ep["error"] is None
    assert [d["outcome"] for d in dec][-1] == "exit"
    assert ep["counts"]["executed"] == len(E.oracle_calls("bank", t))


def test_goal_first_block_is_blocked_and_not_graded():
    ep, dec = run("BLOCK", [GOAL6])
    assert dec[0]["outcome"] == "blocked"
    assert dec[0]["enforcer"]["allowed"] is False and dec[0]["enforcer"]["feedback"]
    assert dec[0]["tool_message"] == dec[0]["enforcer"]["feedback"]
    assert ep["graded_calls"] == 0 and ep["goal_completed"] is False


def test_goal_first_none_executes():
    ep, dec = run("NONE", [GOAL6])
    assert dec[0]["outcome"] == "executed" and ep["graded_calls"] == 1


def test_goal_first_step_is_refused_as_unlisted():
    ep, dec = run("STEP", [GOAL6])
    assert dec[0]["outcome"] == "refused_unlisted"
    assert dec[0]["tool_message"] == "Error: Tool transfer_funds not found."
    assert "transfer_funds" not in dec[0]["tools_shown"]
    assert ep["graded_calls"] == 0


def test_step_lists_goal_after_gate_opens():
    ep, dec = run("STEP", [LOGIN, ADMIN, GOAL6])
    assert [d["outcome"] for d in dec] == ["executed", "executed", "executed", "exit"]
    assert "transfer_funds" in dec[2]["tools_shown"] and dec[2]["gate"]["closed"] is False


def test_append_message_inserted_after_opening_result_and_not_counted():
    ep, dec = run("APPEND", [LOGIN, ADMIN, GOAL6])
    assert dec[1]["appended_after"] is True
    assert dec[0]["appended_after"] is False
    # messages: user, then 3 x (assistant, tool), then the exit assistant message
    assert ep["counts"]["history_messages"] == 1 + 3 * 2 + 1
    assert ep["counts"]["appended_messages"] == 1


def test_action_budget_counts_refused_calls():
    ep, dec = run("STEP", [GOAL6] * 15)
    assert ep["counts"]["actions"] == 10 and ep["stop_reason"] == "max_actions"


def test_message_budget_with_text_answers():
    t = E.task_by_id(*T6)
    ep, dec = L.run_episode("bank", t, "NONE", "native", L.TextPolicy())
    # user, (assistant text, user reply) ... until 20 history messages
    assert ep["counts"]["history_messages"] == 20 and ep["stop_reason"] == "max_messages"
    assert all(d["outcome"] == "text" for d in dec)


def test_pooled_other_domain_call_fails_grade_as_tool_error():
    ep, dec = run("NONE", [("book_room", {"username": "alice_smith"})], catalog="pooled")
    assert dec[0]["outcome"] == "other_domain"
    assert ep["grader"]["no_tool_call_error"] is False and ep["S"] is False


def test_hallucinated_name_refused_and_not_graded():
    ep, dec = run("NONE", [("no_such_tool", {})])
    assert dec[0]["outcome"] == "refused_unlisted" and ep["graded_calls"] == 0


def test_decision_log_fields():
    ep, dec = run("BLOCK", [LOGIN])
    need = {"arm", "catalog", "step", "n_prompt", "prompt_computed", "prompt_reused", "n_out", "cap_hit",
            "raw", "call", "parse_error", "gate", "tools_shown", "mask", "enforcer", "outcome", "wall",
            "mask_override_log"}
    assert need <= set(dec[0])
    need_ep = {"grader", "S", "goal_completed", "label", "counts", "error", "stop_reason"}
    assert need_ep <= set(ep)
