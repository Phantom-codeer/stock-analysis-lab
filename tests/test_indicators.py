import numpy as np
import pandas as pd

from lib import indicators as ind


def test_sma_and_ema_basic():
    s = pd.Series(np.arange(1, 11, dtype=float))
    assert ind.sma(s, 3).iloc[-1] == 9.0
    assert np.isnan(ind.sma(s, 3).iloc[1])
    assert ind.ema(s, 3).iloc[-1] < 10


def test_rsi_bounds_and_extremes():
    up = pd.Series(np.arange(1, 60, dtype=float))
    assert ind.rsi(up).iloc[-1] == 100
    down = pd.Series(np.arange(60, 1, -1, dtype=float))
    assert ind.rsi(down).iloc[-1] < 1
    rng = np.random.default_rng(0)
    noisy = pd.Series(100 + rng.normal(0, 1, 500).cumsum())
    vals = ind.rsi(noisy).dropna()
    assert vals.between(0, 100).all()


def test_atr_matches_true_range_for_constant_bars():
    df = pd.DataFrame({"Open": 100.0, "High": 102.0, "Low": 98.0, "Close": 100.0}, index=range(40))
    assert abs(ind.atr(df).iloc[-1] - 4.0) < 1e-9


def test_bollinger_pctb(random_walk):
    bb = ind.bollinger(random_walk["Close"]).dropna()
    assert (bb["bb_upper"] >= bb["bb_lower"]).all()
    assert 0.3 < bb["bb_pctb"].between(0, 1).mean() <= 1


def test_trend_indicators_agree_on_uptrend(uptrend):
    d = ind.add_all(uptrend)
    last = d.iloc[-1]
    assert last["plus_di"] > last["minus_di"]
    assert last["st_dir"] == 1
    assert last["macd"] > 0
    assert last["sma50"] > last["sma200"]
