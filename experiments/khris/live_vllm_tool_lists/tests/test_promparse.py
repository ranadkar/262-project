import promparse

TXT = """# HELP vllm:prefix_cache_queries_total x
# TYPE vllm:prefix_cache_queries_total counter
vllm:prefix_cache_queries_total{engine="0",model_name="m"} 100.0
vllm:prefix_cache_hits_total{engine="0",model_name="m"} 40.0
vllm:time_to_first_token_seconds_sum{engine="0",model_name="m"} 1.5
vllm:time_to_first_token_seconds_count{engine="0",model_name="m"} 3.0
vllm:time_to_first_token_seconds_bucket{engine="0",le="0.1",model_name="m"} 1.0
python_gc_objects_collected_total{generation="0"} 5.0
"""


def test_parse_keeps_vllm_series_only():
    d = promparse.parse(TXT)
    assert d['vllm:prefix_cache_hits_total{engine="0",model_name="m"}'] == 40.0
    assert not any(k.startswith("python_") for k in d)


def test_diff_and_sum_by_name():
    a = promparse.parse(TXT)
    b = promparse.parse(TXT.replace("100.0", "150.0").replace(" 40.0", " 70.0"))
    dd = promparse.diff(a, b)
    assert promparse.total(dd, "vllm:prefix_cache_queries_total") == 50.0
    assert promparse.total(dd, "vllm:prefix_cache_hits_total") == 30.0
    assert promparse.total(dd, "vllm:time_to_first_token_seconds_count") == 0.0


def test_total_of_missing_name_is_none():
    assert promparse.total(promparse.parse(TXT), "vllm:nope") is None


def test_find_names_by_pattern():
    names = promparse.names(promparse.parse(TXT))
    assert "vllm:prefix_cache_hits_total" in names
    assert promparse.pick(names, ["prefix_cache_hits"]) == "vllm:prefix_cache_hits_total"
    assert promparse.pick(names, ["nothing_here"]) is None
