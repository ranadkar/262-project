"""pytest setup for KV8's own tests (KV7's tests/conftest.py with this line changed): KV8's scripts/ on
sys.path and the vendor/release import guard. KV7's suite runs separately (tests/kv7/conftest.py).

    ~/ucb-capstone-runtime/KV2_acorn_kv_reuse/.runtime/venv/bin/python -I -B -m pytest -p no:cacheprovider tests --ignore=tests/kv7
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
    import os
    from pathlib import Path

    from transformers import AutoTokenizer

    os.environ["HF_HUB_OFFLINE"] = "1"
    snap = (Path.home() / "ucb-capstone-runtime" / "KV6_native_catalog" / ".runtime" / "hf"
            / "models--Qwen--Qwen3-4B-Instruct-2507" / "snapshots" / "cdbee75f17c01a7cc42f958dc650907174af0554")
    return AutoTokenizer.from_pretrained(str(snap))
