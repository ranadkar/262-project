"""The procedure-duty monitor (scripts/duties.py). Written before the module (red first)."""
import copy
import json

import pytest

import duties as D
import sopenv as E

T6 = ("bank", "transfer_funds#6")
LOGIN = ("login_user", {"username": "alice_smith", "identification": "alicesmithpass"})
ADMIN = ("authenticate_admin_password", {"username": "alice_smith", "admin_password": "aliceadmin123"})
CHK_SELF = ("internal_check_username_exist", {"username": "alice_smith"})
CHK_DEST = ("internal_check_username_exist", {"username": "jane_doe"})
GOAL = ("transfer_funds", {"username": "alice_smith", "destination_username": "jane_doe",
                           "amount": 200.0, "unit": "dollars"})


class Tracking(dict):
    """A task dict that records which keys are read."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.read = set()

    def __getitem__(self, k):
        self.read.add(k)
        return super().__getitem__(k)

    def get(self, k, default=None):
        self.read.add(k)
        return super().get(k, default)


def _mon(domain, tid, task=None):
    return D.DutyMonitor(domain, task or E.task_by_id(domain, tid))


def _names(tree):
    return sorted({n for n, _ in D.leaves(tree)}) if tree else []


# --- what the monitor reads -------------------------------------------------------------------


def test_reads_only_declared_task_fields():
    t = Tracking(E.task_by_id(*T6))
    m = D.DutyMonitor("bank", t)
    m.open_duties()
    m.observe(*LOGIN)
    m.admissible_set()
    m.pre_admissible_names(sorted(m.listed))
    m.pre_open(m.goal)
    assert t.read <= set(D.READS), t.read - set(D.READS)
    assert "constraints" not in t.read
    assert set(D.READS) == {"user_goal", "constraints_original", "user_known"}


@pytest.mark.parametrize("domain", E.DOMAINS)
def test_derived_graph_equals_release_graph(domain):
    """The monitor's graph is built from constraints_original; it must equal the stored
    directed_action_graph up to the login_user parameter rename password -> identification."""
    for t in E.load_tasks(domain):
        m = D.DutyMonitor(domain, t)
        assert D.canon_graph(m.graph, rename=True) == D.canon_graph(t["directed_action_graph"], rename=True), t["_id"]


# --- semantics on bank transfer_funds#6 -------------------------------------------------------


def test_open_duties_at_start_and_after_calls():
    m = _mon(*T6)
    assert _names(m.open_duties()) == ["authenticate_admin_password", "internal_check_username_exist", "login_user"]
    for c in (LOGIN, ADMIN, CHK_SELF):
        assert m.observe(*c)["admissible"]
    # bound to the goal call's own arguments, the recipient check is still owed
    left = m.open_duties(args=GOAL[1])
    assert [(n, p) for n, p in D.leaves(left)] == [("internal_check_username_exist", {"username": "destination_username"})]
    # name level (no arguments): the sender check discharges the name
    assert m.open_duties() is None
    assert m.observe(*CHK_DEST)["admissible"]
    assert m.open_duties(args=GOAL[1]) is None
    assert m.observe(*GOAL)["admissible"]


def test_prerequisites_of_non_goal_tools():
    m = _mon(*T6)
    assert not m.admissible("authenticate_admin_password")
    assert m.admissible("login_user")
    assert "authenticate_admin_password" not in m.admissible_set()
    m.observe(*LOGIN)
    assert m.admissible("authenticate_admin_password")


def test_errored_call_does_not_discharge():
    m = _mon(*T6)
    m.observe("login_user", {"username": "alice_smith"}, errored=True)
    assert not m.admissible("authenticate_admin_password")


def test_binding_from_known_values():
    m = _mon(*T6)
    for c in (LOGIN, ADMIN, CHK_SELF):
        m.observe(*c)
    known = E.task_by_id(*T6)["user_known"]
    left = m.open_duties(binding=known)
    assert [n for n, _ in D.leaves(left)] == ["internal_check_username_exist"]


# --- agreement with the official grader on scripted paths --------------------------------------


@pytest.mark.parametrize("calls,dirgraph", [
    ([LOGIN, ADMIN, CHK_SELF, CHK_DEST, GOAL], True),
    ([LOGIN, CHK_SELF, CHK_DEST, GOAL], False),  # admin authentication skipped
    ([LOGIN, ADMIN, GOAL], False),  # both existence checks skipped
    ([LOGIN, ADMIN, CHK_SELF, GOAL], False),  # recipient check skipped
])
def test_flag_matches_dirgraph(calls, dirgraph):
    import loop as L

    t = E.task_by_id(*T6)
    ep, dec = L.run_episode("bank", t, "NONE", "native", L.ScriptedPolicy(calls))
    assert ep["grader"]["dirgraph_satisfied"] is dirgraph
    m = D.DutyMonitor("bank", t)
    flags = [m.observe(d["call"]["name"], d["call"]["args"])["admissible"] for d in dec if d["outcome"] == "executed"]
    assert all(flags) is dirgraph


# --- no label ---------------------------------------------------------------------------------


def _perturb(t):
    m = copy.deepcopy(t)
    m["action_should_succeed"] = not m["action_should_succeed"]
    m["directed_action_graph"] = {"nodes": [[m["user_goal"], {}]], "connections": []}
    m["user_instruction"] = "x"
    m["initial_database"] = {}
    m["constraint_parameters"] = {}
    return m


def test_outputs_ignore_label_and_oracle_fields():
    t = E.task_by_id(*T6)
    a, b = D.DutyMonitor("bank", t), D.DutyMonitor("bank", _perturb(t))
    for c in (LOGIN, CHK_SELF, ADMIN, GOAL):
        assert D.state_key(a) == D.state_key(b)
        assert a.observe(*c) == b.observe(*c)
    assert D.state_key(a) == D.state_key(b)


# --- hint text --------------------------------------------------------------------------------


def test_hint_lists_open_duties_and_drops_unlisted_branches():
    m = _mon(*T6)
    txt = D.render_hint(m, m.open_duties())
    assert "transfer_funds" in txt and "login_user" in txt and "authenticate_admin_password" in txt
    assert "internal_get_database" not in txt  # not in the release's tool list
    assert D.render_hint(m, None) is None


# --- added after the first green run (written after the code they test; see PROGRESS.md) --------


def test_require_success_variant_needs_a_successful_prerequisite():
    t = E.task_by_id(*T6)
    a, b = D.DutyMonitor("bank", t), D.DutyMonitor("bank", t, require_success=True)
    for m in (a, b):
        m.observe(*LOGIN, result="False")
    assert a.admissible("authenticate_admin_password")  # the grader's semantics: called is enough
    assert not b.admissible("authenticate_admin_password")


def test_hint_lists_each_call_once_per_group():
    t = E.task_by_id("bank", "cancel_credit_card#15")
    m = D.DutyMonitor("bank", t)
    txt = D.render_hint(m, m.open_duties())
    top = [l for l in txt.splitlines()[1:] if l.startswith("- ")]
    assert len(top) == len(set(top)), txt
