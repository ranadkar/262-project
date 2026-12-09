"""KV6 recon: CPU cost of a name-level admissible-set probe with LiveEnforcer (all tools of a
domain, empty args, as if each succeeded), at an empty trace and after 4 committed calls.
    python -I -B recon_probe_cost.py
"""
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
warnings.simplefilter("ignore")
from live import env_loader  # noqa: E402
from live.enforce import LiveEnforcer  # noqa: E402

t = {x["_id"]: x for x in P.load_tasks("bank")}["transfer_funds#6"]
tools = P.prompt_tool_names("bank")
enf = LiveEnforcer("bank", t, env_loader.build_env("bank", t))


def probe():
    for name in tools:
        enf._violations_on(enf.events + [enf._ground_event(name, {}, succeeded=True)])


for label, calls in (("empty trace", []), ("after 4 calls", [
        ("login_user", {"username": "alice_smith", "identification": "alicesmithpass"}),
        ("authenticate_admin_password", {"username": "alice_smith", "admin_password": "aliceadmin123"}),
        ("internal_check_username_exist", {"username": "alice_smith"}),
        ("internal_check_username_exist", {"username": "jane_doe"})])):
    for n, a in calls:
        enf.on_call(n, a)
    t0 = time.perf_counter()
    R = 10
    for _ in range(R):
        probe()
    dt = (time.perf_counter() - t0) / R
    print(f"{label:14s} {len(tools)} tools x {len(enf.parsed)} contracts: {dt*1e3:.1f} ms per full probe "
          f"({dt*1e3/len(tools):.2f} ms per tool)")
