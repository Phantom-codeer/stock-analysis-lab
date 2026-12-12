"""Intraday: today's session with VWAP, opening range, pivots, relative volume and touch probabilities."""
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import streamlit as st

from lib import analysis, charts, data, intraday as intra, ui
from lib.universe import display_name

sym = ui.symbol()
a, b, c = st.columns(3)
interval = a.segmented_control("Candle size", ["1m", "5m", "15m"], default="5m", key="intra_iv") or "5m"
orb_minutes = b.segmented_control("Opening range", [15, 30], default=15, key="orb", format_func=lambda m: f"first {m} min") or 15
sessions = c.segmented_control("Sessions on chart", [1, 2, 3], default=1, key="intra_days") or 1

raw = data.history(sym, "5d" if interval == "1m" else "1mo", interval)
ui.require(raw, f"{sym} ({interval} candles)", 5)
daily = analysis.daily(sym, "2y")
df = intra.add_intraday_indicators(raw)
session = intra.last_session(df)
session_day = session.index[0].normalize()

now = datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None)
is_live = session_day.date() == now.date() and intra.minutes_left(now) > 0 and now.weekday() < 5
spot = float(session["Close"].iloc[-1])
prev = daily[daily.index < session_day]
prev_close = float(prev["Close"].iloc[-1]) if len(prev) else float(session["Open"].iloc[0])

if is_live:
    mins = intra.minutes_left(now)
    piv_src = prev.iloc[-1] if len(prev) else session.iloc[0]
    st.success(f"Market open · {mins} minutes to the 15:30 close · last candle {session.index[-1]:%H:%M} IST "
               "(Yahoo data can lag a few minutes).", icon=":material/radio_button_checked:")
else:
    mins = intra.SESSION_MINUTES
    piv_src = pd.Series({"High": session["High"].max(), "Low": session["Low"].min(), "Close": spot})
    st.info(f"Market closed. Showing the last session ({session_day:%a %d %b}). Pivot levels and touch chances below "
            "are for the **next** session, from its open.", icon=":material/bedtime:")
piv = intra.pivots(float(piv_src["High"]), float(piv_src["Low"]), float(piv_src["Close"]))

vwap = float(session["vwap"].iloc[-1])
orb = intra.opening_range(session, orb_minutes)
rvol = intra.relative_volume(df)
last = session.iloc[-1]
score, label, notes = intra.intraday_bias(spot, vwap, orb, float(last["ema9"]), float(last["ema21"]), piv["cpr"],
                                          float(last["rsi14"]))
dvol = intra.parkinson_daily_vol(daily)

st.markdown(f"**{display_name(sym)}** · {session_day:%d %b %Y}")
m = st.columns(5)
m[0].metric("Last price", ui.price(spot, sym), f"{(spot / prev_close - 1) * 100:+.2f}% today", border=True,
            help="Change vs the previous session's close.")
m[1].metric("VWAP", ui.price(vwap, sym) if np.isfinite(vwap) else "–",
            f"price {(spot / vwap - 1) * 100:+.2f}% away" if np.isfinite(vwap) else "no volume (index)",
            delta_color="off", delta_arrow="off", border=True, help="Average price paid today, weighted by volume. Institutions often "
                                                 "judge their fills against it; above VWAP = buyers in control.")
m[2].metric(f"First-{orb_minutes}-min high", f"{orb[0]:,.2f}" if np.isfinite(orb[0]) else "–",
            f"low {orb[1]:,.2f}" if np.isfinite(orb[1]) else None, delta_color="off", delta_arrow="off", border=True,
            help="High and low of the first minutes. A break above/below often sets the day's direction.")
m[3].metric("Relative volume", f"{rvol:.1f}×" if np.isfinite(rvol) else "–", "vs last 5 sessions",
            delta_color="off", delta_arrow="off", border=True, help="Today's volume so far vs the average by this time of day.")
m[4].metric("Expected move left today" if is_live else "Typical full-day range",
            f"± {spot * dvol * np.sqrt(mins / intra.SESSION_MINUTES):,.2f}",
            f"± {dvol * np.sqrt(mins / intra.SESSION_MINUTES) * 100:.2f}% (1 SD)", delta_color="off", delta_arrow="off", border=True,
            help="One standard deviation from the stock's recent high-low ranges (Parkinson volatility).")

with st.container(border=True):
    x, y = st.columns([1, 3])
    with x:
        st.markdown("**Intraday bias**")
        ui.badge(label)
        st.caption(f"Score {score:+.0f} of ±5")
    y.markdown("Signals: " + " · ".join(notes) + ".  \nA vote of five common intraday signals - it describes the "
               "session so far, it does not predict the close.")

days = sorted(df.index.normalize().unique())[-sessions:]
view = df[df.index.normalize().isin(days)]
levels = [(piv["classic"][k], k) for k in ("R2", "R1", "Pivot", "S1", "S2")]
if np.isfinite(orb[0]):
    levels += [(orb[0], "ORB high"), (orb[1], "ORB low")]
overlays = {"9 EMA": (view["ema9"], charts.ORANGE), "21 EMA": (view["ema21"], charts.VIOLET)}
if view["vwap"].notna().any():
    overlays = {"VWAP": (view["vwap"], charts.BLUE), **overlays}
ui.chart(charts.price_chart(view, overlays=overlays, levels=levels, show_macd=False, intraday=True, height=620))

st.subheader("Levels to watch")
rows = []
for group, lv in (("Classic pivot", piv["classic"]), ("Camarilla", piv["camarilla"]), ("CPR", {k: v for k, v in piv["cpr"].items() if k != "width_pct"})):
    for name, level in lv.items():
        rows.append({"Level": f"{group} {name}", "Price": level, "Distance %": (level / spot - 1) * 100,
                     "Chance to touch": intra.touch_probability(spot, level, dvol, mins)})
if np.isfinite(orb[0]):
    for name, level in (("Opening range high", orb[0]), ("Opening range low", orb[1])):
        rows.append({"Level": name, "Price": level, "Distance %": (level / spot - 1) * 100,
                     "Chance to touch": intra.touch_probability(spot, level, dvol, mins)})
levels_df = pd.DataFrame(rows).sort_values("Price", ascending=False)
st.dataframe(levels_df, hide_index=True, column_config={
    "Price": st.column_config.NumberColumn(format="₹%.2f"),
    "Distance %": st.column_config.NumberColumn(format="%+.2f%%"),
    "Chance to touch": st.column_config.ProgressColumn("Chance to touch before close" if is_live else "Chance to touch next session",
                                                       format="%.0f%%", min_value=0, max_value=100)})
st.caption(f"CPR width {piv['cpr']['width_pct']:.2f}% - a narrow central pivot range (under ~0.25%) often comes before a "
           "trending day, a wide one before a sideways day. Touch chances treat the rest of the session as a random walk "
           "at the stock's recent intraday volatility; news and order flow can change that in minutes.")
st.warning("Intraday trading has the highest costs and the lowest odds of any style. SEBI's studies found most "
           "intraday and F&O traders lose money. Always trade with a stop-loss and size positions from the *Risk* page.",
           icon=":material/warning:")
ui.disclaimer()
