"""chain_replay.sh must give vLLM's JIT builds (flashinfer) a ninja binary on PATH.

2026-11-03 run: the engine died at startup with FileNotFoundError 'ninja' because
~/kvllm/bin (where pip puts ninja) was not on PATH.
"""

from pathlib import Path

SCRIPT = (Path(__file__).resolve().parents[1] / "scripts" / "chain_replay.sh").read_text()


def _first(s: str) -> int:
    i = SCRIPT.find(s)
    assert i >= 0, f"{s!r} not in chain_replay.sh"
    return i


def test_venv_bin_on_path_before_replay():
    assert _first('export PATH="$HOME/kvllm/bin:') < _first("scripts/replay_vllm.py")


def test_ninja_installed_into_vllm_venv_before_replay():
    assert _first("ninja") < _first("scripts/replay_vllm.py")
    assert "ninja --version" in SCRIPT  # fails fast, before any GPU time is spent on a replay
