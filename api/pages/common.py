"""Shared helpers: JSON cleaning, price frames, market hours and the simulation cache."""
from __future__ import annotations

import math
from datetime import datetime
from functools import lru_cache

import numpy as np
import pandas as pd

from lib import analysis, data, intraday as intra, montecarlo as mc
from lib.universe import COMPANY_NAMES, COMPANY_SECTORS, base_symbol, display_name, is_index


class BadRequest(Exception):
    """The visitor sent something that cannot be used; the message is shown to them."""


class NotFound(Exception):
    """There is no market data for what the visitor asked about."""

    def __init__(self, what: str):
        super().__init__(f"No price history for {what}. Check the NSE symbol, for example RELIANCE or TCS.")


def clean(value):
    """Numpy, pandas and NaN values -> JSON types (NaN becomes null)."""
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [clean(v) for v in value]
    if value is None or value is pd.NaT:
        return None
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return round(float(value), 4) if math.isfinite(value) else None
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    return value


def now_ist() -> datetime:
    return datetime.now(data.IST).replace(tzinfo=None)


def market_open(now: datetime | None = None) -> bool:
    now = now or now_ist()
    return data.expected_session(now).date() == now.date() and intra.OPEN <= now.time() <= intra.CLOSE


def pct_change(df: pd.DataFrame | None, bars: int = 1) -> float:
    if df is None or len(df) <= bars:
        return float("nan")
    return (float(df["Close"].iloc[-1]) / float(df["Close"].iloc[-1 - bars]) - 1) * 100


def prices(symbol: str, period: str = "10y", least: int = 150) -> pd.DataFrame:
    """Daily bars, or NotFound when Yahoo has too little to work with."""
    df = analysis.daily(symbol, period)
    base = base_symbol(symbol)
    if df.empty and (base in COMPANY_NAMES or is_index(symbol)):
        raise ConnectionError(f"Yahoo sent no prices for {base}")  # the symbol is right, so the source is the problem
    if len(df) < least:
        raise NotFound(base)
    return df


def heading(symbol: str, df: pd.DataFrame) -> dict:
    """Who we are looking at and its last close: the line every stock page starts with."""
    base = base_symbol(symbol)
    name = COMPANY_NAMES.get(base) or (display_name(symbol) if is_index(symbol) else analysis.profile(symbol)["name"])
    return {"symbol": base, "id": base if symbol.endswith(".NS") else symbol, "name": name, "index": is_index(symbol),
            "exchange": "BSE" if symbol.endswith(".BO") else "NSE", "sector": COMPANY_SECTORS.get(base, ""),
            "price": float(df["Close"].iloc[-1]), "day": pct_change(df), "asOf": df.index[-1], "open": market_open(),
            "bseFrom": df.attrs.get("bse_from")}


def dates(index) -> list[str]:
    return [t.strftime("%Y-%m-%d") for t in index]


def columns(df: pd.DataFrame, names: dict[str, str]) -> dict[str, list]:
    """{'close': 'Close'} -> {'close': [...]}, rounded for the wire."""
    return {out: [None if pd.isna(v) else round(float(v), 2) for v in df[col]] for out, col in names.items()}


CANDLES = {"open": "Open", "high": "High", "low": "Low", "close": "Close"}


@lru_cache(maxsize=12)
def _simulate(symbol: str, _last_bar: str, days: int, drift: str, custom: float) -> mc.Simulation:
    return mc.simulate(analysis.daily(symbol, "10y")["Close"], days, drift=drift, custom_annual=custom)


def simulation(symbol: str, df: pd.DataFrame, days: int, drift: str = "zero", custom: float = 0.0) -> mc.Simulation:
    """The 10,000 paths, kept while the last bar is unchanged so a new target or stop does not redraw them."""
    return _simulate(symbol, f"{df.index[-1]:%Y-%m-%d}:{df['Close'].iloc[-1]:.4f}", days, drift, custom)


def histogram(values, bins: int) -> list[dict]:
    counts, edges = np.histogram(np.asarray(values, dtype=float), bins=bins)
    return [{"from": edges[i], "to": edges[i + 1], "count": int(n)} for i, n in enumerate(counts)]
