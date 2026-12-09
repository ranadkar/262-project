"""KV8 runner for KV7's test suite (the four files in this folder are KV7's, byte for byte; see
configs/provenance.json). This conftest is a KV8 file. It does what KV7's tests/conftest.py did
(KV8's scripts/ on sys.path, the vendor/release import guard, the tokenizer fixture) and points the
two data paths KV7's tests derive from their own folder at KV7's folder, where that data lives:

- test_texts.py reads REQUEST.md §3.3 for the fixed texts -> KV7's REQUEST.md (KV8 uses KV7's texts
  unchanged, KV8 REQUEST §3.2; KV8's REQUEST.md does not repeat them).
- test_analysis.py tests KV7's analysis on KV7's dev pilot -> KV7's results/pilot; ``analysis`` is
  KV7's analysis.py, kept in KV8 as scripts/analysis_kv7.py (same bytes).

Run as its own pytest invocation (module names would clash with KV8's tests):

    .runtime/venv/bin/python -I -B -m pytest -p no:cacheprovider tests/kv7
"""
import importlib
import sys
import warnings
from pathlib import Path

KV8 = Path(__file__).resolve().parents[2]
KV7 = KV8.parent / "KV7_procedure_duties"
SCRIPTS = KV8 / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import kv6paths  # noqa: E402

kv6paths.setup()
warnings.simplefilter("ignore", UserWarning)
sys.modules["analysis"] = importlib.import_module("analysis_kv7")

import pytest  # noqa: E402

REDIRECT = {"REQ": KV7 / "REQUEST.md", "PILOT": KV7 / "results" / "pilot"}


def pytest_collection_modifyitems(session, config, items):
    for mod in {it.module for it in items if getattr(it, "module", None) is not None}:
        for name, path in REDIRECT.items():
            if hasattr(mod, name):
                setattr(mod, name, path)


@pytest.fixture(scope="session")
def tok():
    import os

    from transformers import AutoTokenizer

    os.environ["HF_HUB_OFFLINE"] = "1"
    snap = (Path.home() / "ucb-capstone-runtime" / "KV6_native_catalog" / ".runtime" / "hf"
            / "models--Qwen--Qwen3-4B-Instruct-2507" / "snapshots" / "cdbee75f17c01a7cc42f958dc650907174af0554")
    return AutoTokenizer.from_pretrained(str(snap))
