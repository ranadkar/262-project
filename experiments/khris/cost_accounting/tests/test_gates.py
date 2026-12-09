import gates


def test_within_printed_precision():
    assert gates.within(24.46, "24.5")
    assert not gates.within(24.44, "24.5")
    assert gates.within(5634.6, "5,635")
    assert not gates.within(5634.4, "5,635")
    assert gates.within(0.3249, "0.32")
    assert gates.within(5.714, "5.71")
    assert gates.within(5549.9, "5.5k") is True
    assert gates.within(5649.9, "5.6k") is True
    assert gates.within(5651, "5.6k") is False


def test_sha_check_reports_mismatch_and_missing(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("hello")
    good = gates.sha256(f)
    out = gates.check_files(tmp_path, {"a.txt": good}, ["a.txt"])
    assert out == {"checked": 1, "mismatch": [], "missing_entry": []}
    out = gates.check_files(tmp_path, {"a.txt": "0" * 64}, ["a.txt"])
    assert out["mismatch"] == ["a.txt"]
    out = gates.check_files(tmp_path, {}, ["a.txt"])
    assert out["missing_entry"] == ["a.txt"]


def test_within_ref_uses_printed_precision_of_the_readme_value():
    # A1: reference from summary.json, tolerance from the README's printed digit
    assert gates.within_ref(5605.451, 5605.450980392156, "5,606")
    assert not gates.within_ref(5606.2, 5605.45, "5,606")
    assert gates.within_ref(28.12, 28.0989, "28.1")
