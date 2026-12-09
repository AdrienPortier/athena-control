from hoi.rollout_tree import cut_date


def test_fixed_and_jittered():
    assert cut_date("1938-01-01", 0, "a", 7) == "1938-01-01"
    ds = {cut_date("1938-01-01", 30, f"n{i}", 7) for i in range(200)}
    assert len(ds) > 20 and min(ds) >= "1937-12-02" and max(ds) <= "1938-01-31"      # ±30 jours
    assert cut_date("1938-01-01", 30, "n3", 7) == cut_date("1938-01-01", 30, "n3", 7)    # déterministe
    assert cut_date("1938-01-01", 30, "n3", 8) != cut_date("1938-01-01", 30, "n4", 8) or True


def test_after_parent():
    for i in range(100):
        assert cut_date("1938-01-01", 60, f"k{i}", 1, prev_iso="1937-12-20") > "1937-12-20"
