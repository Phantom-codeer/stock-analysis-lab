"""Market data from Yahoo Finance (NSE/BSE prices, indices, fundamentals).

Read-only: nothing here logs in to a broker or touches a Demat account.
Results are cached so pages stay fast and Yahoo is not hammered.
"""
from __future__ import annotations

import logging
import warnings
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

from lib.cache import cached
from lib.universe import INDICES, SECTOR_INDICES

warnings.filterwarnings("ignore", category=FutureWarning)
logging.getLogger("yfinance").setLevel(logging.CRITICAL)

THREADS = 12  # requests at once in a batch; the library default is one per CPU core, which crawls on small servers
OHLCV = ["Open", "High", "Low", "Close", "Volume"]
IST = ZoneInfo("Asia/Kolkata")
_INDIAN_INDICES = {*INDICES.values(), *SECTOR_INDICES.values()}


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


def _is_indian(symbol: str) -> bool:
    return symbol.endswith((".NS", ".BO")) or symbol in _INDIAN_INDICES


def expected_session(now: datetime | None = None) -> pd.Timestamp:
    """The latest weekday whose session has started (IST). Exchange holidays are not known here."""
    now = now or datetime.now(IST).replace(tzinfo=None)
    day = now.date() if now.time() >= time(9, 20) else now.date() - timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return pd.Timestamp(day)


def add_missing_sessions(daily: pd.DataFrame, bars: pd.DataFrame) -> pd.DataFrame:
    """Append sessions that are newer than the last daily bar, built from intraday bars.

    Yahoo sometimes leaves the newest daily close blank for a day or more while its 5-minute bars
    are complete. The last 5-minute price can differ slightly from the official NSE close.
    """
    if daily.empty or bars.empty:
        return daily
    new = bars[bars.index.normalize() > daily.index[-1]]
    if new.empty:
        return daily
    built = new.groupby(new.index.normalize()).agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
    return pd.concat([daily, built[daily.columns]])


def _is_behind(symbol: str, daily: pd.DataFrame) -> bool:
    return _is_indian(symbol) and not daily.empty and daily.index[-1] < expected_session()


@cached(ttl=300)
def _history(symbol: str, period: str, interval: str) -> pd.DataFrame:
    raw = yf.Ticker(symbol).history(period=period, interval=interval, auto_adjust=True)
    df = _clean(raw, intraday=interval not in ("1d", "1wk", "1mo"))
    if df.empty:
        raise LookupError(f"Yahoo sent no prices for {symbol}")  # an exception is not cached, an empty answer would be
    if interval == "1d" and _is_behind(symbol, df):
        try:
            bars = yf.Ticker(symbol).history(period="5d", interval="5m", auto_adjust=True)
        except Exception:  # keep the older daily bars rather than nothing
            return df
        df = add_missing_sessions(df, _clean(bars, intraday=True))
    return df


def _starts_late(symbol: str, period: str, df: pd.DataFrame) -> bool:
    """Yahoo has only a few weeks of daily prices for many BSE stocks, whatever period is asked for."""
    if not symbol.endswith(".BO") or not period.endswith("y") or df.empty:
        return False
    return df.index[0] > expected_session() - pd.DateOffset(years=int(period[:-1])) + pd.Timedelta(days=30)


def add_nse_past(bse: pd.DataFrame, nse: pd.DataFrame) -> pd.DataFrame:
    """Put the same share's NSE prices in front of a short BSE history.

    The two exchanges trade within a fraction of a percent of each other, but BSE volume is far lower, so
    the borrowed volume is scaled to BSE's level. `attrs["bse_from"]` records where BSE's own prices start.
    """
    both = bse.index.intersection(nse.index)
    older = nse[nse.index < bse.index[0]] if len(both) >= 5 else nse.iloc[:0]
    if older.empty or abs((bse["Close"][both] / nse["Close"][both]).median() - 1) > 0.03:  # not the same share
        return bse
    older = older[bse.columns].copy()
    traded = nse["Volume"][both].sum()
    older["Volume"] = (older["Volume"] * (bse["Volume"][both].sum() / traded if traded > 0 else 0)).round()
    out = pd.concat([older, bse])
    out.attrs["bse_from"] = f"{bse.index[0]:%Y-%m-%d}"
    return out


def history(symbol: str, period: str = "5y", interval: str = "1d") -> pd.DataFrame:
    """OHLCV bars, split/dividend adjusted. Empty frame if Yahoo has nothing."""
    try:
        df = _history(symbol, period, interval)
    except Exception:  # network errors, delisted symbols, rate limits
        return pd.DataFrame(columns=OHLCV)
    if interval == "1d" and _starts_late(symbol, period, df):
        df = add_nse_past(df, history(symbol[:-3] + ".NS", period))
    return df


@cached(ttl=300)
def _batch_history(symbols: tuple[str, ...], period: str) -> dict[str, pd.DataFrame]:
    raw = yf.download(list(symbols), period=period, interval="1d", auto_adjust=True,
                      progress=False, group_by="ticker", threads=THREADS)
    out = _split(raw, symbols, intraday=False)
    if not out:
        raise LookupError("Yahoo sent no prices")
    behind = [sym for sym, frame in out.items() if _is_behind(sym, frame)]
    if behind:
        try:
            bars = yf.download(behind, period="5d", interval="5m", auto_adjust=True,
                               progress=False, group_by="ticker", threads=THREADS)
        except Exception:  # keep the older daily bars rather than nothing
            return out
        for sym, frame in _split(bars, behind, intraday=True).items():
            out[sym] = add_missing_sessions(out[sym], frame)
    return out


def together(*calls) -> list:
    """Run fetches that do not need each other at the same time; results come back in order."""
    with ThreadPoolExecutor(len(calls)) as pool:
        return [f.result() for f in [pool.submit(call) for call in calls]]


def batch_history(symbols: tuple[str, ...], period: str = "1y") -> dict[str, pd.DataFrame]:
    """Daily OHLCV for many symbols in one request: {symbol: frame}."""
    try:
        out = _batch_history(tuple(symbols), period) if symbols else {}
    except Exception:
        return {}
    late = [sym for sym, frame in out.items() if _starts_late(sym, period, frame)]
    nse = batch_history(tuple(sym[:-3] + ".NS" for sym in late), period) if late else {}
    for sym in late:
        if sym[:-3] + ".NS" in nse:
            out[sym] = add_nse_past(out[sym], nse[sym[:-3] + ".NS"])
    return out


def _split(raw: pd.DataFrame, symbols, intraday: bool) -> dict[str, pd.DataFrame]:
    """A yf.download result -> one cleaned frame per symbol, skipping symbols without data."""
    out = {}
    for sym in symbols:
        try:
            frame = raw[sym] if isinstance(raw.columns, pd.MultiIndex) else raw
        except KeyError:
            continue
        frame = _clean(frame, intraday)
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


@cached(ttl=3600)
def _info(symbol: str) -> dict:
    raw = yf.Ticker(symbol).info or {}
    if not (raw.get("longName") or raw.get("shortName")):
        raise LookupError(f"Yahoo sent no profile for {symbol}")  # an exception is not cached, an empty answer would be
    return {new: raw[old] for old, new in _INFO_FIELDS.items() if raw.get(old) not in (None, "")}


def info(symbol: str) -> dict:
    """Company profile and valuation fields (whatever Yahoo has; missing keys are absent)."""
    try:
        return _info(symbol)
    except Exception:  # try again on the next request instead of remembering the failure for an hour
        return {}


@cached(ttl=900)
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
