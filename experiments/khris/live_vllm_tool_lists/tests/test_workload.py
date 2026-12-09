"""Workload loading from KV4's logged prompts (copied into data/)."""

import workload


def test_three_policies_load_60_episodes_in_file_order():
    for pol, n_dec in (("DYNAMIC", 312), ("STABLE", 235), ("STABLE200", 270)):
        eps = workload.load_episodes(pol)
        assert len(eps) == 60
        assert sum(len(e["decisions"]) for e in eps) == n_dec
        assert [e["ep_index"] for e in eps] == list(range(60))
        for e in eps:
            assert [d["i"] for d in e["decisions"]] == list(range(len(e["decisions"])))


def test_policies_share_the_same_episode_keys_in_the_same_order():
    keys = [[(e["domain"], e["key"]) for e in workload.load_episodes(p)] for p in workload.POLICIES]
    assert keys[0] == keys[1] == keys[2]


def test_logged_prompt_count_equals_token_ids_and_output_lengths_match():
    rep = workload.check_data()
    assert rep["ok"], rep
    assert rep["decisions"] == 312 + 235 + 270


def test_limit_takes_first_episodes():
    eps = workload.load_episodes("DYNAMIC", limit=3)
    assert [e["ep_index"] for e in eps] == [0, 1, 2]


def test_domain_first_flag_marks_first_episode_of_each_domain():
    eps = workload.load_episodes("STABLE")
    firsts = [e for e in eps if e["domain_first"]]
    assert len(firsts) == 5
    assert len({e["domain"] for e in firsts}) == 5
