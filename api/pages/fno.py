"""F&O: expected move, strategy payoffs, a theoretical chain, an uploaded option chain and implied volatility."""
from __future__ import annotations

from datetime import date, datetime

import numpy as np
import pandas as pd

from lib import analysis, indicators as ind, options as opt

from pages.common import BadRequest, clean, heading, now_ist, prices

WEEKLY = {"^NSEI": 1, "^BSESN": 3}  # Nifty expires on Tuesdays, Sensex on Thursdays; the rest on the month's last Tuesday
MAX_LEGS = 12


def default_expiry(symbol: str, now: datetime) -> date:
    today = now.date()
    if symbol in WEEKLY:
        return opt.next_weekday(today, WEEKLY[symbol])
    expiry = opt.last_weekday_of_month(today.year, today.month, 1)
    if expiry < today:
        expiry = opt.last_weekday_of_month(today.year + (today.month == 12), today.month % 12 + 1, 1)
    return expiry


def context(symbol: str, expiry: str = "", iv: float | None = None, rate: float = 6.5) -> dict:
    """Spot, time left and volatility: what every calculation on the page starts from."""
    daily = prices(symbol, "2y", least=60)
    now = now_ist()
    try:
        day = date.fromisoformat(expiry) if expiry else default_expiry(symbol, now)
    except ValueError:
        raise BadRequest("Pick an expiry date.") from None
    if day < now.date():
        raise BadRequest("Pick an expiry date that has not passed.")
    realised = float(ind.realized_vol(daily["Close"], 20).iloc[-1])
    if iv is None:
        vix = analysis.daily("^INDIAVIX", "1y") if symbol == "^NSEI" else pd.DataFrame()
        iv = round(float(vix["Close"].iloc[-1]) if not vix.empty else realised * 100, 1)
    spot = float(daily["Close"].iloc[-1])
    years = opt.years_to_expiry(day, now)
    return {"daily": daily, "expiry": day, "spot": spot, "years": years, "iv": iv / 100, "rate": rate / 100, "realised": realised,
            "step": opt.strike_step(symbol, spot), "move": float(opt.expected_move(spot, iv / 100, years * 365))}


def setup(symbol: str, expiry: str = "", iv: float | None = None, rate: float = 6.5) -> dict:
    c = context(symbol, expiry, iv, rate)
    rich = "rich" if c["iv"] > c["realised"] * 1.15 else "cheap" if c["iv"] < c["realised"] * 0.85 else "fair"
    return clean({
        **heading(symbol, c["daily"]), "expiry": c["expiry"].isoformat(), "days": c["years"] * 365, "iv": c["iv"] * 100, "rate": rate,
        "lot": opt.DEFAULT_LOT_SIZES.get(symbol, 1), "step": c["step"], "move": c["move"], "realised": c["realised"] * 100, "rich": rich,
        "presets": [{"name": name, "legs": opt.preset_legs(name, c["spot"], c["step"], c["years"], c["rate"], c["iv"])}
                    for name in opt.PRESETS],
    })


def check_legs(legs) -> list[dict]:
    if not isinstance(legs, list) or not legs:
        raise BadRequest("Add at least one leg.")
    if len(legs) > MAX_LEGS:
        raise BadRequest(f"Use up to {MAX_LEGS} legs.")
    out = []
    for leg in legs:
        try:
            row = {"type": leg["type"], "action": leg["action"], "strike": float(leg["strike"]),
                   "premium": float(leg.get("premium") or 0), "lots": int(leg["lots"])}
        except (KeyError, TypeError, ValueError):
            raise BadRequest("Every leg needs a strike and a number of lots.") from None
        if row["type"] not in ("Call", "Put", "Future") or row["action"] not in ("Buy", "Sell"):
            raise BadRequest("A leg is a call, a put or a future, bought or sold.")
        if not (0 < row["strike"] < 1e8 and 0 <= row["premium"] < 1e8 and 0 < row["lots"] <= 10_000):
            raise BadRequest("Strikes and lots must be above zero, and a premium cannot be negative.")
        out.append(row)
    return out


def payoff(symbol: str, expiry: str, iv: float, rate: float, lot: int, legs: list) -> dict:
    legs = check_legs(legs)
    c = context(symbol, expiry, iv, rate)
    spot, move = c["spot"], c["move"]
    stats = opt.strategy_stats(legs, spot, c["years"], c["rate"], c["iv"], lot)
    wide = max(4 * move, spot * 0.03)
    grid = np.linspace(spot - wide, spot + wide, 241)
    return clean({
        "spot": spot, "low": spot - move, "high": spot + move, "price": grid.round(2),
        "atExpiry": opt.strategy_pnl(legs, grid, lot), "today": opt.strategy_pnl(legs, grid, lot, c["years"], c["rate"], c["iv"]),
        "breakevens": stats["breakevens"], "chance": stats["pop"], "expected": stats["expected_pnl"], "premium": stats["net_premium"],
        "maxProfit": stats["max_profit"], "maxLoss": stats["max_loss"], "greeks": stats["greeks"],
    })


def theory(symbol: str, expiry: str, iv: float, rate: float, strikes: int = 8) -> dict:
    if not 4 <= strikes <= 20:
        raise BadRequest("Show between 4 and 20 strikes on each side.")
    c = context(symbol, expiry, iv, rate)
    chain = opt.theoretical_chain(c["spot"], c["years"], c["rate"], c["iv"], c["step"], strikes)
    return {"spot": c["spot"], "rows": [{k: round(float(v), 6) for k, v in row.items()} for row in chain.to_dict("records")]}


def implied(symbol: str, expiry: str, rate: float, kind: str, strike: float, premium: float) -> dict:
    if kind not in ("Call", "Put") or strike <= 0:
        raise BadRequest("Pick a call or a put, and a strike above zero.")
    c = context(symbol, expiry, None, rate)
    vol = opt.implied_vol(premium, c["spot"], strike, c["years"], c["rate"], kind)
    if not np.isfinite(vol):
        raise BadRequest("No volatility gives that premium: it is below the option's intrinsic value, or out of reach.")
    args = (c["spot"], strike, c["years"], c["rate"], vol, kind)
    return clean({"iv": vol * 100, "itm": opt.prob_itm(*args) * 100, **opt.bs_greeks(*args)})


def chain(symbol: str, raw: bytes) -> dict:
    """Open interest, max pain and the volatility smile from an option-chain CSV the visitor downloaded."""
    try:
        table = opt.parse_option_chain_csv(raw)
    except (ValueError, KeyError, IndexError, StopIteration) as err:
        raise BadRequest(f"Could not read that file: {err}") from None
    if table.empty:
        raise BadRequest("That file has no strikes in it.")
    spot = float(prices(symbol, "2y", least=60)["Close"].iloc[-1])
    stats = opt.chain_analytics(table, spot)
    near = table[(table["strike"] > spot * 0.9) & (table["strike"] < spot * 1.1)]
    keys = {"callOi": "call_oi", "putOi": "put_oi", "callChange": "call_chng_oi", "putChange": "put_chng_oi",
            "callIv": "call_iv", "putIv": "put_iv", "callPrice": "call_ltp", "putPrice": "put_ltp",
            "callVolume": "call_volume", "putVolume": "put_volume"}
    keys = {k: c for k, c in keys.items() if c in table}

    def rows(df: pd.DataFrame) -> list[dict]:
        return [{"strike": r["strike"], **{k: r[c] for k, c in keys.items()}} for r in df.to_dict("records")]

    return clean({
        "spot": spot, "pcr": stats["pcr_oi"], "pcrVolume": stats.get("pcr_volume"), "reading": opt.pcr_reading(stats["pcr_oi"]),
        "maxPain": stats["max_pain"], "painMove": (stats["max_pain"] / spot - 1) * 100, "callWall": stats["call_wall"],
        "putWall": stats["put_wall"], "atmIv": stats["atm_iv"], "columns": list(keys), "near": rows(near), "rows": rows(table),
    })
