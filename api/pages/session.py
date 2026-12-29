"""Intraday: the latest session with VWAP, opening range, pivots and the chance of touching each level."""
from __future__ import annotations

import numpy as np
import pandas as pd

from lib import analysis, data, intraday as intra

from pages.common import CANDLES, BadRequest, NotFound, clean, columns, heading, now_ist, prices


def session(symbol: str, interval: str = "5m", minutes: int = 15, sessions: int = 1) -> dict:
    if interval not in ("1m", "5m", "15m") or minutes not in (15, 30) or sessions not in (1, 2, 3):
        raise BadRequest("Pick a candle size, opening range and number of sessions from the list.")
    daily = prices(symbol, "2y", least=30)
    raw = data.history(symbol, "5d" if interval == "1m" else "1mo", interval)
    if len(raw) < 5:
        raise NotFound(f"{symbol} in {interval} candles")
    df = intra.add_intraday_indicators(raw)
    today = intra.last_session(df)
    day, last, spot = today.index[0].normalize(), today.iloc[-1], float(today["Close"].iloc[-1])
    prev = daily[daily.index < day]
    prev_close = float(prev["Close"].iloc[-1]) if len(prev) else float(today["Open"].iloc[0])

    now = now_ist()
    live = day.date() == now.date() and intra.minutes_left(now) > 0 and now.weekday() < 5
    left = intra.minutes_left(now) if live else intra.SESSION_MINUTES
    # While the market is open the pivots come from yesterday; after the close they are the next session's.
    base = (prev.iloc[-1] if len(prev) else today.iloc[0]) if live else {
        "High": today["High"].max(), "Low": today["Low"].min(), "Close": spot}
    piv = intra.pivots(float(base["High"]), float(base["Low"]), float(base["Close"]))
    vwap, orb, rvol = float(last["vwap"]), intra.opening_range(today, minutes), intra.relative_volume(df)
    score, label, notes = intra.intraday_bias(spot, vwap, orb, float(last["ema9"]), float(last["ema21"]), piv["cpr"],
                                              float(last["rsi14"]))
    vol = intra.parkinson_daily_vol(daily)
    sd = vol * np.sqrt(left / intra.SESSION_MINUTES)

    groups = [("Pivot", piv["classic"]), ("Camarilla", piv["camarilla"]),
              ("Central range", {"top": piv["cpr"]["TC"], "bottom": piv["cpr"]["BC"]})]
    if np.isfinite(orb[0]):
        groups.append(("Opening range", {"high": orb[0], "low": orb[1]}))
    levels = [{"group": g, "name": "" if n == "Pivot" else n, "price": p, "distance": (p / spot - 1) * 100,
               "touch": intra.touch_probability(spot, p, vol, left)} for g, group in groups for n, p in group.items()]
    view = df[df.index.normalize().isin(sorted(df.index.normalize().unique())[-sessions:])]
    return clean({
        **heading(symbol, daily), "live": live, "minutesLeft": left, "sessionDay": day, "lastBar": f"{today.index[-1]:%H:%M}",
        "spot": spot, "dayMove": (spot / prev_close - 1) * 100, "vwap": vwap, "vwapGap": (spot / vwap - 1) * 100,
        "orb": {"minutes": minutes, "high": orb[0], "low": orb[1]}, "relativeVolume": rvol,
        "move": spot * sd, "movePct": sd * 100, "bias": {"score": score, "label": label, "notes": notes},
        "bars": {"date": [t.strftime("%Y-%m-%d %H:%M") for t in view.index],
                 **columns(view, {**CANDLES, "volume": "Volume", "vwap": "vwap", "ema9": "ema9", "ema21": "ema21", "rsi": "rsi14"})},
        "marks": [{"name": k, "price": piv["classic"][k]} for k in ("R2", "R1", "Pivot", "S1", "S2")],
        "levels": sorted(levels, key=lambda r: -r["price"]), "cprWidth": piv["cpr"]["width_pct"],
    })
