"""News from several Indian market sources, scored for sentiment.

Sources (public RSS feeds, read-only): Google News (search), Economic Times Markets, Moneycontrol,
Livemint Markets, Business Standard Markets, plus the headlines Yahoo Finance attaches to a ticker.

Sentiment: VADER (a rule-based model built for short social-media text) with a finance word list
added on top, because plain VADER does not know that "downgrade", "plunges" or "order win"
matter for a stock. Each headline gets a score from -1 (very negative) to +1 (very positive);
the overall score weights recent headlines more (half-life 3 days).
"""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from urllib.parse import quote_plus

import feedparser
import numpy as np
import pandas as pd
import requests
import streamlit as st
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

GENERAL_FEEDS = {
    "Economic Times": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    "Moneycontrol": "https://www.moneycontrol.com/rss/marketreports.xml",
    "Livemint": "https://www.livemint.com/rss/markets",
    "Business Standard": "https://www.business-standard.com/rss/markets-106.rss",
}
HEADERS = {"User-Agent": "Mozilla/5.0 (stock-analysis-lab; RSS reader)"}

# Multi-word market phrases, collapsed into one token before scoring.
PHRASES = {
    "all-time high": "recordhigh", "record high": "recordhigh", "52-week high": "recordhigh",
    "52-week low": "yearlow", "price target raised": "upgrade", "target raised": "upgrade",
    "raises target": "upgrade", "target cut": "downgrade", "cuts target": "downgrade",
    "rate cut": "ratecut", "rate hike": "ratehike", "order win": "orderwin", "bags order": "orderwin",
    "wins order": "orderwin", "profit booking": "profitbooking", "net loss": "netloss",
    "upper circuit": "uppercircuit", "lower circuit": "lowercircuit", "stake sale": "stakesale",
    "fii selling": "fiiselling", "fiis sell": "fiiselling", "fii buying": "fiibuying", "fiis buy": "fiibuying",
    "sell-off": "selloff", "profit rises": "profitrises", "profit jumps": "profitrises",
    "profit falls": "profitfalls", "profit declines": "profitfalls",
}

# VADER scale is roughly -4..+4.
FINANCE_LEXICON = {
    "upgrade": 2.0, "upgrades": 2.0, "upgraded": 2.0, "downgrade": -2.0, "downgrades": -2.0, "downgraded": -2.0,
    "outperform": 1.8, "overweight": 1.2, "underperform": -1.8, "underweight": -1.2,
    "buy": 1.0, "accumulate": 1.0, "sell": -1.0, "reduce": -0.6,
    "beat": 1.5, "beats": 1.5, "miss": -1.5, "misses": -1.5, "missed": -1.5,
    "surge": 2.2, "surges": 2.2, "surged": 2.2, "soar": 2.4, "soars": 2.4, "soared": 2.4,
    "jump": 1.8, "jumps": 1.8, "jumped": 1.8, "rally": 2.0, "rallies": 2.0, "rallied": 2.0,
    "gain": 1.4, "gains": 1.4, "gained": 1.4, "climb": 1.4, "climbs": 1.4, "rise": 1.2, "rises": 1.2,
    "rose": 1.2, "spurt": 1.6, "zoom": 2.0, "zooms": 2.0, "skyrockets": 2.5, "rebound": 1.5, "rebounds": 1.5,
    "plunge": -2.4, "plunges": -2.4, "plunged": -2.4, "slump": -2.2, "slumps": -2.2, "crash": -2.8,
    "crashes": -2.8, "tumble": -2.2, "tumbles": -2.2, "fall": -1.2, "falls": -1.2, "fell": -1.2,
    "drop": -1.2, "drops": -1.2, "decline": -1.3, "declines": -1.3, "slips": -1.2, "slip": -1.2,
    "slides": -1.4, "sinks": -1.8, "tanks": -2.4, "selloff": -2.0, "bleed": -1.8, "bleeds": -1.8,
    "profit": 1.0, "loss": -1.6, "losses": -1.6, "bullish": 2.0, "bearish": -2.0, "breakout": 1.5,
    "multibagger": 2.0, "default": -2.5, "fraud": -3.0, "probe": -1.8, "penalty": -1.8, "fined": -1.8,
    "raid": -2.0, "raids": -2.0, "ban": -1.8, "resigns": -1.2, "lawsuit": -1.8, "scam": -3.0,
    "pledge": -0.8, "dividend": 1.0, "bonus": 1.2, "buyback": 1.5, "wins": 1.5, "bags": 1.2,
    "approval": 1.5, "approves": 1.2, "expansion": 1.2, "recession": -2.2, "inflation": -0.8,
    "volatile": -0.8, "weak": -1.4, "weakness": -1.4, "strong": 1.4, "robust": 1.6, "upbeat": 1.6,
    "headwinds": -1.4, "tailwinds": 1.4, "lower": -0.8, "higher": 0.8, "record": 1.0,
    "recordhigh": 2.0, "yearlow": -1.5, "ratecut": 1.2, "ratehike": -1.2, "orderwin": 1.8,
    "profitbooking": -0.8, "netloss": -2.0, "uppercircuit": 2.5, "lowercircuit": -2.5, "stakesale": -0.8,
    "fiiselling": -1.2, "fiibuying": 1.2, "profitrises": 2.0, "profitfalls": -2.0,
    # words VADER scores that are neutral in market headlines
    "share": 0.0, "shares": 0.0, "stake": 0.0, "fine": 0.0, "target": 0.0, "top": 0.0, "nifty": 0.0,
}

_analyzer = SentimentIntensityAnalyzer()
_analyzer.lexicon.update(FINANCE_LEXICON)

POSITIVE_CUTOFF, NEGATIVE_CUTOFF = 0.15, -0.15


def clean_text(text: str) -> str:
    text = html.unescape(html.unescape(text or ""))
    text = re.sub(r"#(\d+);", lambda m: chr(int(m.group(1))), text)  # broken entities like "day#39;s"
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def score_text(text: str) -> float:
    """Sentiment from -1 to +1."""
    lowered = clean_text(text).lower()
    for phrase, token in PHRASES.items():
        lowered = lowered.replace(phrase, token)
    return float(_analyzer.polarity_scores(lowered)["compound"])


def sentiment_label(score: float) -> str:
    if score >= POSITIVE_CUTOFF:
        return "Positive"
    if score <= NEGATIVE_CUTOFF:
        return "Negative"
    return "Neutral"


def _parse_time(value) -> pd.Timestamp | None:
    if value is None or value == "":
        return None
    try:
        if isinstance(value, (int, float)):
            return pd.Timestamp(value, unit="s", tz="UTC")
        if hasattr(value, "tm_year"):
            return pd.Timestamp(datetime(*value[:6], tzinfo=timezone.utc))
        ts = pd.Timestamp(value)
        return ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
    except (ValueError, TypeError, OverflowError):
        return None


@st.cache_data(ttl=900, show_spinner=False)
def fetch_feed(url: str, default_source: str = "") -> list[dict]:
    """Read one RSS feed. Returns [] if the site is down or blocks the request."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
    except requests.RequestException:
        return []
    feed = feedparser.parse(resp.content)
    items = []
    for e in feed.entries:
        title = clean_text(e.get("title", ""))
        source = default_source
        src = e.get("source")
        if isinstance(src, dict) and src.get("title"):
            source = src["title"]
        if default_source == "Google News" and " - " in title:  # "Headline - Publisher"
            title, source = title.rsplit(" - ", 1)
        items.append({
            "title": title, "link": e.get("link"), "source": source or default_source,
            "published": _parse_time(e.get("published_parsed") or e.get("updated_parsed")),
            "summary": clean_text(e.get("summary", ""))[:400],
        })
    return items


def google_news(query: str, days: int = 14) -> list[dict]:
    url = (f"https://news.google.com/rss/search?q={quote_plus(query)}+when:{days}d"
           "&hl=en-IN&gl=IN&ceid=IN:en")
    return fetch_feed(url, "Google News")


def market_feeds() -> list[dict]:
    items = []
    for name, url in GENERAL_FEEDS.items():
        items += fetch_feed(url, name)
    return items


def company_query_name(name: str) -> str:
    """'Reliance Industries Limited' -> 'Reliance Industries'."""
    name = re.sub(r"\b(limited|ltd\.?|inc\.?|corporation|corp\.?)\b", "", name or "", flags=re.I)
    return re.sub(r"\s+", " ", name).strip(" .,&")


def _keywords(name: str, symbol: str) -> list[str]:
    words = [w for w in re.findall(r"[A-Za-z&']+", company_query_name(name)) if len(w) > 2]
    kws = [company_query_name(name).lower()]
    if words:
        kws.append(words[0].lower())
    if len(symbol) > 3 and not symbol.startswith("^"):
        kws.append(symbol.lower())
    return list(dict.fromkeys(kws))


def stock_news(name: str, symbol: str, yahoo_items: list[dict] | None = None) -> pd.DataFrame:
    """Headlines about one company from Google News, Yahoo and the general market feeds."""
    query_name = company_query_name(name)
    items = google_news(f'"{query_name}" share OR stock')
    items += yahoo_items or []
    kws = _keywords(name, symbol)
    items += [it for it in market_feeds() if any(k in it["title"].lower() for k in kws)]
    return to_frame(items)


def sector_news(sector: str) -> pd.DataFrame:
    return to_frame(google_news(f"{sector} sector stocks India", days=7))


def market_news() -> pd.DataFrame:
    return to_frame(market_feeds() + google_news("Sensex Nifty stock market today", days=3))


def to_frame(items: list[dict]) -> pd.DataFrame:
    """De-duplicate, score and sort headlines, newest first."""
    cols = ["published", "title", "source", "sentiment", "label", "link", "summary"]
    if not items:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame(items)
    df["title"] = df["title"].map(clean_text)
    df["published"] = df["published"].map(_parse_time)
    df["key"] = df["title"].str.lower().str.replace(r"[^a-z0-9 ]", "", regex=True).str[:80]
    df = df.drop_duplicates("key").drop(columns="key")
    df["sentiment"] = (df["title"] + ". " + df.get("summary", "").fillna("").str[:200]).map(score_text)
    df["label"] = df["sentiment"].map(sentiment_label)
    df = df.sort_values("published", ascending=False, na_position="last").reset_index(drop=True)
    return df[[c for c in cols if c in df.columns]]


def aggregate(df: pd.DataFrame, half_life_hours: float = 72, now: pd.Timestamp | None = None) -> dict:
    """Recency-weighted average sentiment plus counts."""
    if df is None or df.empty:
        return {"score": 0.0, "n": 0, "positive": 0, "negative": 0, "neutral": 0, "label": "No news"}
    now = now or pd.Timestamp.now(tz="UTC")
    ages = df["published"].map(lambda t: (now - t).total_seconds() / 3600 if t is not None and pd.notna(t) else 24 * 7)
    weights = 0.5 ** (ages.clip(lower=0) / half_life_hours)
    score = float(np.average(df["sentiment"], weights=weights)) if weights.sum() > 0 else float(df["sentiment"].mean())
    counts = df["label"].value_counts()
    return {"score": score, "n": int(len(df)), "positive": int(counts.get("Positive", 0)),
            "negative": int(counts.get("Negative", 0)), "neutral": int(counts.get("Neutral", 0)),
            "label": sentiment_label(score)}


def daily_sentiment(df: pd.DataFrame) -> pd.DataFrame:
    """Average sentiment and headline count per day (India time)."""
    if df is None or df.empty:
        return pd.DataFrame(columns=["date", "avg_sentiment", "headlines"])
    dated = df.dropna(subset=["published"]).copy()
    dated["date"] = dated["published"].map(lambda t: t.tz_convert("Asia/Kolkata").date())
    out = dated.groupby("date").agg(avg_sentiment=("sentiment", "mean"), headlines=("title", "count")).reset_index()
    return out.sort_values("date")
