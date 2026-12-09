import gates


def row(**kw):
    r = {"n_ids": 10, "n_prompt_logged": 10, "prompt_tokens": 10, "n_out": 5, "completion_tokens": 5,
         "cached_tokens": 0, "error": None, "status": 200, "total_s": 1.0, "ttft_s": 0.1}
    r.update(kw)
    return r


def test_g1_prompt_fidelity():
    assert gates.g1([row(), row()])["pass"]
    assert not gates.g1([row(), row(prompt_tokens=11)])["pass"]
    assert not gates.g1([row(n_prompt_logged=9)])["pass"]
    assert not gates.g1([row(prompt_tokens=None)])["pass"]
    assert not gates.g1([])["pass"]


def test_g2_forced_length_and_no_errors():
    assert gates.g2([row()])["pass"]
    assert not gates.g2([row(completion_tokens=4)])["pass"]
    assert not gates.g2([row(error="boom")])["pass"]


def test_g3_cache_off_needs_zero_cached_tokens():
    assert gates.g3([row()], cache="off", hits_delta=None)["pass"]
    assert not gates.g3([row(cached_tokens=16)], cache="off", hits_delta=None)["pass"]
    # not reported: fall back to the metrics counter
    assert gates.g3([row(cached_tokens=None)], cache="off", hits_delta=0.0)["pass"]
    assert not gates.g3([row(cached_tokens=None)], cache="off", hits_delta=32.0)["pass"]
    assert not gates.g3([row(cached_tokens=None)], cache="off", hits_delta=None)["pass"]
    # reported zeros but the counter says hits: fail
    assert not gates.g3([row()], cache="off", hits_delta=16.0)["pass"]


def test_g3_not_applicable_when_cache_on():
    g = gates.g3([row(cached_tokens=100)], cache="on", hits_delta=100.0)
    assert g["pass"] and g["applies"] is False


def test_g4_machine():
    good = {"lifecycle": "on-demand", "instance_type": "g6e.xlarge", "gpus": ["NVIDIA L40S"]}
    assert gates.g4(good, [[], []])["pass"]
    assert not gates.g4({**good, "lifecycle": "spot"}, [[]])["pass"]
    assert not gates.g4({**good, "gpus": ["NVIDIA L40S", "NVIDIA L40S"]}, [[]])["pass"]
    assert not gates.g4({**good, "gpus": ["NVIDIA H100"]}, [[]])["pass"]
    assert not gates.g4(good, [[], ["1234, python, 500 MiB"]])["pass"]


def test_g5_repeatability_tolerance():
    a = [row(total_s=1.0), row(total_s=1.2), row(total_s=1.1)]
    b = [row(total_s=1.05), row(total_s=1.15), row(total_s=1.2)]
    g = gates.g5(a, b, tol=0.10)
    assert g["pass"] and abs(g["rel_diff"] - (0.05 / 1.125)) < 1e-9
    c = [row(total_s=1.5)] * 3
    assert not gates.g5(a, c, tol=0.10)["pass"]
