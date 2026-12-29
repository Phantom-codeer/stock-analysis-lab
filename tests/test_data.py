from datetime import datetime

import pandas as pd
import pytest

from lib import data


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
