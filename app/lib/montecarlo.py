"""Chance of reaching a price target (say +30% or +40%) within a time window: Monte Carlo simulation.

Method - filtered historical simulation:
  1. Take the stock's daily log returns over the lookback window (default 5 years).
  2. Divide each return by the volatility at that time (EWMA, lambda 0.94). What remains are
     "shocks" that keep the stock's real fat tails and skew but not its old volatility level.
  3. Simulate thousands of future paths: draw shocks in blocks of 5 consecutive days (keeps short
     streaks together), scale them by today's volatility, and let volatility update after each day
     (with a slow pull back to its long-run level, so it neither explodes nor dies out).
  4. Drift (the expected trend) is a choice, because it matters a lot for long horizons and is the
     hardest number to estimate: "zero" (price expected to stay flat - the cautious default),
     "historical" (the stock keeps growing at its past rate) or a custom annual rate.

A closed-form check (Brownian motion with drift, reflection principle) is included so the
simulated touch probabilities can be compared against textbook math.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import norm

LAMBDA = 0.94
REVERSION = 0.02  # share of the gap to long-run variance closed each day (half-life ~35 trading days)


def ewma_variance(r: np.ndarray, lam: float = LAMBDA) -> tuple[np.ndarray, float]:
    """Variance forecast for each day (made the evening before), plus the forecast for tomorrow."""
    s2 = np.empty(len(r))
    s2[0] = np.var(r[: min(30, len(r))])
    for t in range(1, len(r)):
        s2[t] = lam * s2[t - 1] + (1 - lam) * r[t - 1] ** 2
    nxt = lam * s2[-1] + (1 - lam) * r[-1] ** 2
    return s2, float(nxt)


@dataclass
class Simulation:
    paths: np.ndarray            # (n_paths, horizon+1) prices; column 0 is today's close
    start_price: float
    sigma_now_annual: float      # today's volatility forecast, annualised
    sigma_longrun_annual: float  # average volatility over the lookback
    drift_mode: str
    drift_annual: float          # expected annual price change implied by the drift choice
    hist_cagr: float             # the stock's actual growth rate over the lookback
    mu_log_daily: float
    sigma_horizon_annual: float = float("nan")  # average volatility the simulation expects over the horizon


def simulate(close: pd.Series, horizon: int, n_paths: int = 10_000, drift: str = "zero",
             custom_annual: float = 0.0, lookback: int = 1260, block: int = 5, seed: int = 7) -> Simulation:
    close = close.dropna()
    r = np.diff(np.log(close.to_numpy(dtype=float)))[-lookback:]
    if len(r) < 120:
        raise ValueError("Need at least ~6 months of daily prices to simulate.")
    s2_hist, s2_next = ewma_variance(r)
    shocks = r / np.sqrt(s2_hist)
    shocks = (shocks - shocks.mean()) / shocks.std()
    longrun = float(np.var(r))
    years = len(r) / 252
    hist_cagr = float(np.exp(r.sum() / years) - 1)

    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(horizon / block))
    starts = rng.integers(0, len(shocks) - block, size=(n_paths, n_blocks))
    idx = (starts[:, :, None] + np.arange(block)).reshape(n_paths, -1)[:, :horizon]
    Z = shocks[idx]

    log_p = np.zeros((n_paths, horizon + 1))
    s2 = np.full(n_paths, s2_next)
    mean_log = float(r.mean())
    for t in range(horizon):
        if drift == "historical":
            mu = mean_log
        else:
            annual = custom_annual if drift == "custom" else 0.0
            mu = np.log1p(annual) / 252 - 0.5 * s2  # so the *expected* price grows at `annual`
        eps = np.sqrt(s2) * Z[:, t]
        log_p[:, t + 1] = log_p[:, t] + mu + eps
        s2 = (1 - REVERSION) * (LAMBDA * s2 + (1 - LAMBDA) * eps ** 2) + REVERSION * longrun

    start = float(close.iloc[-1])
    if drift == "historical":
        drift_annual = float(np.exp(mean_log * 252 + 0.5 * longrun * 252) - 1)
    else:
        drift_annual = custom_annual if drift == "custom" else 0.0
    # Expected variance decays geometrically from today's level to the long-run level (the EWMA step keeps the
    # expectation unchanged; only the reversion term moves it), so its average over the horizon is closed-form.
    decay = (1 - (1 - REVERSION) ** horizon) / (REVERSION * horizon)
    avg_var = longrun + (s2_next - longrun) * decay
    return Simulation(paths=start * np.exp(log_p), start_price=start,
                      sigma_now_annual=float(np.sqrt(s2_next * 252)), sigma_longrun_annual=float(np.sqrt(longrun * 252)),
                      drift_mode=drift, drift_annual=drift_annual, hist_cagr=hist_cagr, mu_log_daily=mean_log,
                      sigma_horizon_annual=float(np.sqrt(avg_var * 252)))


def _first_hit(mask: np.ndarray) -> np.ndarray:
    """Index of the first True in each row (np.nan if never)."""
    hit = mask.any(axis=1)
    first = mask.argmax(axis=1).astype(float)
    first[~hit] = np.nan
    return first


def target_table(sim: Simulation, moves_pct: list[float]) -> pd.DataFrame:
    """For each move (+30 means +30%): chance to touch it on any close, chance to end beyond it."""
    paths, start = sim.paths, sim.start_price
    rows = []
    for m in moves_pct:
        level = start * (1 + m / 100)
        touch = paths[:, 1:] >= level if m > 0 else paths[:, 1:] <= level
        end = paths[:, -1] >= level if m > 0 else paths[:, -1] <= level
        first = _first_hit(touch) + 1
        rows.append({"move_pct": m, "price": level, "p_touch": float(touch.any(axis=1).mean() * 100),
                     "p_end_beyond": float(end.mean() * 100),
                     "median_days": float(np.nanmedian(first)) if np.isfinite(first).any() else float("nan")})
    return pd.DataFrame(rows)


def target_before_stop(sim: Simulation, target: float, stop: float) -> dict:
    """Which comes first on a closing basis: the target or the stop-loss?"""
    paths = sim.paths[:, 1:]
    t_hit = _first_hit(paths >= target)
    s_hit = _first_hit(paths <= stop)
    t_first = np.isfinite(t_hit) & (~np.isfinite(s_hit) | (t_hit < s_hit))
    s_first = np.isfinite(s_hit) & (~np.isfinite(t_hit) | (s_hit <= t_hit))
    return {"p_target_first": float(t_first.mean() * 100), "p_stop_first": float(s_first.mean() * 100),
            "p_neither": float((~t_first & ~s_first).mean() * 100),
            "median_days_target": float(np.nanmedian(t_hit[t_first]) + 1) if t_first.any() else float("nan"),
            "median_days_stop": float(np.nanmedian(s_hit[s_first]) + 1) if s_first.any() else float("nan")}


def fan(sim: Simulation, quantiles=(5, 25, 50, 75, 95)) -> pd.DataFrame:
    q = np.percentile(sim.paths, quantiles, axis=0).T
    return pd.DataFrame(q, columns=[f"p{x}" for x in quantiles])


def analytic_touch(move_pct: float, sigma_annual: float, days: int, drift_annual: float = 0.0) -> float:
    """Closed-form chance (%) that log-price Brownian motion touches the barrier within `days`.

    Uses the reflection principle with drift; sigma and drift held constant (normal returns,
    continuous monitoring) - so it slightly overstates touches compared with daily closes.
    """
    s = sigma_annual / np.sqrt(252)
    m = np.log1p(drift_annual) / 252 - 0.5 * s ** 2
    b = np.log1p(move_pct / 100)
    sd = s * np.sqrt(days)
    if b > 0:
        p = norm.cdf((m * days - b) / sd) + np.exp(2 * m * b / s ** 2) * norm.cdf((-b - m * days) / sd)
    else:
        p = norm.cdf((b - m * days) / sd) + np.exp(2 * m * b / s ** 2) * norm.cdf((b + m * days) / sd)
    return float(np.clip(p, 0, 1) * 100)
