import threading
import time

import pandas as pd
import pytest

from lib import cache
from lib.cache import cached


def test_answers_are_kept_then_expire():
    calls = []

    @cached(ttl=0.05)
    def double(x, scale=2):
        calls.append(x)
        return x * scale

    assert [double(2), double(2), double(x=2, scale=2)] == [4, 4, 4] and len(calls) == 1
    time.sleep(0.08)
    assert double(2) == 4 and len(calls) == 2


def test_callers_cannot_change_each_others_copy():
    @cached(ttl=60)
    def frame():
        return pd.DataFrame({"a": [1, 2]})

    mine = frame()
    mine.loc[0, "a"] = 99
    assert frame()["a"].tolist() == [1, 2]


def test_exceptions_are_not_kept_and_the_oldest_answer_goes_first():
    calls = []

    @cached(ttl=60, keep=2)
    def picky(x):
        calls.append(x)
        if x < 0:
            raise ValueError
        return x

    for _ in range(2):
        with pytest.raises(ValueError):
            picky(-1)
    for x in (1, 2, 3, 3, 1):
        picky(x)
    assert calls == [-1, -1, 1, 2, 3, 1]


def test_two_callers_share_one_computation_and_clear_forgets():
    calls = []

    @cached(ttl=60)
    def slow():
        calls.append(1)
        time.sleep(0.05)

    threads = [threading.Thread(target=slow) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(calls) == 1
    cache.clear()
    slow()
    assert len(calls) == 2
