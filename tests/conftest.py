import logging

import numpy as np
import pandas as pd
import pytest

logging.getLogger("streamlit").setLevel(logging.ERROR)


def make_ohlcv(close: np.ndarray, start: str = "2016-01-01", seed: int = 0) -> pd.DataFrame:
    """Daily OHLCV around a close series (business days)."""
    rng = np.random.default_rng(seed)
    close = np.asarray(close, dtype=float)
    idx = pd.bdate_range(start, periods=len(close))
    opens = np.concatenate([[close[0]], close[:-1]]) * (1 + rng.normal(0, 0.002, len(close)))
    spread = np.abs(rng.normal(0, 0.008, len(close))) * close
    high = np.maximum(opens, close) + spread
    low = np.minimum(opens, close) - spread
    vol = rng.integers(1_000_000, 3_000_000, len(close)).astype(float)
    return pd.DataFrame({"Open": opens, "High": high, "Low": low, "Close": close, "Volume": vol}, index=idx)


@pytest.fixture
def random_walk():
    rng = np.random.default_rng(42)
    r = rng.normal(0.0003, 0.015, 2000)
    return make_ohlcv(1000 * np.exp(np.cumsum(r)))


@pytest.fixture
def uptrend():
    rng = np.random.default_rng(1)
    r = rng.normal(0.002, 0.008, 400)
    return make_ohlcv(500 * np.exp(np.cumsum(r)))


@pytest.fixture
def downtrend():
    rng = np.random.default_rng(2)
    r = rng.normal(-0.002, 0.008, 400)
    return make_ohlcv(500 * np.exp(np.cumsum(r)))
