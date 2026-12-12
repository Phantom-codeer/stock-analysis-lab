"""Trend detection: is the stock in an uptrend, a downtrend, or going sideways - and since when?

The trend score runs from -100 (strong downtrend) to +100 (strong uptrend) and adds up five
independent pieces of evidence, each with a fixed maximum so no single indicator dominates:

    Moving-average stack   +/-30   price vs 20/50/200-day averages, and how the averages are ordered
    Price slope (60 days)  +/-25   slope of a straight line fitted to log price, weighted by how straight (R^2)
    ADX direction          +/-20   trend strength (ADX) signed by direction (+DI vs -DI)
    Swing structure        +/-15   higher highs + higher lows (up) or lower highs + lower lows (down)
    3-month momentum       +/-10   63-day return
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from lib import indicators as ind

LABELS = [(50, "Strong uptrend"), (20, "Uptrend"), (-20, "Sideways / no clear trend"),
          (-50, "Downtrend"), (-101, "Strong downtrend")]


def label_for(score: float) -> str:
    for cutoff, label in LABELS:
        if score >= cutoff:
            return label
    return LABELS[-1][1]


@dataclass
class TrendResult:
    score: float
    label: str
    components: list[dict] = field(default_factory=list)
    age_days: int = 0
    since: pd.Timestamp | None = None
    slope_annual: float = float("nan")
    r2: float = float("nan")
    adx: float = float("nan")
    fitted: pd.Series | None = None


def linear_trend(close: pd.Series, window: int = 60) -> tuple[float, float, pd.Series]:
    """Fit log(price) = a + b*t over the last `window` bars.

    Returns (annualised growth implied by the slope, R^2 of the fit, fitted price line).
    """
    tail = close.dropna().tail(window)
    if len(tail) < 10:
        return float("nan"), float("nan"), pd.Series(dtype=float)
    y = np.log(tail.to_numpy(dtype=float))
    x = np.arange(len(y))
    slope, intercept = np.polyfit(x, y, 1)
    fitted = slope * x + intercept
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - float(((y - fitted) ** 2).sum()) / ss_tot if ss_tot > 0 else 0.0
    return float(np.exp(slope * 252) - 1), r2, pd.Series(np.exp(fitted), index=tail.index)


def swing_points(df: pd.DataFrame, order: int = 5) -> tuple[pd.Series, pd.Series]:
    """Swing highs/lows: bars whose high (low) is the extreme of the surrounding 2*order+1 bars."""
    win = 2 * order + 1
    highs = df["High"][df["High"] == df["High"].rolling(win, center=True).max()]
    lows = df["Low"][df["Low"] == df["Low"].rolling(win, center=True).min()]
    return highs, lows


def trend_age(close: pd.Series, average: pd.Series, tolerance: int = 2) -> tuple[int, pd.Timestamp | None]:
    """Trading days the price has stayed on the same side of `average`.

    Up to `tolerance` consecutive days on the other side are forgiven (whipsaws).
    """
    side = np.sign((close - average).dropna())
    if side.empty:
        return 0, None
    values = side.to_numpy()
    current, age, opposite_run = values[-1], 0, 0
    for v in values[::-1]:
        if v == current or v == 0:
            opposite_run = 0
        else:
            opposite_run += 1
            if opposite_run > tolerance:
                age -= opposite_run - 1
                break
        age += 1
    age = max(age, 1)
    return age, side.index[-age]


def analyze_trend(df: pd.DataFrame) -> TrendResult:
    """Score the trend of daily OHLCV data (needs ~60+ bars; 200+ for the full score)."""
    data = df if "sma50" in df.columns else ind.add_all(df)
    if len(data) < 30:
        return TrendResult(0.0, "Not enough data")
    last = data.iloc[-1]
    close = float(last["Close"])
    comps: list[dict] = []

    # 1. Moving-average stack (+/-30)
    pts, notes = 0.0, []
    checks = [("sma20", 5, "price vs 20-day avg"), ("sma50", 7, "price vs 50-day avg"),
              ("sma200", 8, "price vs 200-day avg")]
    for col, weight, text in checks:
        if pd.notna(last[col]):
            above = close > last[col]
            pts += weight if above else -weight
            notes.append(f"{'above' if above else 'below'} {col[3:]}-day")
    for fast, slow, weight in (("sma20", "sma50", 5), ("sma50", "sma200", 5)):
        if pd.notna(last[fast]) and pd.notna(last[slow]):
            pts += weight if last[fast] > last[slow] else -weight
    if pd.notna(last["sma50"]) and pd.notna(last["sma200"]):
        notes.append("golden-cross state (50>200)" if last["sma50"] > last["sma200"] else "death-cross state (50<200)")
    comps.append({"part": "Moving-average stack", "points": pts, "max": 30, "detail": ", ".join(notes)})

    # 2. Regression slope over 60 bars (+/-25)
    slope_ann, r2, fitted = linear_trend(data["Close"], 60)
    if np.isfinite(slope_ann):
        pts = 25 * np.tanh(slope_ann / 0.5) * (0.5 + 0.5 * max(r2, 0))
        detail = f"line through the last 60 days points to {slope_ann:+.0%} a year (fit R² {r2:.2f})"
    else:
        pts, detail = 0.0, "not enough data"
    comps.append({"part": "Price slope (60 days)", "points": pts, "max": 25, "detail": detail})

    # 3. ADX signed by direction (+/-20)
    adx_val = float(last["adx"]) if pd.notna(last["adx"]) else float("nan")
    if np.isfinite(adx_val):
        sign = 1 if last["plus_di"] > last["minus_di"] else -1
        pts = sign * 20 * min(adx_val, 50) / 50
        strength = "strong" if adx_val >= 25 else "weak" if adx_val < 20 else "moderate"
        detail = f"ADX {adx_val:.0f} ({strength}), {'+DI above -DI' if sign > 0 else '-DI above +DI'}"
    else:
        pts, detail = 0.0, "not enough data"
    comps.append({"part": "ADX direction", "points": pts, "max": 20, "detail": detail})

    # 4. Swing structure (+/-15)
    highs, lows = swing_points(data.tail(250))
    if len(highs) >= 2 and len(lows) >= 2:
        hh, hl = highs.iloc[-1] > highs.iloc[-2], lows.iloc[-1] > lows.iloc[-2]
        if hh and hl:
            pts, detail = 15.0, "higher highs and higher lows"
        elif not hh and not hl:
            pts, detail = -15.0, "lower highs and lower lows"
        elif hl:
            pts, detail = 5.0, "higher lows but a lower high (range tightening)"
        else:
            pts, detail = -5.0, "higher high but a lower low (widening swings)"
    else:
        pts, detail = 0.0, "not enough swings yet"
    comps.append({"part": "Swing structure", "points": pts, "max": 15, "detail": detail})

    # 5. 3-month momentum (+/-10)
    if len(data) > 63:
        ret63 = close / float(data["Close"].iloc[-64]) - 1
        pts, detail = 10 * np.tanh(ret63 / 0.15), f"{ret63:+.1%} over 3 months"
    else:
        pts, detail = 0.0, "not enough data"
    comps.append({"part": "3-month momentum", "points": pts, "max": 10, "detail": detail})

    for c in comps:
        c["points"] = float(c["points"])
    score = float(np.clip(sum(c["points"] for c in comps), -100, 100))
    ref = data["sma50"] if data["sma50"].notna().sum() > 5 else data["sma20"]
    age, since = trend_age(data["Close"], ref)
    return TrendResult(score=score, label=label_for(score), components=comps, age_days=age, since=since,
                       slope_annual=slope_ann, r2=r2, adx=adx_val, fitted=fitted)


def support_resistance(df: pd.DataFrame, lookback: int = 250, order: int = 5, max_levels: int = 3) -> pd.DataFrame:
    """Price zones where the stock turned before, grouped when they sit within ~half an ATR."""
    data = df.tail(lookback)
    if len(data) < 2 * order + 5:
        return pd.DataFrame(columns=["level", "kind", "touches", "last_touch", "distance_pct"])
    highs, lows = swing_points(data, order)
    points = pd.concat([highs, lows]).sort_values()
    close = float(df["Close"].iloc[-1])
    width = float(ind.atr(df).iloc[-1]) * 0.5 if len(df) > 15 else close * 0.01
    width = max(width, close * 0.004)

    clusters: list[list[tuple[pd.Timestamp, float]]] = []
    for when, price in points.items():
        if clusters and price - np.mean([p for _, p in clusters[-1]]) <= width:
            clusters[-1].append((when, price))
        else:
            clusters.append([(when, price)])
    rows = []
    for cl in clusters:
        level = float(np.mean([p for _, p in cl]))
        rows.append({"level": level, "touches": len(cl), "last_touch": max(w for w, _ in cl),
                     "kind": "support" if level < close else "resistance",
                     "distance_pct": (level / close - 1) * 100})
    levels = pd.DataFrame(rows)
    sup = levels[levels.kind == "support"].sort_values("level", ascending=False).head(max_levels)
    res = levels[levels.kind == "resistance"].sort_values("level").head(max_levels)
    return pd.concat([res.iloc[::-1], sup]).reset_index(drop=True)
