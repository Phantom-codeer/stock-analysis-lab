"""One stock in depth: today, the outlook scorecard, the chart, its trend, its past and what moves it."""
from __future__ import annotations

import numpy as np
import pandas as pd

from lib import analysis, data, history, trend
from lib.universe import COMPANY_SECTORS, GLOBAL_CUES, base_symbol, display_name, is_index

from pages.common import CANDLES, BadRequest, NotFound, clean, columns, dates, heading, prices

SPANS = {"3M": 63, "6M": 126, "1Y": 252, "2Y": 504, "5Y": 1260, "10Y": 2520}
LAYERS = {"volume": "Volume", "sma20": "sma20", "sma50": "sma50", "sma200": "sma200", "upper": "bb_upper", "lower": "bb_lower",
          "supertrend": "supertrend", "rsi": "rsi14", "macd": "macd", "signal": "signal", "hist": "hist"}


def frame(symbol: str) -> pd.DataFrame:
    prices(symbol, least=30)
    return analysis.daily_with_indicators(symbol, "10y")


def levels(df: pd.DataFrame) -> list[dict]:
    return [{"level": r.level, "kind": r.kind, "touches": r.touches, "last": r.last_touch, "distance": r.distance_pct}
            for r in trend.support_resistance(df).itertuples()]


def stock(symbol: str) -> dict:
    df = frame(symbol)
    prof = analysis.profile(symbol)
    last = df.iloc[-1]
    price, chg, chg_pct = data.day_change(df)
    prev = float(df["Close"].iloc[-2])
    atr_pct = float(last["atr14"]) / prev * 100
    span = float(last["high_252"] - last["low_252"])
    tr = trend.analyze_trend(df.tail(600))
    recent = df["Close"].tail(120)
    fitted = tr.fitted.reindex(recent.index) if tr.fitted is not None else pd.Series(np.nan, index=recent.index)
    return clean({
        **heading(symbol, df), "sector": prof["sector"] or COMPANY_SECTORS.get(base_symbol(symbol), ""), "industry": prof["industry"], "change": chg,
        "today": {"low": last["Low"], "high": last["High"], "gap": (float(last["Open"]) / prev - 1) * 100, "typical": atr_pct,
                  "vsTypical": abs(chg_pct) / atr_pct if atr_pct > 0 else np.nan,
                  "volume": last["Volume"] / last["avg_vol20"] if last["Volume"] > 0 and last["avg_vol20"] > 0 else np.nan,
                  "low52": last["low_252"], "high52": last["high_252"],
                  "place52": (price - last["low_252"]) / span * 100 if span > 0 else np.nan},
        "trend": {"score": tr.score, "label": tr.label, "age": tr.age_days, "since": tr.since,
                  "slope": tr.slope_annual * 100, "fit": tr.r2, "adx": tr.adx, "parts": tr.components,
                  "line": {"date": dates(recent.index), "close": recent.round(2).tolist(),
                           "fitted": [None if pd.isna(v) else round(float(v), 2) for v in fitted]},
                  "levels": levels(df)},
        "facts": None if is_index(symbol) or not prof["info"] else fundamentals(prof["info"], price),
    })


def fundamentals(f: dict, price: float) -> dict:
    def share(key: str) -> float:
        return f[key] * 100 if key in f else np.nan

    rows = [
        ("Market cap", f.get("market_cap"), "crore", "Company size."),
        ("P/E, last 12 months", f.get("pe"), "x1", "Price ÷ the last 12 months' earnings per share. Compare within the sector."),
        ("P/E, expected", f.get("forward_pe"), "x1", "Price ÷ the earnings analysts expect."),
        ("Price to book", f.get("pb"), "x2", "Price ÷ book value per share."),
        ("Return on equity", share("roe"), "share1", "Profit earned on shareholders' money. Above 15% is good."),
        ("Debt to equity", f["debt_to_equity"] / 100 if "debt_to_equity" in f else None, "x2", "Borrowing relative to equity."),
        ("Profit margin", share("profit_margin"), "share1", "Net profit per ₹100 of sales."),
        ("Revenue growth", share("revenue_growth"), "move1", "Latest quarter against a year ago."),
        ("Earnings growth", share("earnings_growth"), "move1", "Latest quarter against a year ago."),
        ("Dividend yield", f.get("dividend_yield"), "share2", "Yearly dividend ÷ price."),
        ("Beta", f.get("beta"), "x2", "Sensitivity to the market. 1.2 moves about 20% more than the market."),
    ]
    out = {"rows": [{"name": n, "value": v, "kind": k, "note": note} for n, v, k, note in rows], "about": f.get("summary"),
           "analysts": None}
    if "target_mean" in f:
        out["analysts"] = {"mean": f["target_mean"], "low": f.get("target_low"), "high": f.get("target_high"),
                           "count": f.get("analysts"), "view": str(f.get("recommendation", "n/a")).replace("_", " "),
                           "upside": (f["target_mean"] / price - 1) * 100}
    return out


def outlook(symbol: str) -> dict:
    """The five-part scorecard. Slow the first time: it trains the model and reads the news."""
    prices(symbol, least=60)
    out = analysis.outlook(symbol)
    if not out:
        raise NotFound(symbol)
    rep = out["model"]
    return clean({"score": out["score"], "label": out["label"], "parts": out["table"].to_dict("records"),
                  "chanceUp": rep.p_final if rep.ok else None, "baseRate": rep.base_rate if rep.ok else None,
                  "verdict": rep.verdict if rep.ok else rep.message})


def chart(symbol: str, span: str = "1Y") -> dict:
    if span not in SPANS:
        raise BadRequest("Pick a period from 3M to 10Y.")
    df = frame(symbol)
    view = df.tail(SPANS[span])
    return clean({"date": dates(view.index), **columns(view, {**CANDLES, **LAYERS}), "levels": levels(df)})


def past(symbol: str) -> dict:
    close = frame(symbol)["Close"]
    gains, losses = history.biggest_moves(close.tail(1260), 5)
    season = history.seasonality(close)
    months = history.monthly_returns(close)
    return clean({
        "periods": history.period_returns(close).to_dict("records"), "days": history.daily_stats(close.tail(252)),
        "gains": gains.to_dict("records"), "losses": losses.to_dict("records"),
        "date": dates(close.index), "close": close.round(2).tolist(), "below": history.drawdown_series(close).round(2).tolist(),
        "falls": history.drawdowns(close).to_dict("records"),
        "months": [{"year": int(year), "values": row.tolist()} for year, row in months.iterrows()],
        "season": [{"month": m, "avg": r.avg_pct, "positive": r.pct_positive, "years": r.years} for m, r in season.iterrows()],
    })


def swings(symbol: str, size: float = 10) -> dict:
    """Rallies and falls of at least `size` percent, measured from close to close."""
    if not 5 <= size <= 25:
        raise BadRequest("Pick a swing size between 5% and 25%.")
    legs = history.zigzag(frame(symbol)["Close"], size / 100)
    if legs.empty:
        return {"size": size, "legs": [], "stats": None}
    return clean({"size": size, "legs": legs.iloc[::-1].to_dict("records"), "stats": history.swing_stats(legs)})


def drivers(symbol: str) -> dict:
    """How closely daily returns follow Nifty, the sector, the rupee, oil, gold, US yields and the S&P 500."""
    df = frame(symbol)
    sector_index = analysis.profile(symbol)["sector_index"]
    factors = {"Nifty 50": "^NSEI"}
    if sector_index and sector_index != symbol:
        factors[f"Sector: {display_name(sector_index)}"] = sector_index
    factors.update({"US dollar in rupees": GLOBAL_CUES["USD/INR"], "Brent crude": GLOBAL_CUES["Brent crude ($)"],
                    "Gold": GLOBAL_CUES["Gold ($)"], "US 10-year yield": GLOBAL_CUES["US 10Y yield (%)"],
                    "S&P 500, night before": "^GSPC"})
    own = df["Close"].tail(504).pct_change()
    rows = []
    for name, sym in factors.items():
        if sym == symbol:
            continue
        other = data.history(sym, "3y")
        if other.empty:
            continue
        moves = other["Close"].pct_change()
        if "night before" in name:  # the US closes after India, so today's Indian move reacts to yesterday's US move
            moves.index = moves.index + pd.Timedelta(days=1)
            moves = moves.reindex(own.index, method="ffill", limit=3)
        both = pd.concat([own, moves.reindex(own.index)], axis=1).dropna()
        if len(both) < 60:
            continue
        beta = np.cov(both.iloc[:, 0], both.iloc[:, 1])[0, 1] / np.var(both.iloc[:, 1], ddof=1)
        rows.append({"name": name, "correlation": both.corr().iloc[0, 1], "beta": beta})
    rolling = None
    if symbol != "^NSEI":
        nifty = data.history("^NSEI", "5y")["Close"].pct_change()
        # Pair the days first: one missing day would otherwise blank the next 60 windows.
        pair = pd.concat([df["Close"].pct_change(), nifty.reindex(df.index)], axis=1).dropna()
        line = pair.iloc[:, 0].rolling(60).corr(pair.iloc[:, 1]).dropna().tail(750)
        rolling = {"date": dates(line.index), "value": [None if pd.isna(v) else round(float(v), 3) for v in line]}
    return clean({"factors": rows, "rolling": rolling})
