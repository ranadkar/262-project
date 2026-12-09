from datetime import datetime, timedelta, timezone

import aws_cost
import watchdog

T0 = datetime(2026, 12, 8, 22, 0, tzinfo=timezone.utc)


def ev(event, h, i="<instance-id>", t="g6e.xlarge"):
    return {"ts": (T0 + timedelta(hours=h)).isoformat(), "event": event, "id": i, "type": t, "spot": False}


def test_cap_is_ten_dollars():
    assert aws_cost.CAP == 10.0


def test_adopted_instance_charges_running_hours_only():
    events = [ev("adopt", 0), ev("start", 0), ev("stop", 2)]
    assert abs(aws_cost.spent(events, T0 + timedelta(hours=10)) - 2 * 1.86) < 1e-9


def test_can_start_refuses_past_cap():
    events = [ev("adopt", 0), ev("start", 0), ev("stop", 4)]
    ok, msg = aws_cost.can_start(events, "g6e.xlarge", 2.0, T0 + timedelta(hours=5))
    assert not ok and "cap" in msg
    ok, _ = aws_cost.can_start([ev("adopt", 0)], "g6e.xlarge", 4.0, T0)
    assert ok


def test_watchdog_stops_on_budget_or_job_end():
    assert watchdog.should_stop(0.1, 1.86, 9.0, job_alive=False)
    assert not watchdog.should_stop(1.0, 1.86, 9.0, job_alive=True)
    assert watchdog.should_stop(4.4, 1.86, 9.0, job_alive=True)
