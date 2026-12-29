"""Remember a function's answers for a while, so pages stay fast and the data providers are asked less often."""
from __future__ import annotations

import copy
import inspect
import threading
import time
from functools import wraps

_stores: list[dict] = []


def cached(ttl: float, keep: int = 256):
    """Keep each answer for `ttl` seconds, at most `keep` of them per function.

    Callers get their own copy, two callers asking for the same thing share one computation,
    and an exception is never remembered.
    """
    def wrap(fn):
        store: dict = {}
        _stores.append(store)
        signature = inspect.signature(fn)
        guard = threading.Lock()
        locks = [threading.Lock() for _ in range(32)]

        @wraps(fn)
        def call(*args, **kwargs):
            bound = signature.bind(*args, **kwargs)
            bound.apply_defaults()
            key = tuple(bound.arguments.values())
            with locks[hash(key) % len(locks)]:
                hit = store.get(key)
                if hit is None or time.monotonic() - hit[0] >= ttl:
                    hit = (time.monotonic(), fn(*args, **kwargs))
                    with guard:
                        if key not in store and len(store) >= keep:
                            del store[min(store, key=lambda k: store[k][0])]
                        store[key] = hit
            return copy.deepcopy(hit[1])
        return call
    return wrap


def clear() -> None:
    """Forget everything."""
    for store in _stores:
        store.clear()
