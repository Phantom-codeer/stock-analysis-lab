"""F&O toolkit: Black-Scholes pricing and Greeks, implied volatility, strategy payoffs,
probability of profit, and option-chain analysis (PCR, max pain, OI walls).

The app does not scrape NSE. Option-chain numbers come from a CSV you download yourself
from nseindia.com (Option Chain page -> "Download (.csv)") or from your broker, or are
computed theoretically from an implied volatility you choose (India VIX for Nifty).
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, time, timedelta

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm

# Contract lot sizes change through NSE/BSE circulars; these are defaults to edit, not facts to trust.
DEFAULT_LOT_SIZES = {"^NSEI": 65, "^NSEBANK": 30, "NIFTY_FIN_SERVICE.NS": 60, "^BSESN": 20}
INDEX_STRIKE_STEPS = {"^NSEI": 50, "^NSEBANK": 100, "NIFTY_FIN_SERVICE.NS": 50, "^BSESN": 100}


def strike_step(symbol: str, spot: float) -> float:
    if symbol in INDEX_STRIKE_STEPS:
        return INDEX_STRIKE_STEPS[symbol]
    for limit, step in ((250, 2.5), (500, 5), (1000, 10), (2500, 20), (5000, 50)):
        if spot < limit:
            return step
    return 100


def next_weekday(today: date, weekday: int = 1) -> date:
    """Next given weekday on or after today (1 = Tuesday, NSE's weekly expiry day)."""
    return today + timedelta(days=(weekday - today.weekday()) % 7)


def last_weekday_of_month(year: int, month: int, weekday: int = 1) -> date:
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    d = nxt - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


# Nifty expires on Tuesdays, Sensex on Thursdays; the rest on the month's last Tuesday.
WEEKLY_EXPIRY = {"^NSEI": 1, "^BSESN": 3}


def default_expiry(symbol: str, today: date) -> date:
    """The next expiry after today. On expiry day itself the old contract has only hours of value left,
    so the page opens on the following one; today's can still be picked by hand until it closes."""
    start = today + timedelta(days=1)
    if symbol in WEEKLY_EXPIRY:
        return next_weekday(start, WEEKLY_EXPIRY[symbol])
    expiry = last_weekday_of_month(start.year, start.month, 1)
    if expiry < start:
        expiry = last_weekday_of_month(start.year + (start.month == 12), start.month % 12 + 1, 1)
    return expiry


def expiry_close(expiry: date) -> datetime:
    """When the contract stops trading: 15:30 IST."""
    return datetime.combine(expiry, time(15, 30))


def years_to_expiry(expiry: date, now: datetime | None = None) -> float:
    """Calendar time to 15:30 IST on expiry day, in years (at least a minute, so the formulas stay finite)."""
    now = now or datetime.now()
    return max((expiry_close(expiry) - now).total_seconds(), 60) / (365 * 24 * 3600)


def _d1_d2(S, K, T, r, sigma):
    S, K = np.asarray(S, dtype=float), np.asarray(K, dtype=float)
    sq = sigma * np.sqrt(T)
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / sq
    return d1, d1 - sq


def bs_price(S, K, T, r, sigma, kind: str):
    """Black-Scholes price of a European call or put (Indian index and stock options are European)."""
    S = np.asarray(S, dtype=float)
    if T <= 0 or sigma <= 0:
        return np.maximum(S - K, 0) if kind == "Call" else np.maximum(K - S, 0)
    d1, d2 = _d1_d2(S, K, T, r, sigma)
    if kind == "Call":
        return S * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)
    return K * np.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)


def bs_greeks(S, K, T, r, sigma, kind: str) -> dict:
    """Delta, gamma, theta (per calendar day), vega (per 1 volatility point), rho (per 1%)."""
    d1, d2 = _d1_d2(S, K, T, r, sigma)
    pdf = norm.pdf(d1)
    gamma = pdf / (S * sigma * np.sqrt(T))
    vega = S * pdf * np.sqrt(T) / 100
    if kind == "Call":
        delta = norm.cdf(d1)
        theta = (-S * pdf * sigma / (2 * np.sqrt(T)) - r * K * np.exp(-r * T) * norm.cdf(d2)) / 365
        rho = K * T * np.exp(-r * T) * norm.cdf(d2) / 100
    else:
        delta = norm.cdf(d1) - 1
        theta = (-S * pdf * sigma / (2 * np.sqrt(T)) + r * K * np.exp(-r * T) * norm.cdf(-d2)) / 365
        rho = -K * T * np.exp(-r * T) * norm.cdf(-d2) / 100
    return {"delta": float(delta), "gamma": float(gamma), "theta": float(theta), "vega": float(vega), "rho": float(rho)}


def prob_itm(S, K, T, r, sigma, kind: str) -> float:
    """Risk-neutral chance the option finishes in the money: N(d2) for calls, N(-d2) for puts."""
    _, d2 = _d1_d2(S, K, T, r, sigma)
    return float(norm.cdf(d2) if kind == "Call" else norm.cdf(-d2))


def implied_vol(price: float, S: float, K: float, T: float, r: float, kind: str) -> float:
    """Volatility that makes Black-Scholes match the market premium (nan if impossible)."""
    intrinsic = max(S - K * np.exp(-r * T), 0) if kind == "Call" else max(K * np.exp(-r * T) - S, 0)
    if price <= intrinsic or T <= 0:
        return float("nan")
    try:
        return float(brentq(lambda v: float(bs_price(S, K, T, r, v, kind)) - price, 1e-4, 5.0, xtol=1e-6))
    except ValueError:
        return float("nan")


def expected_move(spot: float, iv: float, days: float) -> float:
    """One standard deviation move by expiry: spot x IV x sqrt(days/365). About 68% of outcomes fall inside."""
    return spot * iv * np.sqrt(max(days, 0) / 365)


# ---------- strategies ----------
# A leg: {"type": "Call"|"Put"|"Future", "action": "Buy"|"Sell", "strike": float, "premium": float, "lots": int}
# For a Future, "strike" is the entry price and "premium" is ignored.

def _sign(leg) -> int:
    return 1 if leg["action"] == "Buy" else -1


def leg_value(leg: dict, S, T: float, r: float, sigma: float):
    if leg["type"] == "Future":
        return np.asarray(S, dtype=float)
    return bs_price(S, leg["strike"], T, r, sigma, leg["type"])


def strategy_pnl(legs: list[dict], S, lot_size: int, T: float = 0.0, r: float = 0.065, sigma: float = 0.15):
    """Profit/loss in rupees at underlying price(s) S, with T years left (T=0 means at expiry)."""
    S = np.asarray(S, dtype=float)
    total = np.zeros_like(S)
    for leg in legs:
        qty = leg["lots"] * lot_size
        cost = leg["strike"] if leg["type"] == "Future" else leg["premium"]
        total += _sign(leg) * (leg_value(leg, S, T, r, sigma) - cost) * qty
    return total


def strategy_stats(legs: list[dict], spot: float, T: float, r: float, sigma: float, lot_size: int) -> dict:
    """Max profit/loss, breakevens, probability of profit at expiry, net premium and net Greeks."""
    grid = np.linspace(spot * 0.3, spot * 2.0, 6001)
    pnl = strategy_pnl(legs, grid, lot_size)
    # Below the grid the price can only fall to zero, so P&L there is bounded; above it, a still-rising
    # (falling) payoff means unlimited profit (loss).
    slope_hi = pnl[-1] - pnl[-2]
    pnl_at_zero = float(strategy_pnl(legs, np.array([1e-9]), lot_size)[0])
    max_profit = "Unlimited" if slope_hi > 1e-9 else max(float(pnl.max()), pnl_at_zero)
    max_loss = "Unlimited" if slope_hi < -1e-9 else min(float(pnl.min()), pnl_at_zero)

    sign = np.sign(pnl)
    cross = np.where(np.diff(sign) != 0)[0]
    breakevens = [float(grid[i] - pnl[i] * (grid[i + 1] - grid[i]) / (pnl[i + 1] - pnl[i])) for i in cross
                  if pnl[i + 1] != pnl[i]]

    # Lognormal terminal distribution (risk-neutral drift r) -> probability mass on each grid cell.
    edges = np.concatenate([[0], (grid[1:] + grid[:-1]) / 2, [np.inf]])
    with np.errstate(divide="ignore"):
        z = (np.log(edges / spot) - (r - 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    mass = np.diff(norm.cdf(z))
    pop = float(mass[pnl > 0].sum() * 100)
    exp_pnl = float((mass * pnl).sum())

    greeks = {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}
    net_premium = 0.0
    for leg in legs:
        qty = _sign(leg) * leg["lots"] * lot_size
        if leg["type"] == "Future":
            greeks["delta"] += qty
            continue
        g = bs_greeks(spot, leg["strike"], T, r, sigma, leg["type"])
        for k in greeks:
            greeks[k] += g[k] * qty
        net_premium -= _sign(leg) * leg["premium"] * leg["lots"] * lot_size
    return {"max_profit": max_profit, "max_loss": max_loss, "breakevens": breakevens, "pop": pop,
            "expected_pnl": exp_pnl, "net_premium": net_premium, "greeks": greeks}


PRESETS = ["Long Call", "Long Put", "Bull Call Spread", "Bear Put Spread", "Long Straddle",
           "Short Straddle", "Short Strangle", "Iron Condor", "Long Future"]


def preset_legs(name: str, spot: float, step: float, T: float, r: float, sigma: float) -> list[dict]:
    """Ready-made strategies around the at-the-money strike, priced with Black-Scholes."""
    atm = round(spot / step) * step

    def leg(kind, action, strike, lots=1):
        premium = 0.0 if kind == "Future" else float(bs_price(spot, strike, T, r, sigma, kind))
        return {"type": kind, "action": action, "strike": float(strike), "premium": round(premium, 2), "lots": lots}

    table = {
        "Long Call": [leg("Call", "Buy", atm)],
        "Long Put": [leg("Put", "Buy", atm)],
        "Bull Call Spread": [leg("Call", "Buy", atm), leg("Call", "Sell", atm + 2 * step)],
        "Bear Put Spread": [leg("Put", "Buy", atm), leg("Put", "Sell", atm - 2 * step)],
        "Long Straddle": [leg("Call", "Buy", atm), leg("Put", "Buy", atm)],
        "Short Straddle": [leg("Call", "Sell", atm), leg("Put", "Sell", atm)],
        "Short Strangle": [leg("Call", "Sell", atm + 3 * step), leg("Put", "Sell", atm - 3 * step)],
        "Iron Condor": [leg("Call", "Sell", atm + 2 * step), leg("Call", "Buy", atm + 4 * step),
                        leg("Put", "Sell", atm - 2 * step), leg("Put", "Buy", atm - 4 * step)],
        "Long Future": [{"type": "Future", "action": "Buy", "strike": round(spot * np.exp(r * T), 2),
                         "premium": 0.0, "lots": 1}],
    }
    return table[name]


def theoretical_chain(spot: float, T: float, r: float, sigma: float, step: float, n: int = 8) -> pd.DataFrame:
    atm = round(spot / step) * step
    rows = []
    for k in atm + step * np.arange(-n, n + 1):
        if k <= 0:
            continue
        cg, pg = bs_greeks(spot, k, T, r, sigma, "Call"), bs_greeks(spot, k, T, r, sigma, "Put")
        rows.append({"strike": k,
                     "call_price": float(bs_price(spot, k, T, r, sigma, "Call")), "call_delta": cg["delta"],
                     "call_prob_itm": prob_itm(spot, k, T, r, sigma, "Call") * 100,
                     "put_price": float(bs_price(spot, k, T, r, sigma, "Put")), "put_delta": pg["delta"],
                     "put_prob_itm": prob_itm(spot, k, T, r, sigma, "Put") * 100,
                     "gamma": cg["gamma"], "theta_call": cg["theta"], "theta_put": pg["theta"], "vega": cg["vega"]})
    return pd.DataFrame(rows)


# ---------- option-chain CSV (from nseindia.com or your broker) ----------
_NAME_MAP = {"OI": "oi", "CHNG IN OI": "chng_oi", "CHANGE IN OI": "chng_oi", "VOLUME": "volume", "IV": "iv",
             "LTP": "ltp", "CHNG": "chng", "NET CHNG": "chng", "BID QTY": "bid_qty", "BID": "bid",
             "BID PRICE": "bid", "ASK": "ask", "ASK PRICE": "ask", "ASK QTY": "ask_qty"}


def _num(value) -> float:
    text = str(value).replace(",", "").strip()
    if text in ("", "-", "--", "nan", "None"):
        return float("nan")
    try:
        return float(text)
    except ValueError:
        return float("nan")


def parse_option_chain_csv(raw: bytes) -> pd.DataFrame:
    """Read NSE's option-chain CSV (calls left of STRIKE, puts mirrored on the right) or a simple
    CSV with columns strike, call_oi, put_oi, call_ltp, put_ltp, call_iv, put_iv, ..."""
    text = raw.decode("utf-8-sig", errors="ignore")
    rows = list(csv.reader(io.StringIO(text)))
    header_i = next((i for i, row in enumerate(rows) if any(c.strip().upper() == "STRIKE" for c in row)), None)
    if header_i is None:
        raise ValueError("No STRIKE column found - is this an option-chain CSV?")
    header = [c.strip() for c in rows[header_i]]
    lower = [h.lower() for h in header]
    body = [r for r in rows[header_i + 1:] if any(c.strip() for c in r)]

    if "call_oi" in lower or "put_oi" in lower:  # simple format
        df = pd.DataFrame(body, columns=lower[: len(body[0])] if body else lower)
        df = df.apply(lambda col: col.map(_num))
        return df.dropna(subset=["strike"]).sort_values("strike").reset_index(drop=True)

    s_i = next(i for i, h in enumerate(header) if h.upper() == "STRIKE")
    records = []
    for r in body:
        r = r + [""] * (len(header) - len(r))
        rec = {"strike": _num(r[s_i])}
        for i, h in enumerate(header):
            key = _NAME_MAP.get(h.upper())
            if not key or i == s_i:
                continue
            rec[("call_" if i < s_i else "put_") + key] = _num(r[i])
        records.append(rec)
    df = pd.DataFrame(records).dropna(subset=["strike"])
    return df.sort_values("strike").reset_index(drop=True)


def max_pain(chain: pd.DataFrame) -> float:
    """Expiry price at which option buyers, in total, would collect the least (sellers' best case)."""
    strikes = chain["strike"].to_numpy()
    call_oi = chain.get("call_oi", pd.Series(0, index=chain.index)).fillna(0).to_numpy()
    put_oi = chain.get("put_oi", pd.Series(0, index=chain.index)).fillna(0).to_numpy()
    payout = [(call_oi * np.maximum(p - strikes, 0)).sum() + (put_oi * np.maximum(strikes - p, 0)).sum() for p in strikes]
    return float(strikes[int(np.argmin(payout))])


def chain_analytics(chain: pd.DataFrame, spot: float) -> dict:
    call_oi = chain.get("call_oi", pd.Series(dtype=float)).fillna(0)
    put_oi = chain.get("put_oi", pd.Series(dtype=float)).fillna(0)
    out = {"pcr_oi": float(put_oi.sum() / call_oi.sum()) if call_oi.sum() > 0 else float("nan")}
    if "call_volume" in chain and "put_volume" in chain and chain["call_volume"].sum() > 0:
        out["pcr_volume"] = float(chain["put_volume"].sum() / chain["call_volume"].sum())
    out["max_pain"] = max_pain(chain)
    out["call_wall"] = float(chain.loc[call_oi.idxmax(), "strike"]) if call_oi.sum() > 0 else float("nan")
    out["put_wall"] = float(chain.loc[put_oi.idxmax(), "strike"]) if put_oi.sum() > 0 else float("nan")
    atm_i = (chain["strike"] - spot).abs().idxmin()
    out["atm_strike"] = float(chain.loc[atm_i, "strike"])
    ivs = [chain.loc[atm_i, c] for c in ("call_iv", "put_iv") if c in chain and pd.notna(chain.loc[atm_i, c]) and chain.loc[atm_i, c] > 0]
    out["atm_iv"] = float(np.mean(ivs)) if ivs else float("nan")
    return out


def pcr_reading(pcr: float) -> str:
    if not np.isfinite(pcr):
        return "n/a"
    if pcr > 1.3:
        return "very high put writing - often read as support, but can mean crowded bullish positioning"
    if pcr > 1.0:
        return "more puts than calls open - usually read as mildly bullish (put writers expect support)"
    if pcr > 0.7:
        return "balanced to slightly call-heavy - neutral"
    return "call-heavy - usually read as bearish (call writers expect a ceiling)"
