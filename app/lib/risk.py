"""Risk control: how much to buy, where to put the stop, what a trade costs, and how risky the stock is.

The core rule is fixed-fractional sizing: decide the most you are willing to lose on one trade
(e.g. 1% of capital), measure the distance from entry to stop-loss, and buy only as many shares
as keep the loss at the stop within that amount.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from lib import indicators as ind


def position_size(capital: float, risk_pct: float, entry: float, stop: float,
                  lot_size: int = 1, max_capital_pct: float = 100.0) -> dict:
    """Shares (rounded down to whole lots) so that a stop-out loses at most risk_pct of capital."""
    per_share = abs(entry - stop)
    if capital <= 0 or entry <= 0 or per_share <= 0:
        return {"qty": 0, "risk_per_share": per_share, "max_loss": 0.0, "position_value": 0.0,
                "pct_capital": 0.0, "limited_by": "invalid inputs"}
    budget = capital * risk_pct / 100
    qty_risk = math.floor(budget / per_share / lot_size) * lot_size
    qty_cap = math.floor(capital * max_capital_pct / 100 / entry / lot_size) * lot_size
    qty = max(min(qty_risk, qty_cap), 0)
    return {"qty": qty, "risk_per_share": per_share, "max_loss": qty * per_share,
            "position_value": qty * entry, "pct_capital": qty * entry / capital * 100,
            "limited_by": "risk budget" if qty_risk <= qty_cap else "capital limit"}


def breakeven_win_rate(reward_to_risk: float) -> float:
    """Win rate (%) needed to break even when wins pay `reward_to_risk` times the loss."""
    return 100 / (1 + reward_to_risk) if reward_to_risk > 0 else float("nan")


def expected_value(p_win_pct: float, reward: float, risk: float, costs: float = 0.0) -> float:
    """Average rupee result per trade if the odds hold: p*reward - (1-p)*risk - costs."""
    p = p_win_pct / 100
    return p * reward - (1 - p) * risk - costs


def kelly_fraction(p_win_pct: float, reward_to_risk: float) -> float:
    """Kelly criterion f* = p - (1-p)/b: the growth-optimal share of capital to risk. Usually far too aggressive."""
    if reward_to_risk <= 0:
        return 0.0
    p = p_win_pct / 100
    return max(p - (1 - p) / reward_to_risk, 0.0) * 100


def stop_suggestions(df: pd.DataFrame) -> pd.DataFrame:
    """Common stop-loss placements below the last close (for a long trade)."""
    close = float(df["Close"].iloc[-1])
    a = float(ind.atr(df).iloc[-1])
    st_line = ind.supertrend(df)["supertrend"].iloc[-1]
    rows = [
        ("1.5 x ATR below close", close - 1.5 * a, "tight; suits short swing trades"),
        ("2 x ATR below close", close - 2 * a, "standard volatility stop"),
        ("3 x ATR below 22-day high (chandelier)", float(df["High"].tail(22).max()) - 3 * a, "trailing stop for trends"),
        ("Lowest low of last 10 days", float(df["Low"].tail(10).min()), "recent swing low"),
        ("Lowest low of last 20 days", float(df["Low"].tail(20).min()), "wider swing low"),
    ]
    if np.isfinite(st_line) and st_line < close:
        rows.append(("Supertrend (10, 3)", float(st_line), "flips when the trend breaks"))
    out = pd.DataFrame(rows, columns=["method", "stop", "note"])
    out = out[out["stop"] < close].copy()
    out["distance_pct"] = (out["stop"] / close - 1) * 100
    return out.reset_index(drop=True)


def risk_metrics(close: pd.Series, market: pd.Series | None = None, risk_free: float = 0.065) -> dict:
    """Volatility, drawdown, Value-at-Risk and market sensitivity from daily closes."""
    close = close.dropna()
    r = close.pct_change().dropna()
    if len(r) < 30:
        return {}
    years = len(r) / 252
    cagr = (close.iloc[-1] / close.iloc[0]) ** (1 / years) - 1
    vol = r.std() * np.sqrt(252)
    downside = r[r < 0].std() * np.sqrt(252)
    var95 = -np.percentile(r, 5)
    cvar95 = -r[r <= -var95].mean()
    out = {
        "cagr": cagr * 100, "volatility": vol * 100, "downside_vol": downside * 100,
        "sharpe": (cagr - risk_free) / vol if vol > 0 else float("nan"),
        "sortino": (cagr - risk_free) / downside if downside > 0 else float("nan"),
        "max_drawdown": float((close / close.cummax() - 1).min() * 100),
        "var95": var95 * 100, "cvar95": cvar95 * 100,
        "worst_day": r.min() * 100, "best_day": r.max() * 100, "years": years,
    }
    if market is not None:
        m = market.pct_change().reindex(r.index).dropna()
        joined = pd.concat([r, m], axis=1, join="inner").dropna()
        if len(joined) > 30:
            cov = np.cov(joined.iloc[:, 0], joined.iloc[:, 1])
            out["beta"] = cov[0, 1] / cov[1, 1]
            out["correlation"] = float(joined.corr().iloc[0, 1])
    return out


# Approximate Indian brokerage and statutory charges: STT as of 1 April 2026, NSE fees as of March 2026. Rates change with budgets and exchange
# circulars, so every rate is editable in the app; these defaults are a reasonable starting point.
DEFAULT_RATES = {
    "Equity delivery": {"brokerage_pct": 0.0, "brokerage_cap": 0.0, "stt_buy": 0.1, "stt_sell": 0.1,
                        "exchange": 0.00307, "stamp_buy": 0.015, "sebi": 0.0001, "gst": 18.0},
    "Equity intraday": {"brokerage_pct": 0.03, "brokerage_cap": 20.0, "stt_buy": 0.0, "stt_sell": 0.025,
                        "exchange": 0.00307, "stamp_buy": 0.003, "sebi": 0.0001, "gst": 18.0},
    "Futures": {"brokerage_pct": 0.03, "brokerage_cap": 20.0, "stt_buy": 0.0, "stt_sell": 0.05,
                "exchange": 0.00183, "stamp_buy": 0.002, "sebi": 0.0001, "gst": 18.0},
    "Options (on premium)": {"brokerage_pct": 100.0, "brokerage_cap": 20.0, "stt_buy": 0.0, "stt_sell": 0.15,
                             "exchange": 0.03553, "stamp_buy": 0.003, "sebi": 0.0001, "gst": 18.0},
}


def trade_charges(buy_value: float, sell_value: float, rates: dict) -> dict:
    """Round-trip charges in rupees. Percent rates apply to turnover (premium turnover for options)."""
    def brokerage(value):
        fee = value * rates["brokerage_pct"] / 100
        return min(fee, rates["brokerage_cap"]) if rates["brokerage_cap"] > 0 else fee

    brk = brokerage(buy_value) + brokerage(sell_value)
    stt = buy_value * rates["stt_buy"] / 100 + sell_value * rates["stt_sell"] / 100
    exch = (buy_value + sell_value) * rates["exchange"] / 100
    sebi = (buy_value + sell_value) * rates["sebi"] / 100
    stamp = buy_value * rates["stamp_buy"] / 100
    gst = (brk + exch + sebi) * rates["gst"] / 100
    total = brk + stt + exch + sebi + stamp + gst
    return {"Brokerage": brk, "STT": stt, "Exchange charges": exch, "SEBI fee": sebi,
            "Stamp duty": stamp, "GST": gst, "Total": total}
