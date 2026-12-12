"""Intraday tools: VWAP, opening range, pivot levels, relative volume, and the chance of touching a
level before the 15:30 close.
"""
from __future__ import annotations

from datetime import datetime, time

import numpy as np
import pandas as pd
from scipy.stats import norm

from lib import indicators as ind

OPEN, CLOSE = time(9, 15), time(15, 30)
SESSION_MINUTES = 375


def session_vwap(df: pd.DataFrame) -> pd.Series:
    """Volume-weighted average price, restarting every session. NaN when there is no volume (indices)."""
    if df.empty or df["Volume"].sum() == 0:
        return pd.Series(np.nan, index=df.index)
    tp = (df["High"] + df["Low"] + df["Close"]) / 3
    day = df.index.normalize()
    pv = (tp * df["Volume"]).groupby(day).cumsum()
    vol = df["Volume"].groupby(day).cumsum().replace(0, np.nan)
    return pv / vol


def last_session(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    return df[df.index.normalize() == df.index[-1].normalize()]


def opening_range(session: pd.DataFrame, minutes: int = 15) -> tuple[float, float]:
    if session.empty:
        return float("nan"), float("nan")
    start = session.index[0].normalize() + pd.Timedelta(hours=9, minutes=15)
    first = session[session.index < start + pd.Timedelta(minutes=minutes)]
    if first.empty:
        return float("nan"), float("nan")
    return float(first["High"].max()), float(first["Low"].min())


def pivots(high: float, low: float, close: float) -> dict:
    """Floor-trader (classic) pivots, Camarilla levels and the Central Pivot Range from yesterday's H/L/C."""
    p = (high + low + close) / 3
    rng = high - low
    bc = (high + low) / 2
    tc = 2 * p - bc
    return {
        "classic": {"R3": high + 2 * (p - low), "R2": p + rng, "R1": 2 * p - low, "Pivot": p,
                    "S1": 2 * p - high, "S2": p - rng, "S3": low - 2 * (high - p)},
        "camarilla": {"H4": close + rng * 1.1 / 2, "H3": close + rng * 1.1 / 4,
                      "L3": close - rng * 1.1 / 4, "L4": close - rng * 1.1 / 2},
        "cpr": {"TC": max(tc, bc), "Pivot": p, "BC": min(tc, bc), "width_pct": abs(tc - bc) / p * 100},
    }


def parkinson_daily_vol(daily: pd.DataFrame, n: int = 20) -> float:
    """Daily volatility from high-low ranges (Parkinson) - measures movement inside the day,
    without overnight gaps."""
    hl = np.log(daily["High"] / daily["Low"]).tail(n)
    hl = hl[hl > 0]
    return float(np.sqrt((hl ** 2).mean() / (4 * np.log(2)))) if len(hl) else float("nan")


def minutes_left(now: datetime) -> int:
    t = now.time()
    if t <= OPEN:
        return SESSION_MINUTES
    if t >= CLOSE:
        return 0
    return int((datetime.combine(now.date(), CLOSE) - now).total_seconds() // 60)


def touch_probability(spot: float, level: float, daily_vol: float, minutes: int) -> float:
    """Chance (%) price touches `level` before the close, treating the rest of the day as a random walk."""
    if minutes <= 0 or not np.isfinite(daily_vol) or daily_vol <= 0:
        return 0.0
    sd = daily_vol * np.sqrt(minutes / SESSION_MINUTES)
    b = abs(np.log(level / spot))
    return float(min(2 * (1 - norm.cdf(b / sd)), 1.0) * 100)


def relative_volume(df: pd.DataFrame, lookback: int = 5) -> float:
    """Today's volume so far vs the average volume by this time of day over the last few sessions."""
    if df.empty or df["Volume"].sum() == 0:
        return float("nan")
    days = sorted(df.index.normalize().unique())
    today, prior = days[-1], days[-1 - lookback:-1]
    if not prior:
        return float("nan")
    cutoff = df.index[-1] - today
    now_vol = df[df.index.normalize() == today]["Volume"].sum()
    past = [df[(df.index.normalize() == d) & (df.index - d <= cutoff)]["Volume"].sum() for d in prior]
    avg = np.mean(past)
    return float(now_vol / avg) if avg > 0 else float("nan")


def intraday_bias(price: float, vwap: float, orb: tuple[float, float], ema_fast: float, ema_slow: float,
                  cpr: dict, rsi_val: float) -> tuple[float, str, list[str]]:
    """Simple vote of five intraday signals -> score from -5 to +5 and a label."""
    score, notes = 0.0, []
    if np.isfinite(vwap):
        score += 1 if price > vwap else -1
        notes.append(f"price {'above' if price > vwap else 'below'} VWAP")
    hi, lo = orb
    if np.isfinite(hi):
        if price > hi:
            score += 1
            notes.append("broke above the opening range")
        elif price < lo:
            score -= 1
            notes.append("broke below the opening range")
        else:
            notes.append("inside the opening range")
    if np.isfinite(ema_fast) and np.isfinite(ema_slow):
        score += 1 if ema_fast > ema_slow else -1
        notes.append(f"9-EMA {'above' if ema_fast > ema_slow else 'below'} 21-EMA")
    if price > cpr["TC"]:
        score += 1
        notes.append("above the central pivot range")
    elif price < cpr["BC"]:
        score -= 1
        notes.append("below the central pivot range")
    else:
        notes.append("inside the central pivot range (indecision)")
    if np.isfinite(rsi_val):
        if rsi_val > 55:
            score += 1
        elif rsi_val < 45:
            score -= 1
        notes.append(f"RSI {rsi_val:.0f}")
    label = ("Bullish" if score >= 3 else "Mildly bullish" if score >= 1 else
             "Bearish" if score <= -3 else "Mildly bearish" if score <= -1 else "Neutral")
    return score, label, notes


def add_intraday_indicators(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["vwap"] = session_vwap(out)
    out["ema9"], out["ema21"] = ind.ema(out["Close"], 9), ind.ema(out["Close"], 21)
    out["rsi14"] = ind.rsi(out["Close"])
    return out
