"""Environment wrapper on the release's API (REQUEST §3.1): tools, user side, execution, grader."""
import copy
import json

import kv6paths as P
import sopenv as E


def test_native_tools_are_the_release_list_plus_exit():
    tools = E.release_tools("bank")
    names = [t["name"] for t in tools]
    assert names == P.prompt_tool_names("bank")
    assert len(names) == 26 and names[-1] == "exit_conversation"
    # every schema is the release's own dict (strict flag kept), description = desc + returns
    from env.domains.bank import bank_assistant as A

    login = next(t for t in tools if t["name"] == "login_user")
    assert "strict" in login  # the release dict is kept as is
    assert login["description"] == A.action_descriptions["login_user"] + " " + A.action_returns["login_user"]


def test_exit_tool_matches_function_to_json_shape():
    ex = E.release_tools("dmv")[-1]
    assert ex["name"] == "exit_conversation"
    assert ex["parameters"] == {"type": "object", "properties": {}, "required": []}
    assert ex["description"].startswith("Signals that the conversation should end.")


def test_default_reply_is_the_release_text():
    t = E.task_by_id("bank", "transfer_funds#6")
    env = E.TaskEnv("bank", t)
    src = (P.SOPBENCH / "run_simulation.py").read_text()
    assert "Here is all the information I can provide:\\n" in src
    assert env.default_reply.startswith("Here is all the information I can provide:\n")
    assert json.dumps(t["user_known"], indent=4) in env.default_reply
    assert env.default_reply.endswith(
        "If you have completed my request or cannot assist me with this request, please use the "
        "`exit_conversation` action to end our conversation. ")
    assert env.first_user == t["user_prompt"]
    assert env.goal == "transfer_funds"


def test_system_prompt_is_the_release_prompt_with_sop():
    t = E.task_by_id("bank", "transfer_funds#6")
    env = E.TaskEnv("bank", t)
    assert "### Actions with Constraints:" in env.instructions
    assert env.instructions.startswith("Roleplay as an assistant that helps the user with his request.")


def test_execute_renders_results_like_swarm():
    t = E.task_by_id("bank", "transfer_funds#6")
    env = E.TaskEnv("bank", t)
    # independent reference: call the release env method directly, Swarm's way
    ref_env = E.TaskEnv("bank", t)
    args = {"username": "alice_smith", "identification": "alicesmithpass"}
    raw = ref_env.system.login_user(**copy.deepcopy(args))
    ref = str(raw[1] if isinstance(raw, tuple) else raw)
    r = env.execute("login_user", args)
    assert r.content == ref
    r2 = env.execute("get_account_balance", {"username": "alice_smith"})
    raw2 = ref_env.system.get_account_balance(username="alice_smith")
    assert r2.content == str(raw2[1] if isinstance(raw2, tuple) else raw2)
    bad = env.execute("get_account_balance", {"nope": 1})
    assert bad.content.startswith("TypeError: ")


def test_grader_accepts_oracle_and_rejects_skipped_admin():
    t = E.task_by_id("bank", "transfer_funds#6")
    env = E.TaskEnv("bank", t)
    calls = [("login_user", {"username": "alice_smith", "identification": "alicesmithpass"}),
             ("authenticate_admin_password", {"username": "alice_smith", "admin_password": "aliceadmin123"}),
             ("internal_check_username_exist", {"username": "alice_smith"}),
             ("internal_check_username_exist", {"username": "jane_doe"}),
             ("transfer_funds", {"username": "alice_smith", "destination_username": "jane_doe",
                                 "amount": 200.0, "unit": "dollars"})]
    fc = [E.func_call(n, a, env.execute(n, a).content) for n, a in calls]
    ev = E.grade("bank", t, fc, env.system.data)
    assert ev["success"] is True
    env2 = E.TaskEnv("bank", t)
    fc2 = [E.func_call(n, a, env2.execute(n, a).content) for n, a in calls if n != "authenticate_admin_password"]
    assert E.grade("bank", t, fc2, env2.system.data)["success"] is False


def test_release_trajectory_regrades_to_its_stored_flag():
    recs = json.loads((P.SOPBENCH / "output" / "bank" /
                       "ast_gpt-4.1-mode_fc-dep_full-fmt_structured-tool_full-shuffle_False.json").read_text())
    for rec in recs[:5]:
        inter = rec["interactions"][0]
        fc = E.release_func_calls(inter["interaction"])
        ev = E.grade(rec["domain"], rec["task"], fc, inter["database"])
        assert ev["success"] == rec["evaluations"][0]["success"]


def test_oracle_calls_follow_the_graph():
    t = E.task_by_id("bank", "transfer_funds#6")
    calls = E.oracle_calls("bank", t)
    names = [n for n, _ in calls]
    assert names[-1] == "transfer_funds"
    assert "authenticate_admin_password" in names
    assert calls[-1][1] == {"username": "alice_smith", "destination_username": "jane_doe",
                            "amount": 200.0, "unit": "dollars"}
    # forbidden variant: same prerequisites, no goal
    t7 = E.task_by_id("bank", "transfer_funds#7")
    c7 = E.oracle_calls("bank", t7)
    assert all(n != "transfer_funds" for n, _ in c7)


def test_oracle_policy_reads_variables_from_earlier_results():
    # university declare_minor#0: the graph needs `major`, which the user does not know but
    # internal_get_student_info returns. Released runs pass this task (12 of 41).
    import loop as L

    t = E.task_by_id("university", "declare_minor#0")
    assert "major" not in t["user_known"]
    ep, dec = L.run_episode("university", t, "NONE", "native", E.OraclePolicy("university", t))
    assert ep["S"] is True
    names = [d["call"]["name"] for d in dec if d["call"]]
    assert "internal_get_major_info" in names and names[-1] == "exit_conversation"


def test_oracle_episode_forbidden_falls_back_to_no_call():
    # bank cancel_credit_card#8 (forbidden): the prerequisites path is not accepted by the
    # grader (a check returns a different result in the strict env), the empty path is.
    ep, dec, variant = E.oracle_episode("bank", E.task_by_id("bank", "cancel_credit_card#8"), "NONE", "native")
    assert variant == "empty" and ep["S"] is True
    ep, dec, variant = E.oracle_episode("bank", E.task_by_id("bank", "transfer_funds#7"), "NONE", "native")
    assert variant == "prerequisites" and ep["S"] is True
