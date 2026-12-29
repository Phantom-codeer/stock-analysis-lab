from datetime import datetime

import pandas as pd
import pytest

from conftest import make_ohlcv
from lib import analysis, cache, data


def _bars(day: str, closes: list[float]) -> pd.DataFrame:
    idx = pd.date_range(f"{day} 09:15", periods=len(closes), freq="5min")
    return pd.DataFrame({"Open": closes, "High": [c + 1 for c in closes], "Low": [c - 1 for c in closes],
                         "Close": closes, "Volume": [100.0] * len(closes)}, index=idx)


def test_missing_daily_session_is_built_from_intraday_bars():
    daily = pd.DataFrame({"Open": [10.0], "High": [12.0], "Low": [9.0], "Close": [11.0], "Volume": [500.0]},
                         index=[pd.Timestamp("2026-12-24")])
    bars = pd.concat([_bars("2026-12-24", [50, 51]), _bars("2026-12-28", [20, 25, 22])])
    out = data.add_missing_sessions(daily, bars)
    assert list(out.index) == [pd.Timestamp("2026-12-24"), pd.Timestamp("2026-12-28")]
    assert out["Close"].iloc[0] == 11.0  # a day Yahoo already has is never overwritten
    assert out.iloc[1].to_dict() == {"Open": 20, "High": 26, "Low": 19, "Close": 22, "Volume": 300}


def test_nothing_is_added_when_daily_is_current():
    daily = pd.DataFrame({"Open": [10.0], "High": [12.0], "Low": [9.0], "Close": [11.0], "Volume": [500.0]},
                         index=[pd.Timestamp("2026-12-28")])
    assert data.add_missing_sessions(daily, _bars("2026-12-28", [20, 25])).equals(daily)


@pytest.mark.parametrize("now,expected", [
    (datetime(2026, 12, 29, 4, 0), "2026-12-28"),   # Tuesday before the open -> Monday
    (datetime(2026, 12, 29, 11, 0), "2026-12-29"),  # Tuesday during the session
    (datetime(2026, 12, 28, 8, 0), "2026-12-25"),   # Monday before the open -> Friday
    (datetime(2026, 12, 27, 12, 0), "2026-12-25"),  # Sunday -> Friday
])
def test_expected_session(now, expected):
    assert data.expected_session(now) == pd.Timestamp(expected)


def test_only_indian_symbols_are_patched():
    assert data._is_indian("RELIANCE.NS") and data._is_indian("^NSEI") and data._is_indian("^CNXIT")
    assert not data._is_indian("^GSPC") and not data._is_indian("INR=X")


def _bse_and_nse(ratio: float = 1.001):
    nse = make_ohlcv([100 + i % 7 for i in range(2600)])
    nse.index = pd.bdate_range(end=data.expected_session(), periods=len(nse))
    bse = nse.tail(31).copy()
    bse[["Open", "High", "Low", "Close"]] *= ratio
    bse["Volume"] = bse["Volume"] / 50
    return bse, nse


def test_short_bse_history_is_completed_from_nse():
    bse, nse = _bse_and_nse()
    out = data.add_nse_past(bse, nse)
    assert len(out) == len(nse) and out.index.is_unique and out.index.is_monotonic_increasing
    pd.testing.assert_frame_equal(out.tail(31), bse, check_freq=False)  # BSE's own prices are never replaced
    assert out["Volume"].iloc[0] == pytest.approx(nse["Volume"].iloc[0] / 50, abs=1)
    assert out.attrs["bse_from"] == f"{bse.index[0]:%Y-%m-%d}"


def test_a_different_share_is_not_joined():
    bse, nse = _bse_and_nse(ratio=1.2)
    assert data.add_nse_past(bse, nse) is bse


def test_history_and_batches_complete_bse_stocks(monkeypatch):
    bse, nse = _bse_and_nse()
    frames = {"SHORT.BO": bse, "SHORT.NS": nse, "FULL.BO": nse, "ONLY.BO": bse}
    asked = []

    def ticker(symbol):
        asked.append(symbol)
        return type("T", (), {"history": lambda self, **_: frames.get(symbol, pd.DataFrame())})()

    monkeypatch.setattr(data.yf, "Ticker", ticker)
    monkeypatch.setattr(data.yf, "download", lambda symbols, **_: pd.concat({s: frames[s] for s in symbols if s in frames}, axis=1))
    cache.clear()
    assert len(data.history("SHORT.BO", "10y")) == 2600
    assert analysis.daily_with_indicators("SHORT.BO").attrs["bse_from"] == f"{bse.index[0]:%Y-%m-%d}"
    assert len(data.history("FULL.BO", "10y")) == 2600 and "FULL.NS" not in asked
    assert len(data.history("ONLY.BO", "10y")) == 31  # not listed on NSE: what there is
    batch = data.batch_history(("SHORT.BO",), "2y")
    assert len(batch["SHORT.BO"]) == 2600 and list(batch) == ["SHORT.BO"]
    cache.clear()
