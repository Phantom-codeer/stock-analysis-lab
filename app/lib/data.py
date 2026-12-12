"""Market data from Yahoo Finance (NSE/BSE prices, indices, fundamentals).

Read-only: nothing here logs in to a broker or touches a Demat account.
Results are cached so pages stay fast and Yahoo is not hammered.
"""
from __future__ import annotations

import logging
import warnings

import pandas as pd
import streamlit as st
import yfinance as yf

warnings.filterwarnings("ignore", category=FutureWarning)
logging.getLogger("yfinance").setLevel(logging.CRITICAL)

OHLCV = ["Open", "High", "Low", "Close", "Volume"]


def _clean(df: pd.DataFrame, intraday: bool) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=OHLCV)
    df = df[[c for c in OHLCV if c in df.columns]].copy()
    idx = pd.DatetimeIndex(df.index)
    if idx.tz is not None:
        idx = idx.tz_convert("Asia/Kolkata").tz_localize(None)
    if not intraday:
        idx = idx.normalize()
    df.index = idx
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df = df.dropna(subset=["Close"])
    df["Volume"] = df["Volume"].fillna(0)
    return df


@st.cache_data(ttl=300, show_spinner=False)
def history(symbol: str, period: str = "5y", interval: str = "1d") -> pd.DataFrame:
    """OHLCV bars, split/dividend adjusted. Empty frame if Yahoo has nothing."""
    try:
        raw = yf.Ticker(symbol).history(period=period, interval=interval, auto_adjust=True)
    except Exception:  # network errors, delisted symbols, rate limits
        return pd.DataFrame(columns=OHLCV)
    return _clean(raw, intraday=interval not in ("1d", "1wk", "1mo"))


@st.cache_data(ttl=300, show_spinner=False)
def batch_history(symbols: tuple[str, ...], period: str = "1y") -> dict[str, pd.DataFrame]:
    """Daily OHLCV for many symbols in one request: {symbol: frame}."""
    if not symbols:
        return {}
    try:
        raw = yf.download(list(symbols), period=period, interval="1d", auto_adjust=True,
                          progress=False, group_by="ticker", threads=True)
    except Exception:
        return {}
    out = {}
    for sym in symbols:
        try:
            frame = raw[sym] if isinstance(raw.columns, pd.MultiIndex) else raw
        except KeyError:
            continue
        frame = _clean(frame, intraday=False)
        if not frame.empty:
            out[sym] = frame
    return out


_INFO_FIELDS = {
    "longName": "name", "shortName": "short_name", "sector": "sector", "industry": "industry",
    "marketCap": "market_cap", "trailingPE": "pe", "forwardPE": "forward_pe", "priceToBook": "pb",
    "dividendYield": "dividend_yield", "returnOnEquity": "roe", "debtToEquity": "debt_to_equity",
    "profitMargins": "profit_margin", "revenueGrowth": "revenue_growth", "earningsGrowth": "earnings_growth",
    "beta": "beta", "fiftyTwoWeekHigh": "high_52w", "fiftyTwoWeekLow": "low_52w",
    "targetMeanPrice": "target_mean", "targetHighPrice": "target_high", "targetLowPrice": "target_low",
    "numberOfAnalystOpinions": "analysts", "recommendationKey": "recommendation",
    "longBusinessSummary": "summary", "currency": "currency", "website": "website",
}


@st.cache_data(ttl=3600, show_spinner=False)
def info(symbol: str) -> dict:
    """Company profile and valuation fields (whatever Yahoo has; missing keys are absent)."""
    try:
        raw = yf.Ticker(symbol).info or {}
    except Exception:
        return {}
    return {new: raw[old] for old, new in _INFO_FIELDS.items() if raw.get(old) not in (None, "")}


@st.cache_data(ttl=900, show_spinner=False)
def yahoo_news(symbol: str) -> list[dict]:
    """Headlines Yahoo attaches to a ticker: [{title, link, published, source, summary}]."""
    try:
        items = yf.Ticker(symbol).news or []
    except Exception:
        return []
    out = []
    for item in items:
        content = item.get("content") or item
        title = content.get("title")
        if not title:
            continue
        link = ((content.get("canonicalUrl") or {}).get("url")
                or (content.get("clickThroughUrl") or {}).get("url") or content.get("link"))
        out.append({
            "title": title,
            "link": link,
            "published": content.get("pubDate") or content.get("providerPublishTime"),
            "source": (content.get("provider") or {}).get("displayName", "Yahoo Finance"),
            "summary": content.get("summary") or "",
        })
    return out


def day_change(df: pd.DataFrame) -> tuple[float, float, float]:
    """(last close, change, % change) from the last two daily bars."""
    if df is None or len(df) < 2:
        last = float(df["Close"].iloc[-1]) if df is not None and len(df) else float("nan")
        return last, float("nan"), float("nan")
    last, prev = float(df["Close"].iloc[-1]), float(df["Close"].iloc[-2])
    return last, last - prev, (last / prev - 1) * 100
