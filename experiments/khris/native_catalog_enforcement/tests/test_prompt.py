"""Prompt rendering under the Qwen3 template (REQUEST §3.3 APPEND message, §3.6 G5)."""
import loop as L
import sopenv as E

LOGIN = ("login_user", {"username": "alice_smith", "identification": "alicesmithpass"})
ADMIN = ("authenticate_admin_password", {"username": "alice_smith", "admin_password": "aliceadmin123"})
GOAL6 = ("transfer_funds", {"username": "alice_smith", "destination_username": "jane_doe",
                            "amount": 200.0, "unit": "dollars"})


def _run(arm, tok, catalog="native"):
    pol = L.RenderingScriptedPolicy(tok, [LOGIN, ADMIN, GOAL6])
    L.run_episode("bank", E.task_by_id("bank", "transfer_funds#6"), arm, catalog, pol)
    return pol


def test_append_message_renders_as_system_turn(tok):
    pol = _run("APPEND", tok)
    txt = pol.texts[2]  # prompt of the decision after the gate opened (after ADMIN's result)
    i = txt.index("<|im_start|>system\nA new tool is now available:\n<tools>\n")
    assert txt.rindex("</tool_response>") < i
    assert '"name": "transfer_funds"' in txt[i:]
    assert '"name": "transfer_funds"' not in txt[: txt.index("</tools>")]


def test_stable_and_append_prompts_extend(tok):
    for arm in ("STABLE", "APPEND"):
        ids = _run(arm, tok).ids
        for a, b in zip(ids, ids[1:]):
            assert b[: len(a)] == a, arm


def test_step_prompt_changes_in_tool_block_at_opening(tok):
    pol = _run("STEP", tok)
    ids, texts = pol.ids, pol.texts
    # decisions: 0 login (closed), 1 admin (closed), 2 goal (open), 3 exit (open)
    assert ids[1][: len(ids[0])] == ids[0]
    assert ids[2][: len(ids[1])] != ids[1]
    first = next(k for k, (x, y) in enumerate(zip(ids[1], ids[2])) if x != y)
    a = texts[2].index("<tools>\n") + len("<tools>\n")
    tools_start = len(tok(texts[2][:a], add_special_tokens=False)["input_ids"])
    tools_end = len(tok(texts[2][: texts[2].index("\n</tools>", a)], add_special_tokens=False)["input_ids"])
    assert tools_start <= first < tools_end
    assert ids[3][: len(ids[2])] == ids[2]
