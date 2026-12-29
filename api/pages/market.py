"""Market pulse and the trend scanner: the two pages about many symbols at once."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from lib import analysis, data, indicators as ind, trend
from lib.universe import (COMPANY_NAMES, COMPANY_SECTORS, GLOBAL_CUES, INDICES, LARGE_CAPS, SECTOR_INDICES, base_symbol,
                          normalize_symbol)

from pages.common import CANDLES, BadRequest, NotFound, clean, columns, dates, market_open, pct_change

PERIODS = {"1 day": 1, "1 week": 5, "1 month": 21, "3 months": 63, "1 year": 250}
MAX_SCAN = 80  # symbols in one visitor's own list


def vix_regime(level: float) -> str:
    return "calm" if level < 13 else "normal" if level < 18 else "nervous" if level < 24 else "fearful"


def breadth(stocks: dict[str, pd.DataFrame]) -> dict:
    moves = [pct_change(df) for df in stocks.values()]

    def above(days: int) -> float:
        side = [df["Close"].iloc[-1] > ind.sma(df["Close"], days).iloc[-1] for df in stocks.values() if len(df) > days]
        return float(np.mean(side) * 100) if side else float("nan")

    return {"up": sum(m > 0 for m in moves), "down": sum(m < 0 for m in moves), "total": len(stocks),
            "above50": above(50), "above200": above(200)}


def overview() -> list:
    """The fetches the home page and the market page share: indices, sectors and large caps."""
    return [lambda: data.batch_history(tuple(INDICES.values()), "1y"),
            lambda: data.batch_history(tuple(SECTOR_INDICES.values()), "1y"),
            lambda: data.batch_history(tuple(f"{s}.NS" for s, _, _ in LARGE_CAPS), "2y")]


def market() -> dict:
    idx, sectors, stocks, world, nifty = data.together(
        *overview(),
        lambda: data.batch_history(tuple(GLOBAL_CUES.values()), "3mo"),
        lambda: analysis.daily_with_indicators("^NSEI", "2y"))
    if nifty.empty or not idx or not stocks:
        raise RuntimeError("Yahoo Finance returned no market data")
    nt = trend.analyze_trend(nifty)
    vix = idx.get("^INDIAVIX")
    vix_last = float(vix["Close"].iloc[-1]) if vix is not None else float("nan")

    rows = [{"symbol": sym, "name": name, "sector": sector, "price": float(df["Close"].iloc[-1]),
             "day": pct_change(df), "month": pct_change(df, 21)}
            for sym, name, sector in LARGE_CAPS if (df := stocks.get(f"{sym}.NS")) is not None and len(df) > 1]
    rows.sort(key=lambda r: r["day"])
    n6 = nifty.tail(126)
    return clean({
        "asOf": nifty.index[-1], "marketOpen": market_open(),
        "indices": [{"name": label, "symbol": sym, "last": last, "change": chg, "day": chg_pct,
                     "spark": idx[sym]["Close"].tail(30).round(2).tolist()}
                    for label, sym in INDICES.items() if sym in idx for last, chg, chg_pct in [data.day_change(idx[sym])]],
        "trend": {"score": nt.score, "label": nt.label, "age": nt.age_days},
        "breadth": breadth(stocks),
        "vix": {"last": vix_last, "regime": vix_regime(vix_last), "dailyMove": vix_last / math.sqrt(252)},
        "periods": list(PERIODS),
        "sectors": [{"name": name, "trend": trend.analyze_trend(sectors[sym]).label if len(sectors[sym]) > 60 else None,
                     "change": [pct_change(sectors[sym], bars) for bars in PERIODS.values()]}
                    for name, sym in SECTOR_INDICES.items() if sym in sectors],
        "gainers": rows[::-1][:6], "losers": rows[:6],
        "world": [{"name": name, "last": float(df["Close"].iloc[-1]), "day": pct_change(df), "week": pct_change(df, 5),
                   "month": pct_change(df, 21), "asOf": df.index[-1], "spark": df["Close"].tail(30).round(4).tolist()}
                  for name, sym in GLOBAL_CUES.items() if (df := world.get(sym)) is not None and not df.empty],
        "nifty": {"date": dates(n6.index), **columns(n6, {**CANDLES, "sma50": "sma50", "sma200": "sma200", "rsi": "rsi14"})},
    })


# ---------- scanner ----------
SCREENS = {
    "strong": ("Strong uptrends", "Trend score 50 or more: price above rising averages, steady slope, higher highs and lows.",
               lambda r: r["score"] >= 50),
    "fresh": ("Fresh uptrends", "Turned up in the last 20 trading days. Earlier in the move, but less proven.",
              lambda r: r["score"] >= 20 and r["age"] <= 20),
    "breakout": ("Near 52-week high", "Within 3% of the 52-week high with volume at least 1.3 times normal: a possible breakout.",
                 lambda r: r["fromHigh"] >= -3 and r["volume"] >= 1.3),
    "pullback": ("Pullback in an uptrend", "Above the 200-day average but dipped, with RSI under 45. The classic buy-the-dip "
                                           "setup, and sometimes the start of a reversal.",
                 lambda r: r["above200"] and r["score"] > 0 and r["rsi"] < 45),
    "oversold": ("Oversold", "RSI under 30: sold hard recently. Bounces are common, but so are further falls.",
                 lambda r: r["rsi"] < 30),
    "down": ("Downtrends", "Trend score of −20 or lower. Avoid buying, or treat as hedge candidates in F&O.",
             lambda r: r["score"] <= -20),
}
OWN_LIST = "IRCTC, TATAPOWER, DMART, PIDILITIND, POLYCAB, DIXON, BSE, CDSL, ZYDUSLIFE, VBL"


def scan(text: str = "", exchange: str = "NSE") -> dict:
    """Trend, momentum and breakout signals for the large caps, or for a visitor's own list of symbols."""
    if text.strip():
        symbols = tuple(dict.fromkeys(normalize_symbol(s, exchange) for s in text.replace("\n", ",").split(",") if s.strip()))
        if len(symbols) > MAX_SCAN:
            raise BadRequest(f"Scan up to {MAX_SCAN} symbols at a time.")
    else:
        symbols = tuple(f"{s}.NS" for s, _, _ in LARGE_CAPS)
    frames = data.batch_history(symbols, "2y")
    rows, skipped = [], []
    for sym in symbols:
        df = frames.get(sym)
        if df is None or len(df) < 60:
            skipped.append(base_symbol(sym))
            continue
        d = ind.add_all(df)
        last, tr, base = d.iloc[-1], trend.analyze_trend(d), base_symbol(sym)
        close = float(last["Close"])
        row = {"symbol": base, "id": base if sym.endswith(".NS") else sym, "name": COMPANY_NAMES.get(base, base),
               "sector": COMPANY_SECTORS.get(base, ""), "price": close, "day": pct_change(d), "week": pct_change(d, 5),
               "month": pct_change(d, 21), "quarter": pct_change(d, 63), "score": tr.score, "trend": tr.label,
               "age": tr.age_days, "rsi": float(last["rsi14"]), "fromHigh": (close / float(last["high_252"]) - 1) * 100,
               "volume": float(last["Volume"] / last["avg_vol20"]) if last["avg_vol20"] > 0 else float("nan"),
               "above200": bool(pd.notna(last["sma200"]) and close > last["sma200"])}
        row["screens"] = [key for key, (_, _, test) in SCREENS.items() if test(row)]
        rows.append(row)
    if not rows:
        raise NotFound("these symbols")
    rows.sort(key=lambda r: -r["score"])
    return clean({
        "asOf": max(frames[s].index[-1] for s in frames), "rows": rows, "skipped": skipped, "ownList": OWN_LIST,
        "universe": len(LARGE_CAPS), "uptrends": sum(r["score"] >= 20 for r in rows),
        "downtrends": sum(r["score"] <= -20 for r in rows), "above200": float(np.mean([r["above200"] for r in rows]) * 100),
        "screens": [{"id": key, "name": name, "help": text_} for key, (name, text_, _) in SCREENS.items()],
    })
