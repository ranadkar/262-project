"""The gate on the task's goal tool (REQUEST §3.2).

Closed while a call of the goal on the current trace would raise at least one SOFT reason
under ContrAgent's LiveEnforcer (upstream, unmodified: the candidate is grounded by
LiveEnforcer._ground_event with EMPTY arguments "as if it succeeded" and judged by
LiveEnforcer._violations_on; soft = LiveEnforcer._is_soft). The gate therefore reads the
committed trace, the task's rule configuration (constraints tree, via the grounders) and the
live database; it never sees the model's arguments, and LiveEnforcer reads neither
action_should_succeed nor directed_action_graph. Hard reasons never close the gate.
"""
from __future__ import annotations

import kv6paths as P

P.setup()

from live.enforce import LiveEnforcer  # noqa: E402

is_soft = LiveEnforcer._is_soft


def make_enforcer(domain: str, task: dict, env) -> LiveEnforcer:
    """LiveEnforcer over the episode's release env (through sopenv's recording proxy)."""
    import sopenv as E

    return LiveEnforcer(domain, E.clean(task), env.proxy)


def gate_state(enf):
    """(closed, soft reasons, all reasons fired) for a goal call on the current trace."""
    cand = enf._ground_event(enf.goal, {}, succeeded=True)
    fired = enf._violations_on(enf.events + [cand])
    soft = [d for d in fired if is_soft(d)]
    return bool(soft), soft, fired
