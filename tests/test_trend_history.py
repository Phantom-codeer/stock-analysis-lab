import numpy as np
import pandas as pd

from conftest import make_ohlcv
from lib import history, trend


def test_uptrend_and_downtrend_scores(uptrend, downtrend):
    up, down = trend.analyze_trend(uptrend), trend.analyze_trend(downtrend)
    assert up.score >= 50 and up.label == "Strong uptrend"
    assert down.score <= -50 and down.label == "Strong downtrend"
    assert all(abs(c["points"]) <= c["max"] + 1e-9 for c in up.components)


def test_linear_trend_recovers_growth_rate():
    close = pd.Series(100 * 1.2 ** (np.arange(60) / 252), index=pd.bdate_range("2024-01-01", periods=60))
    growth, r2, fitted = trend.linear_trend(close, 60)
    assert abs(growth - 0.2) < 1e-6 and r2 > 0.999 and len(fitted) == 60


def test_trend_age_forgives_short_whipsaw():
    idx = pd.bdate_range("2024-01-01", periods=30)
    avg = pd.Series(100.0, index=idx)
    close = pd.Series([90.0] * 10 + [110.0] * 10 + [95.0] * 2 + [110.0] * 8, index=idx)
    age, since = trend.trend_age(close, avg)
    assert age == 20 and since == idx[10]


def test_support_below_resistance_above(random_walk):
    sr = trend.support_resistance(random_walk)
    price = random_walk["Close"].iloc[-1]
    assert (sr.loc[sr.kind == "support", "level"] < price).all()
    assert (sr.loc[sr.kind == "resistance", "level"] > price).all()


def test_zigzag_finds_known_swings():
    prices = np.concatenate([np.linspace(100, 130, 30), np.linspace(130, 110, 20), np.linspace(110, 150, 40)])
    legs = history.zigzag(pd.Series(prices, index=pd.bdate_range("2024-01-01", periods=len(prices))), 0.08)
    assert list(legs["direction"]) == ["Up", "Down", "Up"]
    assert abs(legs["change_pct"].iloc[0] - 30) < 1e-6
    assert legs["ongoing"].iloc[-1] and not legs["ongoing"].iloc[0]


def test_drawdowns_depth_and_recovery():
    prices = [100, 110, 88, 99, 111, 120, 60, 70]
    dd = history.drawdowns(pd.Series(prices, index=pd.bdate_range("2024-01-01", periods=8), dtype=float))
    assert abs(dd["depth_pct"].iloc[0] - (-50)) < 1e-9 and pd.isna(dd["recovered"].iloc[0])
    assert abs(dd["depth_pct"].iloc[1] - (-20)) < 1e-9 and dd["days_to_recover"].iloc[1] == 2


def test_period_returns_and_monthly(random_walk):
    pr = history.period_returns(random_walk["Close"])
    one_day = pr.loc[pr.period == "1 day", "return_pct"].iloc[0]
    c = random_walk["Close"]
    assert abs(one_day - (c.iloc[-1] / c.iloc[-2] - 1) * 100) < 1e-9
    table = history.monthly_returns(c)
    assert list(table.columns)[:2] == ["Jan", "Feb"]


def test_streak():
    s = pd.Series([1, 2, 3, 2, 1, 0.5], dtype=float, index=pd.bdate_range("2024-01-01", periods=6))
    assert history.daily_stats(s)["streak"] == -3
