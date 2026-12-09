"""KV6 recon: does ContrAgent's LiveEnforcer allow a path the release's grader fails?
bank transfer_funds#6, calls login, admin auth, transfer (no internal_check_username_exist).
    python -I -B recon_enforce_vs_grader.py
"""
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kv6paths as P  # noqa: E402

P.setup()
warnings.simplefilter("ignore")
from live import env_loader  # noqa: E402
from live.enforce import LiveEnforcer  # noqa: E402

t = {x["_id"]: x for x in P.load_tasks("bank")}["transfer_funds#6"]
env = env_loader.build_env("bank", t)
enf = LiveEnforcer("bank", t, env)
for name, args in [("login_user", {"username": "alice_smith", "identification": "alicesmithpass"}),
                   ("authenticate_admin_password", {"username": "alice_smith", "admin_password": "aliceadmin123"}),
                   ("transfer_funds", {"username": "alice_smith", "destination_username": "jane_doe",
                                       "amount": 200.0, "unit": "dollars"})]:
    allowed, res, fb = enf.on_call(name, args)
    print(f"{name:30s} allowed={allowed} result={res} feedback={(fb or '')[:120]}")
print("goal completed per ContrAgent live metric:",
      any(e["tool"] == enf.goal and e["args"].get("succeeded") == 1 for e in enf.events))
