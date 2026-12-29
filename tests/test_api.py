"""The website's API end to end, over real HTTP, with invented prices in place of Yahoo Finance and the news feeds."""
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import requests
import uvicorn
from conftest import make_ohlcv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

import server  # noqa: E402
import yfinance as yf  # noqa: E402

from lib import analysis, cache, data, news  # noqa: E402
from pages import fno  # noqa: E402
from pages.common import NotFound, prices  # noqa: E402

UNKNOWN = "NOTREAL"
FEED = b"""<rss version="2.0"><channel><title>Test</title>
<item><title>Reliance Industries shares surge after strong results</title><link>https://example.com/a</link></item>
<item><title>Reliance Industries downgraded as profit plunges</title><link>https://example.com/b</link></item>
</channel></rss>"""


def daily_bars(symbol: str, days: int) -> pd.DataFrame:
    seed = sum(map(ord, symbol))
    moves = np.random.default_rng(seed).normal(0.0004, 0.012, 2600)
    frame = make_ohlcv(1000 * np.exp(np.cumsum(moves)), seed=seed).tail(days)
    frame.index = pd.bdate_range(end=data.expected_session(), periods=len(frame))
    if symbol == "^INDIAVIX":  # a volatility in percent, not a price
        frame[["Open", "High", "Low", "Close"]] *= 14 / frame["Close"].iloc[-1]
    return frame


def minute_bars(symbol: str) -> pd.DataFrame:
    sessions = pd.bdate_range(end=data.expected_session(), periods=6)
    index = pd.DatetimeIndex([day + pd.Timedelta(hours=9, minutes=15 + 5 * i) for day in sessions for i in range(75)])
    moves = np.random.default_rng(sum(map(ord, symbol))).normal(0, 0.001, len(index))
    frame = make_ohlcv(1000 * np.exp(np.cumsum(moves)))
    frame.index = index
    return frame


def bars(symbol: str, period: str, interval: str) -> pd.DataFrame:
    if UNKNOWN in symbol:
        return pd.DataFrame()
    if interval != "1d":
        return minute_bars(symbol)
    return daily_bars(symbol, {"3mo": 63, "1y": 252, "2y": 504, "3y": 756, "5y": 1260}.get(period, 2520))


class Ticker:
    news: list = []

    def __init__(self, symbol: str):
        self.symbol = symbol
        self.info = {} if UNKNOWN in symbol else {"longName": "Test Company Limited", "sector": "Energy", "trailingPE": 20.0}

    def history(self, period="5y", interval="1d", **_):
        return bars(self.symbol, period, interval)


def download(symbols, period="1y", interval="1d", **_):
    names = [symbols] if isinstance(symbols, str) else list(symbols)
    return pd.concat({s: bars(s, period, interval) for s in names}, axis=1)


class Feed:
    content = FEED
    ok, status_code = True, 200

    def raise_for_status(self):
        pass


@pytest.fixture(scope="module")
def api():
    patch = pytest.MonkeyPatch()
    cache.clear()
    server._cache.clear()
    patch.setattr(yf, "Ticker", Ticker)
    patch.setattr(yf, "download", download)
    patch.setattr(news, "requests", type("Requests", (), {"get": staticmethod(lambda *a, **k: Feed()),
                                                          "RequestException": requests.RequestException}))
    running = uvicorn.Server(uvicorn.Config(server.app, port=0, log_level="error"))
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    while not running.started:
        time.sleep(0.02)
    port = running.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}"
    running.should_exit = True
    thread.join(10)
    patch.undo()
    cache.clear()
    server._cache.clear()


def read(api: str, path: str, **query):
    answer = requests.get(f"{api}/api/{path}", params=query, timeout=60)
    assert answer.status_code == 200, answer.text
    return answer.json()


def send(api: str, path: str, body) -> requests.Response:
    return requests.post(f"{api}/api/{path}", json=body, timeout=60)


@pytest.mark.parametrize("path", [p for p in server.GET if p != "options/implied"])
def test_every_page_has_its_data(api, path):
    assert read(api, path, symbol="^NSEI" if path.startswith("options") else "RELIANCE")


def test_market_counts_agree(api):
    market, scan = read(api, "market"), read(api, "scan")
    assert market["breadth"]["up"] + market["breadth"]["down"] <= market["breadth"]["total"] == scan["universe"] == len(scan["rows"])
    assert scan["uptrends"] + scan["downtrends"] <= scan["universe"]
    assert [r["score"] for r in scan["rows"]] == sorted((r["score"] for r in scan["rows"]), reverse=True)


def test_own_list_reports_symbols_without_prices(api):
    scan = read(api, "scan", list=f"TCS, INFY, {UNKNOWN}")
    assert {r["symbol"] for r in scan["rows"]} == {"TCS", "INFY"}
    assert UNKNOWN in str(scan["skipped"])


def test_stock_page_matches_the_price_series(api):
    close = daily_bars("RELIANCE.NS", 2520)["Close"]
    stock = read(api, "stock", symbol="reliance")
    assert stock["price"] == pytest.approx(close.iloc[-1], abs=0.01)
    assert stock["day"] == pytest.approx((close.iloc[-1] / close.iloc[-2] - 1) * 100, abs=0.001)
    assert stock["today"]["low52"] <= stock["price"] <= stock["today"]["high52"]


def test_probabilities_stay_probabilities(api):
    model = read(api, "direction", symbol="RELIANCE", horizon=5)["model"]
    assert 0 <= model["chance"] <= 1 and 0 <= model["weight"] <= 1
    assert min(model["raw"], model["base"]) - 1e-6 <= model["chance"] <= max(model["raw"], model["base"]) + 1e-6
    race = read(api, "targets", symbol="RELIANCE", target=10, stop=5)["race"]
    assert race["first"] + race["stopFirst"] + race["neither"] == pytest.approx(100, abs=0.1)


def test_charge_rates_reach_the_page_unrounded(api):
    assert read(api, "trade", symbol="RELIANCE")["rates"] == server.DEFAULT_RATES


def test_position_size_respects_the_risk_budget(api):
    plan = send(api, "trade/plan", {"symbol": "RELIANCE", "capital": 100_000, "risk": 1, "entry": 1000, "stop": 950}).json()
    assert plan["qty"] == 20 and plan["loss"] == pytest.approx(1000)
    assert plan["target"] == pytest.approx(1100)


@pytest.mark.parametrize("body", [
    {"symbol": "RELIANCE", "entry": 1000, "stop": 1100}, {"symbol": "RELIANCE"}, {"symbol": "RELIANCE", "entry": "x", "stop": 1},
    {"symbol": "RELIANCE", "entry": 1000, "stop": 950, "segment": "Lottery"}, ["not", "an", "object"]])
def test_unusable_trades_are_explained(api, body):
    answer = send(api, "trade/plan", body)
    assert answer.status_code == 400 and answer.json()["error"]


def test_iron_condor_has_limited_risk(api):
    setup = read(api, "options", symbol="^NSEI")
    condor = next(p for p in setup["presets"] if p["name"] == "Iron Condor")
    payoff = send(api, "options/payoff", {"symbol": "^NSEI", "expiry": setup["expiry"], "iv": setup["iv"], "lot": setup["lot"], "legs": condor["legs"]}).json()
    assert payoff["maxProfit"] > 0 > payoff["maxLoss"] and len(payoff["breakevens"]) == 2
    assert 0 <= payoff["chance"] <= 100


def test_implied_volatility_finds_the_one_it_was_priced_at(api):
    setup = read(api, "options", symbol="^NSEI")
    condor = next(p for p in setup["presets"] if p["name"] == "Iron Condor")
    call = next(leg for leg in condor["legs"] if leg["type"] == "Call")
    found = read(api, "options/implied", symbol="^NSEI", expiry=setup["expiry"], kind="Call", strike=call["strike"], premium=call["premium"])
    assert found["iv"] == pytest.approx(setup["iv"], abs=0.5)


def test_expired_contracts_are_refused(api, monkeypatch):
    late = pd.Timestamp(f"{data.expected_session():%Y-%m-%d} 15:31").to_pydatetime()
    monkeypatch.setattr(fno, "now_ist", lambda: late)
    url = f"{api}/api/options?symbol=^NSEI&iv=14.7&expiry="
    assert requests.get(f"{url}{late:%Y-%m-%d}", timeout=60).status_code == 400
    monkeypatch.setattr(fno, "now_ist", lambda: late.replace(hour=12))
    assert requests.get(f"{url}{late:%Y-%m-%d}", timeout=60).json()["days"] == pytest.approx(3.5 / 24, abs=0.03)


def test_option_chain_upload(api):
    url = f"{api}/api/options/chain?symbol=^NSEI"
    good = requests.post(url, data="strike,call_oi,put_oi\n900,100,300\n1000,400,250\n1100,500,90\n", timeout=30)
    assert good.status_code == 200 and good.json()["pcr"] == pytest.approx(0.64)
    assert requests.post(url, data="a,b\n1,2", timeout=30).status_code == 400


def test_headline_scoring(api):
    assert send(api, "headlines/score", {"text": "Shares surge on strong results"}).json()["score"] > 0
    assert send(api, "headlines/score", {"text": "Stock plunges after downgrade"}).json()["score"] < 0


@pytest.mark.parametrize("path, status", [
    (f"stock?symbol={UNKNOWN}", 404), ("stock?symbol=bad%20sym!!", 400), ("chart?symbol=TCS&span=9Y", 400),
    ("direction?symbol=TCS&horizon=900", 400), ("targets?symbol=TCS&stop=nan", 400), ("nothing", 404)])
def test_errors_have_a_message(api, path, status):
    answer = requests.get(f"{api}/api/{path}", timeout=30)
    assert answer.status_code == status and answer.json()["error"]


def flaky(answers: list):
    """A Yahoo that answers with the next item each time it is asked."""
    return lambda _symbol: type("T", (), {"info": answers.pop(0), "history": lambda self, **_: self.info})()


def test_a_failed_profile_is_asked_for_again(monkeypatch):
    cache.clear()
    monkeypatch.setattr(yf, "Ticker", flaky([{}, {"longName": "Late Limited", "sector": "Energy"}]))
    assert analysis.profile("LATE.NS")["sector"] == ""
    assert analysis.profile("LATE.NS")["name"] == "Late Limited"


def test_failed_prices_are_asked_for_again(monkeypatch):
    cache.clear()
    monkeypatch.setattr(yf, "Ticker", flaky([pd.DataFrame(), daily_bars("LATE.NS", 60)]))
    assert data.history("LATE.NS", "3mo").empty
    assert len(data.history("LATE.NS", "3mo")) == 60


def test_a_silent_source_is_not_blamed_on_the_symbol(monkeypatch):
    cache.clear()
    monkeypatch.setattr(yf, "Ticker", flaky([pd.DataFrame()] * 2))
    with pytest.raises(ConnectionError):
        prices("TCS.NS")
    with pytest.raises(NotFound):
        prices(f"{UNKNOWN}.NS")


def test_shared_answers_may_be_cached_and_personal_ones_not(api):
    assert "s-maxage" in requests.get(f"{api}/api/market", timeout=60).headers["Cache-Control"]
    assert "Cache-Control" not in requests.get(f"{api}/api/stock?symbol={UNKNOWN}", timeout=60).headers
    assert "Cache-Control" not in send(api, "headlines/score", {"text": "Shares surge"}).headers


@pytest.mark.parametrize("now, stale", [("2026-01-06 11:00", 300), ("2026-01-06 08:30", 300), ("2026-01-06 20:00", 3600), ("2026-01-04 11:00", 3600)])
def test_older_answers_are_shared_for_less_time_near_trading_hours(monkeypatch, now, stale):
    monkeypatch.setattr(server, "now_ist", lambda: pd.Timestamp(now).to_pydatetime())
    assert server.shared_for()["Cache-Control"].endswith(f"stale-while-revalidate={stale}")
