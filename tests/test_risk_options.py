import math
from datetime import date, datetime

import numpy as np
import pytest

from lib import options as opt
from lib import risk


def test_position_size_respects_risk_budget():
    p = risk.position_size(100_000, 1, 100, 95)
    assert p["qty"] == 200 and p["max_loss"] == 1000
    lots = risk.position_size(100_000, 1, 100, 95, lot_size=75)
    assert lots["qty"] == 150
    capped = risk.position_size(100_000, 5, 100, 99.9)
    assert capped["qty"] == 1000 and capped["limited_by"] == "capital limit"


def test_breakeven_and_kelly():
    assert risk.breakeven_win_rate(2) == pytest.approx(33.333, abs=1e-3)
    assert risk.kelly_fraction(60, 1) == pytest.approx(20)
    assert risk.kelly_fraction(30, 1) == 0
    assert risk.expected_value(50, 200, 100) == 50


def test_charges_include_stt_and_gst():
    c = risk.trade_charges(100_000, 110_000, risk.DEFAULT_RATES["Equity delivery"])
    assert c["STT"] == pytest.approx(210)
    assert c["Total"] == pytest.approx(sum(v for k, v in c.items() if k != "Total"))


def test_black_scholes_known_value_and_parity():
    call = float(opt.bs_price(100, 100, 1, 0.05, 0.2, "Call"))
    put = float(opt.bs_price(100, 100, 1, 0.05, 0.2, "Put"))
    assert call == pytest.approx(10.4506, abs=1e-4)
    assert call - put == pytest.approx(100 - 100 * math.exp(-0.05), abs=1e-9)


def test_greeks_signs():
    c, p = opt.bs_greeks(100, 100, 0.25, 0.06, 0.2, "Call"), opt.bs_greeks(100, 100, 0.25, 0.06, 0.2, "Put")
    assert 0 < c["delta"] < 1 and -1 < p["delta"] < 0
    assert c["gamma"] > 0 and c["vega"] > 0 and c["theta"] < 0
    assert c["delta"] - p["delta"] == pytest.approx(1, abs=1e-9)


def test_implied_vol_round_trip():
    price = float(opt.bs_price(25000, 25200, 10 / 365, 0.065, 0.14, "Call"))
    assert opt.implied_vol(price, 25000, 25200, 10 / 365, 0.065, "Call") == pytest.approx(0.14, abs=1e-5)
    assert math.isnan(opt.implied_vol(0.0, 25000, 25200, 10 / 365, 0.065, "Call"))


def test_iron_condor_stats():
    legs = [{"type": "Call", "action": "Sell", "strike": 110, "premium": 3, "lots": 1},
            {"type": "Call", "action": "Buy", "strike": 120, "premium": 1, "lots": 1},
            {"type": "Put", "action": "Sell", "strike": 90, "premium": 3, "lots": 1},
            {"type": "Put", "action": "Buy", "strike": 80, "premium": 1, "lots": 1}]
    s = opt.strategy_stats(legs, 100, 30 / 365, 0.06, 0.2, lot_size=10)
    assert s["max_profit"] == pytest.approx(40) and s["max_loss"] == pytest.approx(-60)
    assert s["breakevens"] == pytest.approx([86, 114], abs=0.05)
    assert 0 < s["pop"] < 100 and s["net_premium"] == pytest.approx(40)


def test_unlimited_payoffs():
    long_call = [{"type": "Call", "action": "Buy", "strike": 100, "premium": 5, "lots": 1}]
    short_call = [dict(long_call[0], action="Sell")]
    assert opt.strategy_stats(long_call, 100, 0.1, 0.06, 0.2, 1)["max_profit"] == "Unlimited"
    assert opt.strategy_stats(short_call, 100, 0.1, 0.06, 0.2, 1)["max_loss"] == "Unlimited"
    long_put = [{"type": "Put", "action": "Buy", "strike": 100, "premium": 5, "lots": 1}]
    assert opt.strategy_stats(long_put, 100, 0.1, 0.06, 0.2, 1)["max_profit"] == pytest.approx(95, abs=1e-3)


NSE_CSV = b"""CALLS,,PUTS
,OI,CHNG IN OI,VOLUME,IV,LTP,CHNG,BID QTY,BID,ASK,ASK QTY,STRIKE,BID QTY,BID,ASK,ASK QTY,CHNG,LTP,IV,VOLUME,CHNG IN OI,OI,
,"1,000",100,500,12.5,150.00,5,75,149,151,75,"25,600.00",75,40,41,75,-2,40.50,13.1,800,300,"5,000",
,"3,000",200,900,12.1,90.00,4,75,89,91,75,"25,700.00",75,75,76,75,-1,75.20,12.8,700,250,"2,500",
,"8,000",900,1500,11.9,45.00,-3,75,44,46,75,"25,800.00",75,128,130,75,3,129.00,12.4,300,-50,"1,000",
"""


def test_parse_nse_csv_and_analytics():
    chain = opt.parse_option_chain_csv(NSE_CSV)
    assert list(chain["strike"]) == [25600, 25700, 25800]
    assert chain.loc[0, "call_oi"] == 1000 and chain.loc[0, "put_oi"] == 5000
    assert chain.loc[2, "put_ltp"] == 129 and chain.loc[1, "call_iv"] == 12.1
    a = opt.chain_analytics(chain, 25710)
    assert a["pcr_oi"] == pytest.approx(8500 / 12000)
    assert a["call_wall"] == 25800 and a["put_wall"] == 25600 and a["atm_strike"] == 25700
    assert a["max_pain"] == 25700


def test_parse_rejects_non_chain():
    with pytest.raises(ValueError):
        opt.parse_option_chain_csv(b"a,b,c\n1,2,3\n")


def test_fno_charges_use_the_rates_in_force_since_april_2026():
    futures = risk.trade_charges(1_000_000, 1_000_000, risk.DEFAULT_RATES["Futures"])
    options = risk.trade_charges(100_000, 100_000, risk.DEFAULT_RATES["Options (on premium)"])
    assert futures["STT"] == pytest.approx(500) and options["STT"] == pytest.approx(150)


@pytest.mark.parametrize("symbol, today, expiry", [
    ("^NSEI", date(2026, 12, 28), date(2026, 12, 29)),        # the day before
    ("^NSEI", date(2026, 12, 29), date(2027, 1, 5)),          # expiry day -> next week
    ("^BSESN", date(2026, 12, 31), date(2027, 1, 7)),
    ("RELIANCE.NS", date(2026, 12, 28), date(2026, 12, 29)),
    ("RELIANCE.NS", date(2026, 12, 29), date(2027, 1, 26)),   # expiry day -> next month, across the year
    ("^NSEBANK", date(2026, 12, 31), date(2027, 1, 26)),
])
def test_the_page_opens_on_a_contract_with_time_left(symbol, today, expiry):
    assert opt.default_expiry(symbol, today) == expiry


def test_time_to_expiry_is_not_padded():
    day = date(2026, 12, 29)
    assert opt.years_to_expiry(day, datetime(2026, 12, 29, 15, 0)) * 365 * 24 == pytest.approx(0.5)
    assert 0 < opt.years_to_expiry(day, datetime(2026, 12, 29, 20, 0)) * 365 * 24 < 0.02


def test_expiry_helpers_and_steps():
    assert opt.next_weekday(date(2026, 12, 11), 1) == date(2026, 12, 15)
    assert opt.next_weekday(date(2026, 12, 15), 1) == date(2026, 12, 15)
    assert opt.last_weekday_of_month(2026, 12, 1) == date(2026, 12, 29)
    assert opt.strike_step("^NSEI", 25000) == 50 and opt.strike_step("X.NS", 1300) == 20
    assert np.isclose(opt.expected_move(25000, 0.15, 365), 3750)
