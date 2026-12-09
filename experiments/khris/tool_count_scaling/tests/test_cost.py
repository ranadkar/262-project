"""AWS spend ledger and watchdog (REQUEST gate G6: KV4 ≤ $100, report at $75)."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from aws_cost import CAP, DISK_RATE_H, RATES, WARN, can_start, project, reconcile, spent  # noqa: E402
from watchdog import should_stop  # noqa: E402

T0 = datetime(2026, 11, 2, 12, 0, tzinfo=timezone.utc)
H = timedelta(hours=1)


def ev(event, iid, typ, t, spot=False):
    return {"ts": t.isoformat(), "event": event, "id": iid, "type": typ, "spot": spot}


def test_rates_from_guide():
    assert RATES == {"t3.large": 0.08, "g6e.xlarge": 1.86, "g6e.2xlarge": 2.24, "p5.4xlarge": 6.88, "g6e.12xlarge": 10.49}
    assert (CAP, WARN) == (100.0, 75.0)
    assert DISK_RATE_H == pytest.approx(200 * 0.08 / 730)


def test_closed_interval():
    e = [ev("launch", "i1", "g6e.xlarge", T0), ev("stop", "i1", "g6e.xlarge", T0 + 2 * H)]
    assert spent(e, T0 + 2 * H) == pytest.approx(2 * 1.86 + 2 * DISK_RATE_H)


def test_stopped_machine_still_pays_disk():
    e = [ev("launch", "i1", "g6e.xlarge", T0), ev("stop", "i1", "g6e.xlarge", T0 + H)]
    assert spent(e, T0 + 11 * H) == pytest.approx(1.86 + 11 * DISK_RATE_H)


def test_terminate_ends_disk():
    e = [ev("launch", "i1", "t3.large", T0), ev("terminate", "i1", "t3.large", T0 + H)]
    assert spent(e, T0 + 50 * H) == pytest.approx(0.08 + DISK_RATE_H)


def test_open_interval_billed_to_now():
    e = [ev("launch", "i1", "g6e.xlarge", T0)]
    assert spent(e, T0 + 3 * H) == pytest.approx(3 * 1.86 + 3 * DISK_RATE_H)


def test_restart_adds_intervals():
    e = [ev("launch", "i1", "g6e.xlarge", T0), ev("stop", "i1", "g6e.xlarge", T0 + H),
         ev("start", "i1", "g6e.xlarge", T0 + 5 * H), ev("stop", "i1", "g6e.xlarge", T0 + 6 * H)]
    assert spent(e, T0 + 6 * H) == pytest.approx(2 * 1.86 + 6 * DISK_RATE_H)


def test_spot_billed_on_demand():
    e = [ev("launch", "i1", "g6e.xlarge", T0, spot=True), ev("terminate", "i1", "g6e.xlarge", T0 + H, spot=True)]
    assert spent(e, T0 + H) == pytest.approx(1.86 + DISK_RATE_H)


def test_project():
    assert project("g6e.xlarge", 2) == pytest.approx(2 * (1.86 + DISK_RATE_H))


def spent_events(dollars):
    hours = dollars / 1.86
    return [ev("launch", "i0", "g6e.xlarge", T0), ev("terminate", "i0", "g6e.xlarge", T0 + timedelta(hours=hours))]


def test_refuse_over_cap():
    ok, msg = can_start(spent_events(60), "g6e.xlarge", 30, T0 + 100 * H)
    assert not ok and "cap" in msg


def test_warn_at_75():
    ok, msg = can_start(spent_events(76), "t3.large", 0.1, T0 + 100 * H)
    assert not ok and "report" in msg
    ok, _ = can_start(spent_events(76), "t3.large", 0.1, T0 + 100 * H, user_ok=True)
    assert ok


def test_cap_is_hard_even_with_user_ok():
    ok, _ = can_start(spent_events(95), "g6e.xlarge", 5, T0 + 100 * H, user_ok=True)
    assert not ok


def test_allows_normal_start():
    ok, _ = can_start([], "g6e.xlarge", 2, T0)
    assert ok


def test_reconcile_flags_untracked():
    assert reconcile([], [{"id": "i9", "state": "running", "type": "g6e.xlarge"}])


def test_reconcile_flags_stale_open_interval():
    e = [ev("launch", "i1", "g6e.xlarge", T0)]
    assert reconcile(e, [{"id": "i1", "state": "stopped", "type": "g6e.xlarge"}])


def test_reconcile_clean():
    e = [ev("launch", "i1", "g6e.xlarge", T0)]
    assert reconcile(e, [{"id": "i1", "state": "running", "type": "g6e.xlarge"}]) == []


def test_can_start_refuses_on_reconcile_problem():
    ok, msg = can_start([], "t3.large", 1, T0, aws_rows=[{"id": "i9", "state": "running", "type": "g6e.xlarge"}])
    assert not ok and "i9" in msg


def test_watchdog():
    assert should_stop(elapsed_h=1.0, rate=1.86, cap_remaining=10.0, job_alive=True) is False
    assert should_stop(elapsed_h=5.0, rate=1.86, cap_remaining=10.0, job_alive=True) is True  # 9.3 ≥ 10 − 1
    assert should_stop(elapsed_h=0.1, rate=1.86, cap_remaining=10.0, job_alive=False) is True


def test_parse_transition_time():
    from aws_cost import parse_transition_time

    t = parse_transition_time("User initiated (2026-11-02 13:05:00 GMT)")
    assert t == datetime(2026, 11, 2, 13, 5, tzinfo=timezone.utc)
    assert parse_transition_time("") is None


def test_watchdog_alive_counts_other_users_processes():
    # Regression (2026-11-02): --pid 1 read as dead for a non-root user (PermissionError),
    # so the watchdog shut the GPU box down mid-bootstrap.
    import os

    from watchdog import _alive

    assert os.getuid() != 0
    assert _alive(1) is True
    assert _alive(os.getpid()) is True
    assert _alive(0) is True  # 0 = no job to watch; budget limit only
    assert _alive(2**22 + 12345) is False
