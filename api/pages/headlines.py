"""News and its tone: one stock, its sector and the whole market."""
from __future__ import annotations

import pandas as pd

from lib import analysis, news
from lib.universe import COMPANY_SECTORS, base_symbol, display_name, is_index

from pages.common import BadRequest, clean


def scope(title: str, df: pd.DataFrame) -> dict:
    daily = news.daily_sentiment(df).tail(14)
    return {
        "title": title, **news.aggregate(df),
        "daily": [{"date": r.date.isoformat(), "tone": r.avg_sentiment, "count": r.headlines} for r in daily.itertuples()],
        "rows": [{"title": r.title, "source": r.source, "tone": r.label, "score": r.sentiment, "link": safe_link(r.link),
                  "published": r.published.isoformat() if pd.notna(r.published) else None} for r in df.itertuples()],
    }


def safe_link(link) -> str | None:
    """Feeds are outside our control, so only plain web links are passed on."""
    return link if isinstance(link, str) and link.startswith(("https://", "http://")) else None


def market_headlines() -> dict:
    return clean(scope("Whole market", news.market_news()))


def stock_headlines(symbol: str) -> dict:
    prof = analysis.profile(symbol)
    sector = "" if is_index(symbol) else COMPANY_SECTORS.get(base_symbol(symbol)) or prof["sector"]
    return clean({
        "symbol": base_symbol(symbol), "name": display_name(symbol) if is_index(symbol) else prof["name"],
        "stock": scope(display_name(symbol), analysis.stock_headlines(symbol)),
        "sector": scope(f"{sector} sector", analysis.sector_headlines(sector)) if sector else None,
        "market": scope("Whole market", news.market_news()),
    })


def score(text: str) -> dict:
    if not text.strip():
        raise BadRequest("Paste a headline first.")
    value = news.score_text(text[:2000])
    return {"score": round(value, 4), "tone": news.sentiment_label(value)}
