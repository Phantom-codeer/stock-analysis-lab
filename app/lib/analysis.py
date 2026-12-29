"""Cached, symbol-level building blocks shared by several pages."""
from __future__ import annotations

import pandas as pd

from lib import data, indicators as ind, news, probability as prob, scorecard, trend
from lib.cache import cached
from lib.universe import COMPANY_NAMES, YAHOO_SECTOR_TO_INDEX, base_symbol, display_name, is_index

NIFTY, VIX = "^NSEI", "^INDIAVIX"


def daily(symbol: str, period: str = "10y") -> pd.DataFrame:
    return data.history(symbol, period, "1d")


def daily_with_indicators(symbol: str, period: str = "10y") -> pd.DataFrame:
    df = daily(symbol, period)
    if df.empty:
        return df
    out = ind.add_all(df)
    out.attrs = dict(df.attrs)  # where borrowed NSE prices end; pandas may drop it along the way
    return out


def profile(symbol: str) -> dict:
    """Name, sector and matching sector index (empty strings when unknown)."""
    info = {} if is_index(symbol) else data.info(symbol)
    name = info.get("name") or COMPANY_NAMES.get(base_symbol(symbol)) or display_name(symbol)
    sector = info.get("sector", "")
    return {"name": name, "short_name": info.get("short_name", name), "sector": sector,
            "industry": info.get("industry", ""), "sector_index": YAHOO_SECTOR_TO_INDEX.get(sector, ""),
            "info": info}


@cached(ttl=600)
def trend_of(symbol: str) -> trend.TrendResult | None:
    df = daily(symbol, "2y")
    return trend.analyze_trend(df) if len(df) >= 30 else None


@cached(ttl=3600)
def model(symbol: str, horizon: int, threshold: float = 0.0) -> prob.ModelReport:
    df, nifty, vix = data.together(*(lambda s=s: daily(s, "10y") for s in (symbol, NIFTY, VIX)))
    return prob.direction_probability(df, horizon, threshold, market=None if symbol == NIFTY else nifty, vix=vix)


@cached(ttl=3600)
def analogs(symbol: str, horizon: int) -> dict:
    df = daily(symbol, "10y")
    market = None if symbol == NIFTY else daily(NIFTY, "10y")
    return prob.similar_setups(df, horizon, market=market)


@cached(ttl=900)
def stock_headlines(symbol: str) -> pd.DataFrame:
    p = profile(symbol)
    if is_index(symbol):
        return news.market_news()
    return news.stock_news(p["short_name"] or p["name"], base_symbol(symbol), data.yahoo_news(symbol))


@cached(ttl=900)
def sector_headlines(sector: str) -> pd.DataFrame:
    return news.sector_news(sector) if sector else news.to_frame([])


def outlook(symbol: str) -> dict:
    """The combined scorecard for one symbol (trend, market & sector, momentum, model, news)."""
    df = daily_with_indicators(symbol, "2y")
    if len(df) < 60:
        return {}
    tr = trend.analyze_trend(df)
    parts = {"Trend": (tr.score, f"{tr.label} for {tr.age_days} trading days")}

    ctx, notes = [], []
    if symbol != NIFTY:
        nt = trend_of(NIFTY)
        if nt:
            ctx.append(nt.score)
            notes.append(f"Nifty: {nt.label.lower()}")
    sector_idx = profile(symbol)["sector_index"]
    if sector_idx and sector_idx != symbol:
        stt = trend_of(sector_idx)
        if stt:
            ctx.append(stt.score)
            notes.append(f"{display_name(sector_idx)}: {stt.label.lower()}")
    if ctx:
        parts["Market & sector"] = (sum(ctx) / len(ctx), "; ".join(notes))

    parts["Momentum"] = scorecard.momentum_score(df.iloc[-1])
    rep = model(symbol, 20)
    if rep.ok:
        parts["Model"] = scorecard.model_score(rep.p_final, 20)
    parts["News"] = scorecard.news_score(news.aggregate(stock_headlines(symbol)))
    result = scorecard.composite(parts)
    result["trend"] = tr
    result["model"] = rep
    return result
