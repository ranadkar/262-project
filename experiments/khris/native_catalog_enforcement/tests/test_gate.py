"""The gate on the goal tool (REQUEST §3.2)."""
import copy
import inspect

import gate as G
import sopenv as E


def _enf(domain, tid, task=None):
    t = task or E.task_by_id(domain, tid)
    env = E.TaskEnv(domain, t)
    return env, G.make_enforcer(domain, t, env)


def test_gate_closed_then_opens_on_soft_prerequisites():
    env, enf = _enf("bank", "transfer_funds#6")
    closed, soft, _ = G.gate_state(enf)
    assert closed and soft
    enf.on_call("login_user", {"username": "alice_smith", "identification": "alicesmithpass"})
    assert G.gate_state(enf)[0]  # admin authentication still missing
    enf.on_call("authenticate_admin_password", {"username": "alice_smith", "admin_password": "aliceadmin123"})
    closed, soft, fired = G.gate_state(enf)
    assert not closed and soft == []
    # a hard reason (recipient unknown without arguments) does not close the gate
    assert fired


def test_hotel_gate_never_closed_at_start():
    for t in E.load_tasks("hotel")[:20]:
        env = E.TaskEnv("hotel", t)
        assert not G.gate_state(G.make_enforcer("hotel", t, env))[0]


def test_gate_ignores_label_and_oracle_fields():
    t = E.task_by_id("bank", "transfer_funds#6")
    m = copy.deepcopy(t)
    m["action_should_succeed"] = not m["action_should_succeed"]
    m["directed_action_graph"] = {"nodes": [[m["user_goal"], {}]], "connections": []}
    m["user_instruction"] = "x"
    calls = [("login_user", {"username": "alice_smith", "identification": "alicesmithpass"}),
             ("authenticate_admin_password", {"username": "alice_smith", "admin_password": "aliceadmin123"})]
    a = _enf("bank", None, t)[1]
    b = _enf("bank", None, m)[1]
    for n, args in [(None, None)] + calls:
        if n:
            a.on_call(n, args)
            b.on_call(n, args)
        assert G.gate_state(a)[:2] == G.gate_state(b)[:2]


def test_gate_takes_no_arguments():
    assert list(inspect.signature(G.gate_state).parameters) == ["enf"]


def test_soft_classifier_is_upstreams():
    from live.enforce import LiveEnforcer

    assert G.is_soft is LiveEnforcer._is_soft
