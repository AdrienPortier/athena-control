"""Caches keyed by an object's identity, safe against address reuse.

`id(obj)` is only unique while obj is alive: once a game-data object is freed, a new
one can receive the same id and would then be served the cached data of the old one.
This happened when many worlds were built in one process (the full test suite), and
made two identical wartime replays diverge. Here each entry keeps a weak reference to
its key object and is dropped when that object dies.
"""
import weakref


def cached(cache, obj, build, *extra):
    """build() once per live object `obj` (and extra key parts); never across objects."""
    k = (id(obj),) + extra
    hit = cache.get(k)
    if hit is not None and hit[0]() is obj:
        return hit[1]
    value = build()
    try:
        ref = weakref.ref(obj)
        weakref.finalize(obj, cache.pop, k, None)
    except TypeError:                      # not weak-referenceable: keep it alive instead
        ref = (lambda o: (lambda: o))(obj)
    cache[k] = (ref, value)
    return value
