"""One overall outlook from several kinds of evidence.

This is a weighted scorecard, not a probability: each part is scaled to -100..+100 and the
weights reflect how much each kind of evidence usually matters for a multi-week view.

    Trend            35%   trend score (see trend.py)
    Market & sector  20%   Nifty's trend and the stock's sector index trend
    Momentum         15%   RSI, MACD histogram, Supertrend direction
    Model            15%   skill-weighted probability of being higher in 20 trading days
    News             15%   recency-weighted headline sentiment, damped when there are few headlines
"""
from __future__ import annotations

import numpy as np
import pandas as pd

WEIGHTS = {"Trend": 0.35, "Market & sector": 0.20, "Momentum": 0.15, "Model": 0.15, "News": 0.15}
LABELS = [(40, "Bullish"), (15, "Mildly bullish"), (-15, "Neutral"), (-40, "Mildly bearish"), (-101, "Bearish")]


def outlook_label(score: float) -> str:
    for cutoff, label in LABELS:
        if score >= cutoff:
            return label
    return LABELS[-1][1]


def momentum_score(last: pd.Series) -> tuple[float, str]:
    """RSI (+/-50), MACD histogram relative to ATR (+/-30), Supertrend direction (+/-20)."""
    parts, notes = 0.0, []
    rsi_v = last.get("rsi14", np.nan)
    if pd.notna(rsi_v):
        rsi_pts = float(np.clip((rsi_v - 50) / 20, -1, 1) * 50)
        if rsi_v > 75:  # stretched: momentum is strong but a pause is more likely
            rsi_pts -= (rsi_v - 75) * 2
        elif rsi_v < 25:
            rsi_pts += (25 - rsi_v) * 2
        parts += rsi_pts
        notes.append(f"RSI {rsi_v:.0f}")
    hist, atr_v = last.get("hist", np.nan), last.get("atr14", np.nan)
    if pd.notna(hist) and pd.notna(atr_v) and atr_v > 0:
        parts += float(np.clip(hist / (0.2 * atr_v), -1, 1) * 30)
        notes.append(f"MACD histogram {'positive' if hist > 0 else 'negative'}")
    st_dir = last.get("st_dir", 0)
    if st_dir:
        parts += 20 * st_dir
        notes.append(f"Supertrend {'up' if st_dir > 0 else 'down'}")
    return float(np.clip(parts, -100, 100)), ", ".join(notes)


def news_score(agg: dict) -> tuple[float, str]:
    if not agg or agg.get("n", 0) == 0:
        return 0.0, "no recent headlines"
    damp = min(1.0, agg["n"] / 8)
    return float(np.clip(agg["score"] * 200 * damp, -100, 100)), (
        f"{agg['n']} headlines: {agg['positive']} positive, {agg['negative']} negative")


def model_score(p_final: float, horizon: int) -> tuple[float, str]:
    if not np.isfinite(p_final):
        return 0.0, "model unavailable"
    return float(np.clip((p_final - 0.5) * 400, -100, 100)), f"{p_final:.0%} chance higher in {horizon} days (skill-weighted)"


def composite(parts: dict[str, tuple[float, str]]) -> dict:
    """parts: {name: (score, detail)} -> overall score, label and a table of contributions."""
    rows = []
    total_w = sum(WEIGHTS[k] for k in parts)
    for name, (score, detail) in parts.items():
        w = WEIGHTS[name] / total_w
        rows.append({"part": name, "score": score, "weight": w, "contribution": score * w, "detail": detail})
    table = pd.DataFrame(rows)
    overall = float(table["contribution"].sum()) if not table.empty else 0.0
    return {"score": overall, "label": outlook_label(overall), "table": table}
