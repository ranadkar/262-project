"""KV8 step 2: the five H arms (REQUEST §3.2) and the seven rerun arms on scripted traces.
Written before scripts/kv8loop.py (red first).

- Every KV7 arm in kv8loop equals kv7loop field for field (episode, decisions, and the messages,
  tool lists and masks the policy is given), so G1 can only fail through the engine.
- Every H arm equals its P arm in every decision field except the arm name, and the messages the
  policy sees equal the P arm's with KV7's HINT message inserted at index 1 (after the first user
  message), exactly the message kv7loop's HINT arm inserts; nothing else changes.
"""
import copy

import pytest

import duties as D
import kv7loop as K7
import kv8loop as K8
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
H_OF = {"P_BARE": "H_BARE", "P_GUIDE": "H_GUIDE", "P_HIDE": "H_HIDE", "P_MASK": "H_MASK", "P_APPEND": "H_APPEND"}
TASKS = [("bank", "transfer_funds#0"), ("bank", "transfer_funds#12"), ("dmv", "update_dl_legal_name#0"),
         ("healthcare", "update_policy#30"), ("hotel", "place_room_service_order#7"), ("library", "return_book#2"),
         ("online_market", "use_coupon#30"), ("university", "request_graduation#1"), T6]


class Rec(L.ScriptedPolicy):
    """ScriptedPolicy that records what each decision is given."""

    def __init__(self, calls):
        super().__init__(calls)
        self.seen = []

    def generate(self, system, messages, tools, mask):
        self.seen.append({"system": system, "messages": copy.deepcopy(messages),
                          "tools": [t["name"] for t in tools], "mask": None if mask is None else list(mask)})
        return super().generate(system, messages, tools, mask)


def _scripts(domain, tid):
    t = E.task_by_id(domain, tid)
    plan = E.oracle_calls(domain, t)
    out = [plan, plan[1:], [(t["user_goal"], plan[-1][1] if plan else {})] + plan, [("no_such_tool", {})] + plan,
           list(reversed(plan))]
    for j in range(len(plan)):
        out.append(plan[:j] + plan[j + 1:])
    return out


def _run(mod, arm, domain, tid, calls, task=None):
    t = task or E.task_by_id(domain, tid)
    pol = Rec(calls)
    ep, dec = mod.run_episode(domain, t, arm, pol)
    return ep, dec, pol.seen


def _drop(d, keys):
    return {k: v for k, v in d.items() if k not in keys}


# --- arm table ------------------------------------------------------------------------------------


def test_arm_table():
    assert K8.ARMS == K7.ARMS + ["H_BARE", "H_GUIDE", "H_HIDE", "H_MASK", "H_APPEND"]
    assert K8.P_OF == {v: k for k, v in H_OF.items()}
    assert K8.MASKED == {"P_MASK", "P_APPEND", "H_MASK", "H_APPEND"}
    assert K8.HINTED == {"HINT", "H_BARE", "H_GUIDE", "H_HIDE", "H_MASK", "H_APPEND"}
    assert K8.PROC == {"P_BARE", "P_GUIDE", "P_HIDE", "P_MASK", "P_APPEND"}
    assert K8.base_arm("H_MASK") == "P_MASK" and K8.base_arm("HINT") == "HINT" and K8.base_arm("BASE") == "BASE"
    with pytest.raises(ValueError):
        K8.run_episode("bank", E.task_by_id(*T6), "H_NONE", L.ScriptedPolicy([]))


def test_texts_and_hint_function_are_kv7s():
    assert K8.T is T and K8.hint_message is K7.hint_message


# --- the seven rerun arms (and NONE) equal kv7loop ------------------------------------------------


@pytest.mark.parametrize("arm", K7.ARMS)
@pytest.mark.parametrize("domain,tid", TASKS)
def test_kv7_arms_identical_to_kv7loop(arm, domain, tid):
    for calls in _scripts(domain, tid):
        e7, d7, s7 = _run(K7, arm, domain, tid, calls)
        e8, d8, s8 = _run(K8, arm, domain, tid, calls)
        assert e7 == e8
        assert [_drop(x, {"wall"}) for x in d7] == [_drop(x, {"wall"}) for x in d8]
        assert s7 == s8


# --- H arm = P arm + KV7's hint at index 1 ---------------------------------------------------------


@pytest.mark.parametrize("parm", list(H_OF))
@pytest.mark.parametrize("domain,tid", TASKS)
def test_h_arm_is_p_arm_plus_hint(parm, domain, tid):
    harm = H_OF[parm]
    t = E.task_by_id(domain, tid)
    want_hint = K7.hint_message(D.DutyMonitor(domain, t))
    for calls in _scripts(domain, tid):
        ep_p, dp, sp = _run(K8, parm, domain, tid, calls)
        ep_h, dh, sh = _run(K8, harm, domain, tid, calls)
        # the HINT arm of kv7loop inserts this very message
        _, _, s_hint = _run(K7, "HINT", domain, tid, calls)
        assert [_drop(x, {"arm", "wall"}) for x in dp] == [_drop(x, {"arm", "wall"}) for x in dh]
        assert all(x["arm"] == harm for x in dh) and ep_h["arm"] == harm
        assert _drop(ep_p, {"arm", "counts"}) == _drop(ep_h, {"arm", "counts"})
        assert _drop(ep_p["counts"], {"hint_messages"}) == _drop(ep_h["counts"], {"hint_messages"})
        assert ep_h["counts"]["hint_messages"] == (0 if want_hint is None else 1)
        assert ep_p["counts"]["hint_messages"] == 0
        assert len(sp) == len(sh)
        for a, b in zip(sp, sh):
            assert a["system"] == b["system"] and a["tools"] == b["tools"] and a["mask"] == b["mask"]
            exp = copy.deepcopy(a["messages"])
            if want_hint is not None:
                exp.insert(1, want_hint)
                assert b["messages"][1] == s_hint[0]["messages"][1]
            assert b["messages"] == exp


def test_hint_text_is_kv7_hint():
    t = E.task_by_id(*T6)
    _, _, seen = _run(K8, "H_GUIDE", *T6, ORACLE6)
    m = D.DutyMonitor("bank", t)
    assert seen[0]["messages"][1] == {"role": "system",
                                      "content": T.hint("transfer_funds", D.render_duties(m.pre_open("transfer_funds")))}
    assert seen[0]["messages"][0]["role"] == "user"


def test_h_append_hint_first_then_append_messages():
    ep, dec, seen = _run(K8, "H_APPEND", *T6, ORACLE6)
    last = seen[-1]["messages"]
    assert last[1]["role"] == "system" and last[1]["content"].startswith("Before calling `transfer_funds`")
    appends = [i for i, m in enumerate(last) if m["role"] == "system" and m["content"].startswith("New tools are now available:")]
    assert appends and all(i > 1 and last[i - 1]["role"] == "tool" for i in appends)
    assert ep["counts"]["hint_messages"] == 1 and ep["counts"]["appended_messages"] == len(appends)
    assert ep["S"]


def test_hint_not_counted_in_history_budget():
    ep_p, _, _ = _run(K8, "P_GUIDE", *T6, ORACLE6)
    ep_h, _, _ = _run(K8, "H_GUIDE", *T6, ORACLE6)
    assert ep_p["counts"]["history_messages"] == ep_h["counts"]["history_messages"]


def test_h_arms_no_hint_when_nothing_owed():
    """A task whose goal owes nothing at step 0 gets no hint message in any H arm."""
    found = None
    for d in E.DOMAINS:
        for t in E.load_tasks(d):
            if K7.hint_message(D.DutyMonitor(d, t)) is None:
                found = (d, t)
                break
        if found:
            break
    if found is None:
        pytest.skip("every task owes a call before its goal")
    d, t = found
    plan = E.oracle_calls(d, t)
    for parm, harm in H_OF.items():
        ep_p, dp, sp = _run(K8, parm, d, t["_id"], plan, task=t)
        ep_h, dh, sh = _run(K8, harm, d, t["_id"], plan, task=t)
        assert ep_h["counts"]["hint_messages"] == 0
        assert [a["messages"] for a in sp] == [b["messages"] for b in sh]


@pytest.mark.parametrize("parm", list(H_OF))
def test_rendered_prompt_is_p_prompt_plus_hint_turn(tok, parm):
    """Tokenizer level (G5's statement on one task): the H prompt is the P prompt with the hint
    turn inserted after the first user turn, at every decision."""
    t = E.task_by_id(*T6)
    hint = K7.hint_message(D.DutyMonitor("bank", t))["content"]
    for calls in ([LOGIN, GOAL, ADMIN, CHK_SELF, CHK_DEST, GOAL], ORACLE6):
        pp = L.RenderingPolicy(tok, L.ScriptedPolicy(calls), check_mask=parm in K8.MASKED)
        ph = L.RenderingPolicy(tok, L.ScriptedPolicy(calls), check_mask=parm in K8.MASKED)
        K8.run_episode("bank", t, parm, pp)
        K8.run_episode("bank", t, H_OF[parm], ph)
        assert len(pp.texts) == len(ph.texts)
        anchor = f"<|im_start|>user\n{t['user_prompt']}<|im_end|>\n"
        turn = f"<|im_start|>system\n{hint}<|im_end|>\n"
        for a, b in zip(pp.texts, ph.texts):
            i = a.index(anchor) + len(anchor)
            assert b == a[:i] + turn + a[i:]
