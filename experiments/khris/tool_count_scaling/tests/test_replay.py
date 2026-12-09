"""vLLM latency replay scheduling (PLAN Task 11); no vLLM needed."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from replay_vllm import request_params, schedule  # noqa: E402


def eps(n_eps, n_dec):
    return {("d", f"k{e}"): [{"i": i, "ids": [e, i], "n_out": 5 + i} for i in range(n_dec)] for e in range(n_eps)}


def test_schedule_c1_episode_major():
    waves = schedule(eps(3, 2), 1)
    assert [[(r["key"], r["i"]) for r in w] for w in waves] == [
        [("k0", 0)], [("k0", 1)], [("k1", 0)], [("k1", 1)], [("k2", 0)], [("k2", 1)]]


def test_schedule_ck_never_runs_one_episode_twice_in_a_wave():
    waves = schedule(eps(5, 3), 2)
    for w in waves:
        keys = [r["key"] for r in w]
        assert len(keys) == len(set(keys)) and len(w) <= 2
    seen = {}
    for w in waves:
        for r in w:
            assert r["i"] == seen.get(r["key"], -1) + 1  # decisions stay in order
            seen[r["key"]] = r["i"]
    assert sum(len(w) for w in waves) == 15


def test_schedule_refills_as_episodes_end():
    e = eps(3, 1)
    e[("d", "k0")] += [{"i": 1, "ids": [0, 1], "n_out": 6}, {"i": 2, "ids": [0, 2], "n_out": 7}]
    waves = schedule(e, 2)
    assert [r["key"] for r in waves[1]] == ["k0", "k2"]


def test_forced_lengths():
    p = request_params(17)
    assert p == {"max_tokens": 17, "min_tokens": 17, "temperature": 0.0, "ignore_eos": True}


def test_driver_version_is_string_or_none(monkeypatch):
    import subprocess

    from replay_vllm import driver_version

    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout="595.112.07\n"))
    assert driver_version() == "595.112.07"

    def boom(*a, **k):
        raise FileNotFoundError("nvidia-smi")

    monkeypatch.setattr(subprocess, "run", boom)
    assert driver_version() is None
