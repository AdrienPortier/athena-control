"""A cache keyed by identity never serves one object's data to another that reuses its address."""
import gc

from hoi.identity_cache import cached


class Obj:
    pass


def test_dead_object_entry_is_dropped_and_not_served_to_a_new_one():
    cache = {}
    a = Obj()
    assert cached(cache, a, lambda: "a") == "a"
    assert cached(cache, a, lambda: "other") == "a"           # hit while alive
    ida = id(a)
    del a; gc.collect()
    assert not cache                                          # entry dropped with its object
    for _ in range(10000):                                    # force an address reuse if we can
        b = Obj()
        if id(b) == ida:
            break
    assert cached(cache, b, lambda: "b") == "b"


def test_extra_key_parts_are_separate_entries():
    cache, a = {}, Obj()
    assert cached(cache, a, lambda: 1, "x") == 1
    assert cached(cache, a, lambda: 2, "y") == 2
