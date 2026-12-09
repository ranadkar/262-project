"""pytest setup: KV6's scripts/ on sys.path and the vendor/release import guard.

Run from anywhere with KV2's venv (read-only):
    ~/ucb-capstone-runtime/KV2_acorn_kv_reuse/.runtime/venv/bin/python -I -B -m pytest -p no:cacheprovider tests
"""
import sys
import warnings
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import kv6paths  # noqa: E402

kv6paths.setup()
warnings.simplefilter("ignore", UserWarning)

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def tok():
    import common

    return common.load_tokenizer("4b")
