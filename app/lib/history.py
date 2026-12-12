"""The stock's past ups and downs: returns by period, swing legs, drawdowns, big days, seasonality."""
from __future__ import annotations

import numpy as np
import pandas as pd

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def period_returns(close: pd.Series) -> pd.DataFrame:
    """Simple returns for 1D..1Y, then compound annual growth (CAGR) for 3Y and 5Y."""
    close = close.dropna()
    last = float(close.iloc[-1])
    rows = []
    for label, bars in (("1 day", 1), ("1 week", 5), ("1 month", 21), ("3 months", 63),
                        ("6 months", 126), ("1 year", 252)):
        if len(close) > bars:
            rows.append({"period": label, "return_pct": (last / close.iloc[-1 - bars] - 1) * 100, "kind": "total"})
    year_start = close[close.index.year == close.index[-1].year]
    if len(year_start) > 1:
        prev = close[close.index < year_start.index[0]]
        base = float(prev.iloc[-1]) if len(prev) else float(year_start.iloc[0])
        rows.insert(5, {"period": "Year to date", "return_pct": (last / base - 1) * 100, "kind": "total"})
    for label, years in (("3 years (per year)", 3), ("5 years (per year)", 5)):
        bars = 252 * years
        if len(close) > bars:
            rows.append({"period": label, "return_pct": ((last / close.iloc[-1 - bars]) ** (1 / years) - 1) * 100,
                         "kind": "CAGR"})
    return pd.DataFrame(rows)


def zigzag(close: pd.Series, threshold: float = 0.08) -> pd.DataFrame:
    """Split price history into up and down swings, ignoring moves smaller than `threshold`.

    Each row is a swing leg; the last leg is still running ("ongoing").
    """
    close = close.dropna()
    p = close.to_numpy(dtype=float)
    if len(p) < 3:
        return pd.DataFrame()
    pivots: list[int] = []
    direction, lo_i, hi_i, ext_i = 0, 0, 0, 0
    for i in range(1, len(p)):
        if direction == 0:
            if p[i] < p[lo_i]:
                lo_i = i
            if p[i] > p[hi_i]:
                hi_i = i
            if p[i] / p[lo_i] - 1 >= threshold:
                pivots, direction, ext_i = [lo_i], 1, i
            elif p[i] / p[hi_i] - 1 <= -threshold:
                pivots, direction, ext_i = [hi_i], -1, i
        elif direction == 1:
            if p[i] > p[ext_i]:
                ext_i = i
            elif p[i] / p[ext_i] - 1 <= -threshold:
                pivots.append(ext_i)
                direction, ext_i = -1, i
        else:
            if p[i] < p[ext_i]:
                ext_i = i
            elif p[i] / p[ext_i] - 1 >= threshold:
                pivots.append(ext_i)
                direction, ext_i = 1, i
    if not pivots:
        return pd.DataFrame()
    pivots.append(ext_i)
    rows = []
    for k, (a, b) in enumerate(zip(pivots[:-1], pivots[1:])):
        rows.append({
            "direction": "Up" if p[b] > p[a] else "Down",
            "start": close.index[a], "end": close.index[b],
            "start_price": p[a], "end_price": p[b],
            "change_pct": (p[b] / p[a] - 1) * 100,
            "trading_days": b - a,
            "ongoing": k == len(pivots) - 2,
        })
    return pd.DataFrame(rows)


def swing_stats(legs: pd.DataFrame) -> dict:
    """Average size and length of completed up and down swings."""
    done = legs[~legs["ongoing"]] if not legs.empty else legs
    out = {}
    for d in ("Up", "Down"):
        part = done[done["direction"] == d] if not done.empty else done
        out[d] = {
            "count": int(len(part)),
            "avg_pct": float(part["change_pct"].mean()) if len(part) else float("nan"),
            "median_pct": float(part["change_pct"].median()) if len(part) else float("nan"),
            "avg_days": float(part["trading_days"].mean()) if len(part) else float("nan"),
        }
    return out


def drawdowns(close: pd.Series, top: int = 5) -> pd.DataFrame:
    """The deepest falls from a peak: when they started, bottomed and recovered."""
    close = close.dropna()
    dd = close / close.cummax() - 1
    group = (dd == 0).cumsum()
    rows = []
    groups = list(dd.groupby(group))
    for gi, (_, seg) in enumerate(groups):
        if seg.min() >= 0:
            continue
        trough = seg.idxmin()
        recovered = gi + 1 < len(groups)
        rows.append({
            "peak": seg.index[0], "trough": trough,
            "recovered": groups[gi + 1][1].index[0] if recovered else pd.NaT,
            "depth_pct": float(seg.min()) * 100,
            "days_to_bottom": int(close.index.get_loc(trough) - close.index.get_loc(seg.index[0])),
            "days_to_recover": int(close.index.get_loc(groups[gi + 1][1].index[0]) - close.index.get_loc(trough))
            if recovered else None,
        })
    out = pd.DataFrame(rows)
    return out.sort_values("depth_pct").head(top).reset_index(drop=True) if not out.empty else out


def drawdown_series(close: pd.Series) -> pd.Series:
    return (close / close.cummax() - 1) * 100


def biggest_moves(close: pd.Series, n: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Largest one-day gains and losses."""
    chg = close.pct_change().dropna() * 100
    frame = pd.DataFrame({"date": chg.index, "close": close.reindex(chg.index).to_numpy(), "change_pct": chg.to_numpy()})
    return (frame.nlargest(n, "change_pct").reset_index(drop=True),
            frame.nsmallest(n, "change_pct").reset_index(drop=True))


def monthly_returns(close: pd.Series) -> pd.DataFrame:
    """Year x month table of monthly % returns."""
    monthly = close.resample("ME").last().pct_change().dropna() * 100
    table = pd.DataFrame({"year": monthly.index.year, "month": monthly.index.month, "ret": monthly.to_numpy()})
    pivot = table.pivot(index="year", columns="month", values="ret").reindex(columns=range(1, 13))
    pivot.columns = MONTHS
    return pivot.sort_index(ascending=False)


def seasonality(close: pd.Series) -> pd.DataFrame:
    """For each calendar month: average return and how often it was positive."""
    monthly = close.resample("ME").last().pct_change().dropna() * 100
    grouped = monthly.groupby(monthly.index.month)
    out = pd.DataFrame({"avg_pct": grouped.mean(), "pct_positive": grouped.apply(lambda s: (s > 0).mean() * 100),
                        "years": grouped.size()}).reindex(range(1, 13))
    out.index = MONTHS
    return out


def daily_stats(close: pd.Series) -> dict:
    r = close.pct_change().dropna()
    if r.empty:
        return {}
    return {"pct_up_days": float((r > 0).mean() * 100), "avg_up_day": float(r[r > 0].mean() * 100),
            "avg_down_day": float(r[r < 0].mean() * 100), "days": int(len(r)),
            "streak": _current_streak(r)}


def _current_streak(r: pd.Series) -> int:
    """Consecutive up (+) or down (-) closes up to today."""
    signs = np.sign(r.to_numpy())[::-1]
    if not len(signs) or signs[0] == 0:
        return 0
    n = 0
    for s in signs:
        if s != signs[0]:
            break
        n += 1
    return int(n * signs[0])
