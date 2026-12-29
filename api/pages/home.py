"""The home page: today's market, the strongest trends and one worked example per tool."""
from __future__ import annotations

import math

from lib import analysis, data, indicators as ind, intraday as intra, montecarlo as mc, risk, trend
from lib.universe import COMPANY_NAMES, COMPANY_SECTORS, INDICES, LARGE_CAPS, SECTOR_INDICES, base_symbol, display_name

from pages.common import clean, heading, market_open, pct_change, prices, simulation
from pages.market import breadth, overview, vix_regime

SHOWCASE = "RELIANCE.NS"
TARGETS = [10.0, 20.0, 30.0, 40.0, -10.0, -20.0]
HORIZON = 126  # trading days, about six months


def home() -> dict:
    # The last three only fill the cache for the worked examples further down.
    idx, sectors, stocks, *_ = data.together(
        *overview(),
        lambda: analysis.trend_of("^NSEI"), lambda: analysis.model(SHOWCASE, 20), lambda: data.history(SHOWCASE, "5d", "5m"))
    nifty = idx.get("^NSEI")
    if nifty is None or not stocks:
        raise RuntimeError("Yahoo Finance returned no market data")
    vix = idx.get("^INDIAVIX")
    vix_last = float(vix["Close"].iloc[-1]) if vix is not None else float("nan")
    nt = analysis.trend_of("^NSEI") or trend.analyze_trend(nifty)

    rows = []
    for sym, name, sector in LARGE_CAPS:
        df = stocks.get(f"{sym}.NS")
        if df is None or len(df) < 60:
            continue
        tr = trend.analyze_trend(ind.add_all(df))
        rows.append({"symbol": sym, "name": name, "sector": sector, "price": float(df["Close"].iloc[-1]),
                     "day": pct_change(df), "month": pct_change(df, 21), "score": tr.score, "trend": tr.label,
                     "spark": df["Close"].tail(63).round(2).tolist()})
    by_day = sorted(rows, key=lambda r: r["day"])
    slim = ("symbol", "name", "price", "day")
    return clean({
        "asOf": nifty.index[-1], "marketOpen": market_open(),
        "indices": [{"name": label, "symbol": sym, "last": float(idx[sym]["Close"].iloc[-1]), "day": pct_change(idx[sym]),
                     "spark": idx[sym]["Close"].tail(63).round(2).tolist()} for label, sym in INDICES.items() if sym in idx],
        "nifty": {"candles": [[d.strftime("%Y-%m-%d"), *map(float, c)] for d, c in
                              zip(nifty.index[-64:], nifty[["Open", "High", "Low", "Close"]].tail(64).to_numpy())],
                  "trend": {"score": nt.score, "label": nt.label, "age": nt.age_days}},
        "breadth": breadth(stocks),
        "vix": {"last": vix_last, "regime": vix_regime(vix_last), "dailyMove": vix_last / math.sqrt(252)},
        "sectors": sorted(({"name": n, "day": pct_change(sectors[s])} for n, s in SECTOR_INDICES.items() if s in sectors),
                          key=lambda r: -r["day"]),
        "gainers": [{k: r[k] for k in slim} for r in by_day[::-1][:5]],
        "losers": [{k: r[k] for k in slim} for r in by_day[:5]],
        "tape": [{k: r[k] for k in slim} for r in rows],
        "strongest": sorted(rows, key=lambda r: -r["score"])[:6],
        "uptrends": sum(r["score"] >= 20 for r in rows), "scanned": len(rows),
        "trade": trade(SHOWCASE), "session": session(SHOWCASE), "odds": odds(SHOWCASE),
    })


def trade(symbol: str, capital: float = 500_000, risk_pct: float = 1.0, r_multiple: float = 2.0) -> dict:
    """The Risk page's default plan: 1% risk, stop two average daily moves (ATR) below the close."""
    df = prices(symbol)
    entry = float(df["Close"].iloc[-1])
    stop = entry - 2 * float(ind.atr(df).iloc[-1])
    target = entry + r_multiple * (entry - stop)
    pos = risk.position_size(capital, risk_pct, entry, stop)
    first = mc.target_before_stop(simulation(symbol, df, 21), target, stop)
    return {"symbol": base_symbol(symbol), "name": display_name(symbol), "capital": capital, "riskPct": risk_pct,
            "entry": entry, "stop": stop, "target": target, "qty": pos["qty"], "maxLoss": pos["max_loss"],
            "deployed": pos["position_value"], "targetFirst": first["p_target_first"],
            "stopFirst": first["p_stop_first"], "neither": first["p_neither"]}


def session(symbol: str) -> dict:
    """The latest session in 5-minute bars with VWAP and the first-15-minute range."""
    bars = data.history(symbol, "5d", "5m")
    if bars.empty:
        return {}
    day = intra.last_session(intra.add_intraday_indicators(bars))
    hi, lo = intra.opening_range(day)
    return {"symbol": base_symbol(symbol), "name": display_name(symbol), "date": day.index[-1].normalize(),
            "bars": [[t.strftime("%H:%M"), float(c), float(v)] for t, c, v in zip(day.index, day["Close"], day["vwap"])],
            "rangeHigh": hi, "rangeLow": lo}


def odds(symbol: str) -> dict:
    """Chance of being higher in 20 trading days, and of touching each target within six months."""
    df = prices(symbol)
    rep = analysis.model(symbol, 20)
    sim = simulation(symbol, df, HORIZON)
    fan = mc.fan(sim).iloc[::6].reset_index()
    tr = trend.analyze_trend(df.tail(600))
    base = base_symbol(symbol)
    return clean({
        **heading(symbol, df), "name": COMPANY_NAMES.get(base) or analysis.profile(symbol)["name"],
        "sector": COMPANY_SECTORS.get(base, ""),
        "chanceUp": rep.p_final if rep.ok else None, "baseRate": rep.base_rate if rep.ok else None,
        "auc": rep.auc if rep.ok else None, "testDays": rep.n_test_rows if rep.ok else None,
        "trend": {"score": tr.score, "label": tr.label, "age": tr.age_days},
        "targets": [{"move": r.move_pct, "price": r.price, "chance": r.p_touch} for r in mc.target_table(sim, TARGETS).itertuples()],
        "history": df["Close"].tail(90).round(2).tolist(),
        "fan": [{"day": int(r["index"]), **{k: r[k] for k in ("p5", "p25", "p50", "p75", "p95")}} for _, r in fan.iterrows()],
    })
