import numpy as np
import pandas as pd
import pytest

from lib import intraday as intra
from lib import news, scorecard, ui
from lib.universe import normalize_symbol


@pytest.mark.parametrize("text,exchange,expected", [
    ("reliance", "NSE", "RELIANCE.NS"), ("TCS", "BSE", "TCS.BO"), ("NIFTY", "NSE", "^NSEI"),
    ("banknifty", "NSE", "^NSEBANK"), ("Reliance Industries (RELIANCE)", "NSE", "RELIANCE.NS"),
    ("NIFTY 50 (^NSEI)", "NSE", "^NSEI"), ("infy.bo", "NSE", "INFY.BO"), ("M&M", "NSE", "M&M.NS"), ("", "NSE", ""),
])
def test_normalize_symbol(text, exchange, expected):
    assert normalize_symbol(text, exchange) == expected


def test_indian_number_format():
    assert ui.inr(1234567.891) == "₹12,34,567.89"
    assert ui.inr(-950, 0) == "-₹950"
    assert ui.crore(2.5e11) == "₹25,000 Cr"
    assert ui.pct(3.14159) == "+3.1%"
    assert ui.inr(float("nan")) == "–"


def test_headline_sentiment_direction():
    assert news.score_text("Infosys shares surge after strong Q2 results") > 0.3
    assert news.score_text("Adani stocks plunge after fraud allegations") < -0.3
    assert news.score_text("Brokerages downgrade HDFC Bank, cut target") < 0
    assert news.score_text("Company bags order worth Rs 500 crore") > 0
    assert news.sentiment_label(0.0) == "Neutral"


def test_clean_text_fixes_entities():
    assert news.clean_text("Market fails to hold on to day#39;s gains &amp; ends <b>flat</b>") == \
        "Market fails to hold on to day's gains & ends flat"


def test_aggregate_weights_recent_news_more():
    now = pd.Timestamp("2026-12-13 12:00", tz="UTC")
    df = pd.DataFrame({"published": [now - pd.Timedelta(hours=1), now - pd.Timedelta(days=20)],
                       "sentiment": [0.8, -0.8], "label": ["Positive", "Negative"], "title": ["a", "b"]})
    agg = news.aggregate(df, now=now)
    assert agg["score"] > 0.7 and agg["n"] == 2
    assert news.aggregate(news.to_frame([]))["label"] == "No news"


def test_to_frame_deduplicates():
    items = [{"title": "Nifty ends higher", "link": "x", "source": "A", "published": None, "summary": ""},
             {"title": "Nifty ends higher!", "link": "y", "source": "B", "published": None, "summary": ""}]
    assert len(news.to_frame(items)) == 1


def test_pivots_and_vwap():
    p = intra.pivots(110, 90, 100)
    assert p["classic"]["Pivot"] == 100 and p["classic"]["R1"] == 110 and p["classic"]["S1"] == 90
    assert p["cpr"]["TC"] >= p["cpr"]["BC"]
    idx = pd.date_range("2026-12-11 09:15", periods=3, freq="5min")
    df = pd.DataFrame({"High": [10, 12, 14], "Low": [10, 12, 14], "Close": [10, 12, 14], "Volume": [100, 100, 200]}, index=idx)
    assert intra.session_vwap(df).iloc[-1] == pytest.approx((10 * 100 + 12 * 100 + 14 * 200) / 400)


def test_touch_probability_behaviour():
    near, far = intra.touch_probability(100, 101, 0.015, 200), intra.touch_probability(100, 105, 0.015, 200)
    assert near > far > 0
    assert intra.touch_probability(100, 101, 0.015, 0) == 0
    from datetime import datetime
    assert intra.minutes_left(datetime(2026, 12, 11, 15, 0)) == 30
    assert intra.minutes_left(datetime(2026, 12, 11, 8, 0)) == intra.SESSION_MINUTES


def test_scorecard_weights_and_labels():
    out = scorecard.composite({"Trend": (100, ""), "News": (0, "")})
    assert out["score"] == pytest.approx(100 * 0.35 / 0.5)
    assert out["label"] == "Bullish"
    assert scorecard.outlook_label(0) == "Neutral" and scorecard.outlook_label(-60) == "Bearish"
    score, _ = scorecard.momentum_score(pd.Series({"rsi14": 50.0, "hist": 0.0, "atr14": 1.0, "st_dir": 0}))
    assert score == 0
