"""Trend scanner: rank many stocks by trend, momentum and breakout signals."""
import numpy as np
import pandas as pd
import streamlit as st

from lib import charts, data, indicators as ind, trend, ui
from lib.universe import COMPANY_NAMES, COMPANY_SECTORS, LARGE_CAPS, base_symbol, normalize_symbol


@st.cache_data(ttl=600, show_spinner="Scanning…")
def scan(symbols: tuple[str, ...]) -> pd.DataFrame:
    frames = data.batch_history(symbols, "2y")
    rows = []
    for sym in symbols:
        df = frames.get(sym)
        if df is None or len(df) < 60:
            continue
        d = ind.add_all(df)
        last = d.iloc[-1]
        tr = trend.analyze_trend(d)
        close = float(last["Close"])

        def ret(bars):
            return (close / float(d["Close"].iloc[-1 - bars]) - 1) * 100 if len(d) > bars else np.nan

        base = base_symbol(sym)
        rows.append({
            "Symbol": base, "Company": COMPANY_NAMES.get(base, base), "Sector": COMPANY_SECTORS.get(base, ""),
            "Price": close, "1D %": ret(1), "1W %": ret(5), "1M %": ret(21), "3M %": ret(63),
            "Trend score": tr.score, "Trend": tr.label, "Trend age (days)": tr.age_days,
            "RSI": float(last["rsi14"]),
            "From 52W high %": (close / float(last["high_252"]) - 1) * 100,
            "Volume vs avg": float(last["Volume"] / last["avg_vol20"]) if last["avg_vol20"] > 0 else np.nan,
            "Above 200D avg": bool(pd.notna(last["sma200"]) and close > last["sma200"]),
            "yahoo": sym,
        })
    return pd.DataFrame(rows)


SCREENS = {
    "All": lambda t: t,
    "Strong uptrends": lambda t: t[t["Trend score"] >= 50],
    "Fresh uptrends (≤ 20 days old)": lambda t: t[(t["Trend score"] >= 20) & (t["Trend age (days)"] <= 20)],
    "Near 52-week high on high volume": lambda t: t[(t["From 52W high %"] >= -3) & (t["Volume vs avg"] >= 1.3)],
    "Pullback in an uptrend": lambda t: t[t["Above 200D avg"] & (t["Trend score"] > 0) & (t["RSI"] < 45)],
    "Oversold (RSI < 30)": lambda t: t[t["RSI"] < 30],
    "Downtrends": lambda t: t[t["Trend score"] <= -20],
}
HELP = {
    "Strong uptrends": "Trend score 50 or more: price above rising averages, steady slope, higher highs and lows.",
    "Fresh uptrends (≤ 20 days old)": "Recently turned up - earlier in the move, but less proven.",
    "Near 52-week high on high volume": "Within 3% of the 52-week high with volume 1.3× normal - a possible breakout.",
    "Pullback in an uptrend": "Long-term uptrend (above the 200-day average) that has dipped (RSI under 45) - "
                              "the classic 'buy the dip' setup. Can also be the start of a reversal.",
    "Oversold (RSI < 30)": "Sold hard recently. Bounces are common but catching falling knives is risky.",
    "Downtrends": "Trend score −20 or lower. Avoid buying, or treat as short/hedge candidates in F&O.",
}

a, b = st.columns([1, 2])
universe = a.radio("Stocks to scan", [f"Large caps ({len(LARGE_CAPS)} NSE stocks)", "My own list"], horizontal=False)
if universe == "My own list":
    raw = b.text_area("NSE symbols, separated by commas or new lines",
                      "IRCTC, TATAPOWER, DMART, PIDILITIND, POLYCAB, DIXON, BSE, CDSL, ZYDUSLIFE, VBL")
    symbols = tuple(dict.fromkeys(normalize_symbol(s, ui.exchange()) for s in raw.replace("\n", ",").split(",") if s.strip()))
else:
    symbols = tuple(f"{s}.NS" for s, _, _ in LARGE_CAPS)
    b.caption("Large, liquid NSE stocks across sectors. Switch to *My own list* to scan any symbols.")

table = scan(symbols)
if table.empty:
    st.error("No data came back for these symbols. Check the spelling (NSE symbols like `TATAPOWER`).")
    st.stop()
missing = len(symbols) - len(table)
if missing:
    st.caption(f"{missing} symbol(s) returned no data and were skipped.")

screen = st.segmented_control("Screen", list(SCREENS), default="All", key="screen") or "All"
if screen in HELP:
    st.caption(HELP[screen])
view = SCREENS[screen](table).sort_values("Trend score", ascending=False)

c = st.columns(4)
c[0].metric("Stocks scanned", len(table), border=True)
c[1].metric("In an uptrend", int((table["Trend score"] >= 20).sum()), border=True)
c[2].metric("In a downtrend", int((table["Trend score"] <= -20).sum()), border=True)
c[3].metric("Above 200-day average", f"{table['Above 200D avg'].mean():.0%}", border=True)

st.markdown(f"**{len(view)} match{'es' if len(view) != 1 else ''}** · click a row to open it in *Stock analysis*.")
event = st.dataframe(
    view.drop(columns=["yahoo"]), hide_index=True, on_select="rerun", selection_mode="single-row", key="scan_table",
    column_config={
        "Price": st.column_config.NumberColumn(format="₹%.2f"),
        "1D %": st.column_config.NumberColumn(format="%+.1f%%"), "1W %": st.column_config.NumberColumn(format="%+.1f%%"),
        "1M %": st.column_config.NumberColumn(format="%+.1f%%"), "3M %": st.column_config.NumberColumn(format="%+.1f%%"),
        "Trend score": st.column_config.ProgressColumn(format="%+.0f", min_value=-100, max_value=100),
        "RSI": st.column_config.NumberColumn(format="%.0f"),
        "From 52W high %": st.column_config.NumberColumn(format="%+.1f%%"),
        "Volume vs avg": st.column_config.NumberColumn(format="%.1f×"),
    })
rows = event.selection.rows if event and event.selection else []
if rows:
    st.session_state["symbol"] = view.iloc[rows[0]]["yahoo"]
    st.switch_page("views/stock.py")

if len(view):
    top = view.head(20)
    ui.chart(charts.diverging_bars(top["Company"], top["Trend score"], suffix="",
                                   title=f"Trend score (−100…+100), top {len(top)} in this screen"))
ui.disclaimer()
