"""Technical indicators written with plain pandas, so every formula is visible and testable.

Conventions: inputs are pandas Series/DataFrames indexed by time, outputs keep the same index.
Wilder smoothing (RSI, ATR, ADX) is an EMA with alpha = 1/period.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def _wilder(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    """Relative Strength Index, 0-100. Above 70 = overbought, below 30 = oversold."""
    delta = close.diff()
    gain = _wilder(delta.clip(lower=0), n)
    loss = _wilder(-delta.clip(upper=0), n)
    rs = gain / loss.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    return out.where(loss != 0, 100.0).where(gain.notna())


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    line = ema(close, fast) - ema(close, slow)
    sig = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return pd.DataFrame({"macd": line, "signal": sig, "hist": line - sig})


def bollinger(close: pd.Series, n: int = 20, k: float = 2.0) -> pd.DataFrame:
    mid = sma(close, n)
    sd = close.rolling(n, min_periods=n).std(ddof=0)
    upper, lower = mid + k * sd, mid - k * sd
    pct_b = (close - lower) / (upper - lower)
    return pd.DataFrame({"bb_mid": mid, "bb_upper": upper, "bb_lower": lower, "bb_pctb": pct_b})


def true_range(df: pd.DataFrame) -> pd.Series:
    prev_close = df["Close"].shift()
    return pd.concat([df["High"] - df["Low"],
                      (df["High"] - prev_close).abs(),
                      (df["Low"] - prev_close).abs()], axis=1).max(axis=1)


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    """Average True Range: the typical daily move in rupees."""
    return _wilder(true_range(df), n)


def adx(df: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    """ADX measures trend strength (above 25 = trending); +DI vs -DI gives its direction."""
    up = df["High"].diff()
    down = -df["Low"].diff()
    plus_dm = pd.Series(np.where((up > down) & (up > 0), up, 0.0), index=df.index)
    minus_dm = pd.Series(np.where((down > up) & (down > 0), down, 0.0), index=df.index)
    tr = _wilder(true_range(df), n)
    plus_di = 100 * _wilder(plus_dm, n) / tr
    minus_di = 100 * _wilder(minus_dm, n) / tr
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return pd.DataFrame({"adx": _wilder(dx, n), "plus_di": plus_di, "minus_di": minus_di})


def obv(df: pd.DataFrame) -> pd.Series:
    direction = np.sign(df["Close"].diff()).fillna(0)
    return (direction * df["Volume"]).cumsum()


def stochastic(df: pd.DataFrame, n: int = 14, d: int = 3) -> pd.DataFrame:
    low_n = df["Low"].rolling(n, min_periods=n).min()
    high_n = df["High"].rolling(n, min_periods=n).max()
    k = 100 * (df["Close"] - low_n) / (high_n - low_n).replace(0, np.nan)
    return pd.DataFrame({"stoch_k": k, "stoch_d": k.rolling(d).mean()})


def supertrend(df: pd.DataFrame, n: int = 10, mult: float = 3.0) -> pd.DataFrame:
    """Supertrend line and direction (+1 up, -1 down), a popular Indian-market trailing stop."""
    hl2 = (df["High"] + df["Low"]) / 2
    a = atr(df, n)
    upper_basic, lower_basic = (hl2 + mult * a).to_numpy(), (hl2 - mult * a).to_numpy()
    close = df["Close"].to_numpy()
    size = len(df)
    upper, lower = np.full(size, np.nan), np.full(size, np.nan)
    direction = np.zeros(size)
    line = np.full(size, np.nan)
    for i in range(size):
        if np.isnan(upper_basic[i]):
            continue
        if i == 0 or np.isnan(upper[i - 1]):
            upper[i], lower[i], direction[i] = upper_basic[i], lower_basic[i], 1
        else:
            upper[i] = upper_basic[i] if (upper_basic[i] < upper[i - 1] or close[i - 1] > upper[i - 1]) else upper[i - 1]
            lower[i] = lower_basic[i] if (lower_basic[i] > lower[i - 1] or close[i - 1] < lower[i - 1]) else lower[i - 1]
            if direction[i - 1] == -1 and close[i] > upper[i - 1]:
                direction[i] = 1
            elif direction[i - 1] == 1 and close[i] < lower[i - 1]:
                direction[i] = -1
            else:
                direction[i] = direction[i - 1]
        line[i] = lower[i] if direction[i] == 1 else upper[i]
    return pd.DataFrame({"supertrend": line, "st_dir": direction}, index=df.index)


def realized_vol(close: pd.Series, n: int = 20, annualize: bool = True) -> pd.Series:
    r = np.log(close).diff()
    vol = r.rolling(n, min_periods=n).std()
    return vol * np.sqrt(252) if annualize else vol


def add_all(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of daily OHLCV with the standard indicator set attached."""
    out = df.copy()
    c = out["Close"]
    for n in (20, 50, 200):
        out[f"sma{n}"] = sma(c, n)
    out["ema9"], out["ema21"] = ema(c, 9), ema(c, 21)
    out["rsi14"] = rsi(c)
    out = out.join(macd(c)).join(bollinger(c)).join(adx(out)).join(supertrend(out))
    out["atr14"] = atr(out)
    out["vol20"] = realized_vol(c, 20)
    out["avg_vol20"] = out["Volume"].rolling(20, min_periods=5).mean()
    out["high_252"] = out["High"].rolling(252, min_periods=20).max()
    out["low_252"] = out["Low"].rolling(252, min_periods=20).min()
    return out
