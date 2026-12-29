"""Probability lab: the direction model and its back-test, similar past setups, and simulated targets."""
from __future__ import annotations

import numpy as np
import pandas as pd

from lib import analysis, montecarlo as mc

from pages.common import BadRequest, clean, dates, heading, histogram, prices, simulation

HORIZONS = (1, 5, 20, 60)
WINDOWS = (21, 63, 126, 252)
MOVES = (5, 10, 15, 20, 30, 40, 50, -5, -10, -15, -20, -30)
DRIFTS = ("zero", "historical", "custom")


def direction(symbol: str, horizon: int = 20, threshold: float = 0.0) -> dict:
    """Chance of closing higher after `horizon` days, the walk-forward test behind it, and similar past days."""
    if horizon not in HORIZONS:
        raise BadRequest("Pick 1, 5, 20 or 60 trading days.")
    df = prices(symbol)
    rep = analysis.model(symbol, horizon, threshold / 100)
    an = analysis.analogs(symbol, horizon)
    out = {**heading(symbol, df), "horizon": horizon, "threshold": threshold, "model": None, "message": rep.message,
           "similar": None}
    if rep.ok:
        out["model"] = {
            "chance": rep.p_final, "raw": rep.p_model, "base": rep.base_rate, "weight": rep.skill_weight, "verdict": rep.verdict,
            "since": rep.test_start, "testDays": rep.n_test_rows, "accuracy": rep.accuracy, "usual": rep.baseline_accuracy,
            "auc": rep.auc, "brier": rep.brier, "brierBase": rep.brier_baseline, "sureAccuracy": rep.confident_accuracy,
            "sureShare": rep.confident_share, "calibration": rep.calibration.to_dict("records"),
            "drivers": rep.drivers.head(8)[["name", "contribution"]].to_dict("records") if not rep.drivers.empty else [],
        }
    if an.get("ok"):
        days = sorted(zip(an["dates"], an["returns"]), reverse=True)
        out["similar"] = {
            "count": an["n"], "up": an["pct_up"], "allUp": an["all_pct_up"], "median": an["median"], "allMedian": an["all_median"],
            "low": an["p10"], "high": an["p90"], "bins": histogram(an["returns"], 16),
            "days": [{"date": d, "after": r} for d, r in days],
        }
    return clean(out)


def targets(symbol: str, days: int = 126, drift: str = "zero", custom: float = 12.0, moves: tuple[int, ...] = (10, 20, 30, 40, -10, -20),
            target: float = 20.0, stop: float = 8.0) -> dict:
    """10,000 simulated paths: the chance of touching each target, the range, and target against stop."""
    if days not in WINDOWS or drift not in DRIFTS:
        raise BadRequest("Pick a window of 1, 3, 6 or 12 months and one of the three trend assumptions.")
    if not set(moves) <= set(MOVES):
        raise BadRequest("Pick targets from the list.")
    df = prices(symbol)
    price = float(df["Close"].iloc[-1])
    sim = simulation(symbol, df, days, drift, custom / 100 if drift == "custom" else 0.0)
    ends = sim.paths[:, -1]
    first = mc.target_before_stop(sim, price * (1 + target / 100), price * (1 - stop / 100))
    fan = mc.fan(sim)
    step = max(1, days // 63)
    keep = [*range(0, days, step), days]
    future = [df.index[-1], *pd.bdate_range(df.index[-1] + pd.Timedelta(days=1), periods=days)]
    past = df["Close"].tail(250)
    return clean({
        **heading(symbol, df), "days": days, "drift": drift,
        "volNow": sim.sigma_now_annual * 100, "volUsual": sim.sigma_longrun_annual * 100, "driftYear": sim.drift_annual * 100,
        "growth": sim.hist_cagr * 100, "midLow": np.percentile(ends, 25), "midHigh": np.percentile(ends, 75),
        "rows": [{"move": r.move_pct, "price": r.price, "touch": r.p_touch, "end": r.p_end_beyond, "days": r.median_days,
                  "check": mc.analytic_touch(r.move_pct, sim.sigma_horizon_annual, days, sim.drift_annual)}
                 for r in mc.target_table(sim, sorted(moves, reverse=True)).itertuples()] if moves else [],
        "past": {"date": dates(past.index), "close": past.round(2).tolist()},
        "fan": [{"day": i, "date": future[i], **{k: fan[k].iloc[i] for k in fan.columns}} for i in keep],
        "ends": histogram((ends / price - 1) * 100, 40),
        "race": {"target": target, "stop": stop, "first": first["p_target_first"], "stopFirst": first["p_stop_first"],
                 "neither": first["p_neither"], "needed": 100 / (1 + target / stop)},
    })
