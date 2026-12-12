"""Small shared UI helpers: the selected symbol, number formatting, charts, notices."""
from __future__ import annotations

import math

import pandas as pd
import streamlit as st

DEFAULT_SYMBOL = "RELIANCE.NS"


def symbol() -> str:
    return st.session_state.get("symbol", DEFAULT_SYMBOL)


def exchange() -> str:
    return st.session_state.get("exchange", "NSE")


def _indian_group(n: int) -> str:
    """1234567 -> '12,34,567' (Indian lakh/crore grouping)."""
    s = str(abs(n))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts) + "," + tail


def inr(x: float, decimals: int = 2) -> str:
    if x is None or not isinstance(x, (int, float)) or not math.isfinite(x):
        return "–"
    value = round(abs(x), decimals)
    whole = int(value)
    frac = f"{value - whole:.{decimals}f}"[1:] if decimals else ""
    return f"{'-' if x < 0 else ''}₹{_indian_group(whole)}{frac}"


def crore(x: float) -> str:
    if x is None or not math.isfinite(x):
        return "–"
    if abs(x) >= 1e7:
        return f"₹{_indian_group(int(round(x / 1e7)))} Cr"
    if abs(x) >= 1e5:
        return f"₹{x / 1e5:,.2f} L"
    return inr(x, 0)


def pct(x: float, decimals: int = 1, signed: bool = True) -> str:
    if x is None or not isinstance(x, (int, float)) or not math.isfinite(x):
        return "–"
    return f"{x:+.{decimals}f}%" if signed else f"{x:.{decimals}f}%"


def num(x: float, decimals: int = 2) -> str:
    if x is None or not isinstance(x, (int, float)) or not math.isfinite(x):
        return "–"
    return f"{x:,.{decimals}f}"


def chart(fig, key: str | None = None) -> None:
    st.plotly_chart(fig, theme=None, key=key, config={"displayModeBar": False, "scrollZoom": False})


def require(df: pd.DataFrame, what: str, min_rows: int = 2) -> None:
    if df is None or len(df) < min_rows:
        st.error(f"No market data for **{what}** right now. Check the symbol (NSE symbols like `RELIANCE`, "
                 "`TCS`, `HDFCBANK`), or try again in a minute - Yahoo Finance may be rate-limiting.",
                 icon=":material/cloud_off:")
        st.stop()


SENTIMENT_STYLE = {
    "Bullish": ("green", ":material/trending_up:"), "Mildly bullish": ("green", ":material/north_east:"),
    "Neutral": ("gray", ":material/trending_flat:"), "Mildly bearish": ("red", ":material/south_east:"),
    "Bearish": ("red", ":material/trending_down:"),
    "Strong uptrend": ("green", ":material/trending_up:"), "Uptrend": ("green", ":material/north_east:"),
    "Sideways / no clear trend": ("gray", ":material/trending_flat:"), "Downtrend": ("red", ":material/south_east:"),
    "Strong downtrend": ("red", ":material/trending_down:"),
    "Positive": ("green", ":material/sentiment_satisfied:"), "Negative": ("red", ":material/sentiment_dissatisfied:"),
    "No news": ("gray", ":material/remove:"),
}


def badge(label: str) -> None:
    color, icon = SENTIMENT_STYLE.get(label, ("gray", ":material/info:"))
    st.badge(label, icon=icon, color=color)


def disclaimer() -> None:
    st.caption(":material/info: Educational analysis, not investment advice. The app is not registered with SEBI "
               "as an investment adviser or research analyst. Probabilities come from historical patterns and can be "
               "wrong; markets change. Quotes from Yahoo Finance may be delayed.")


def price(x: float, sym: str, decimals: int = 2) -> str:
    """Rupees for stocks, plain points for indices."""
    from lib.universe import is_index
    return num(x, decimals) if is_index(sym) else inr(x, decimals)
