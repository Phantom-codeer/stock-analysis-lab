"""Risk and position size: quantity, stop, odds, charges and how risky the stock has been."""
from __future__ import annotations

from lib import analysis, montecarlo as mc, risk

from pages.common import BadRequest, clean, heading, prices, simulation

WINDOWS = (10, 21, 63, 126)


def setup(symbol: str) -> dict:
    """What the form needs before anything is typed: the last close, stop ideas and default charge rates."""
    df = prices(symbol)
    stops = risk.stop_suggestions(df)
    return {"rates": risk.DEFAULT_RATES, **clean({**heading(symbol, df),  # rates stay unrounded: some are below 0.001%
                  "stops": [{"name": r.method, "price": r.stop, "distance": r.distance_pct, "note": r.note} for r in stops.itertuples()]})}


def plan(symbol: str, capital: float, risk_pct: float, entry: float | None, stop: float | None, reward: float, lot: int, days: int,
         drift: str, rates: dict, risk_free: float) -> dict:
    if entry is None or stop is None:
        raise BadRequest("Enter a buying price and a stop.")
    if stop >= entry:
        raise BadRequest("For a buy trade the stop must be below the entry price.")
    if days not in WINDOWS or drift not in ("zero", "historical"):
        raise BadRequest("Pick a holding period and a trend assumption from the list.")
    df = prices(symbol)
    price = float(df["Close"].iloc[-1])
    pos = risk.position_size(capital, risk_pct, entry, stop, lot)
    target = entry + reward * (entry - stop)
    qty, loss, gain = pos["qty"], pos["max_loss"], pos["qty"] * (target - entry)

    # Simulated from today's price, so the planned entry, target and stop are scaled to it.
    first = mc.target_before_stop(simulation(symbol, df, days, drift), target * price / entry, stop * price / entry)
    decided = first["p_target_first"] + first["p_stop_first"]
    wins = first["p_target_first"] / decided * 100 if decided > 0 else 0.0
    charges = risk.trade_charges(qty * entry, qty * target, rates)
    cost = (charges["Total"] * wins + risk.trade_charges(qty * entry, qty * stop, rates)["Total"] * (100 - wins)) / 100

    nifty = analysis.daily("^NSEI", "10y")["Close"] if symbol != "^NSEI" else None
    rm = risk.risk_metrics(df["Close"].tail(1260), nifty, risk_free / 100)
    return clean({
        "qty": qty, "limitedBy": pos["limited_by"], "needed": pos["position_value"], "share": pos["pct_capital"],
        "loss": loss, "lossShare": loss / capital * 100, "target": target, "targetMove": (target / entry - 1) * 100, "gain": gain,
        "odds": {"target": first["p_target_first"], "stop": first["p_stop_first"], "neither": first["p_neither"], "wins": wins,
                 "needed": risk.breakeven_win_rate(reward), "expected": risk.expected_value(wins, gain, loss, cost),
                 "kelly": risk.kelly_fraction(wins, reward)},
        "charges": [{"name": k, "amount": v} for k, v in charges.items()],
        "stock": {**rm, "varMoney": rm["var95"] / 100 * pos["position_value"]} if rm else None,
    })
