"""Market pulse: indices, Nifty trend, breadth, sectors, global cues and market news."""
import numpy as np
import pandas as pd
import streamlit as st

from lib import analysis, charts, data, indicators as ind, news, trend, ui
from lib.universe import GLOBAL_CUES, INDICES, LARGE_CAPS, SECTOR_INDICES


def change_over(df: pd.DataFrame, bars: int) -> float:
    if df is None or len(df) <= bars:
        return float("nan")
    return (float(df["Close"].iloc[-1]) / float(df["Close"].iloc[-1 - bars]) - 1) * 100


with st.spinner("Loading indices, sectors and large caps…"):
    idx = data.batch_history(tuple(INDICES.values()), "1y")
    sectors = data.batch_history(tuple(SECTOR_INDICES.values()), "1y")
    stocks = data.batch_history(tuple(f"{s}.NS" for s, _, _ in LARGE_CAPS), "1y")

ui.require(idx.get("^NSEI"), "NIFTY 50")
nifty = idx["^NSEI"]
as_of = nifty.index[-1]
st.caption(f"Latest bar: {as_of:%a %d %b %Y}. During market hours (9:15–15:30 IST) today's bar updates as prices move.")

cols = st.columns(4)
for col, (label, sym) in zip(cols, INDICES.items()):
    df = idx.get(sym)
    if df is None or df.empty:
        col.metric(label, "–")
        continue
    last, chg, chg_pct = data.day_change(df)
    col.metric(label, f"{last:,.2f}", f"{chg:+,.2f} ({chg_pct:+.2f}%)", border=True,
               delta_color="inverse" if sym == "^INDIAVIX" else "normal",
               chart_data=df["Close"].tail(30).round(2).tolist(), chart_type="area",
               help="India VIX is the market's expected volatility for the next 30 days; rising VIX = more fear."
               if sym == "^INDIAVIX" else None)

# --- Big picture ----------------------------------------------------------------------------
nt = analysis.trend_of("^NSEI")
mkt_news = news.market_news()
mood = news.aggregate(mkt_news)
adv = sum(1 for df in stocks.values() if len(df) > 1 and df["Close"].iloc[-1] > df["Close"].iloc[-2])
dec = sum(1 for df in stocks.values() if len(df) > 1 and df["Close"].iloc[-1] < df["Close"].iloc[-2])
above50 = np.mean([df["Close"].iloc[-1] > ind.sma(df["Close"], 50).iloc[-1] for df in stocks.values() if len(df) > 50]) * 100
above200 = np.mean([df["Close"].iloc[-1] > ind.sma(df["Close"], 200).iloc[-1] for df in stocks.values() if len(df) > 200]) * 100
vix_last = float(idx["^INDIAVIX"]["Close"].iloc[-1]) if "^INDIAVIX" in idx else float("nan")

st.subheader("The big picture")
c1, c2, c3, c4 = st.columns(4)
with c1.container(border=True):
    st.markdown("**Nifty trend**")
    if nt:
        ui.badge(nt.label)
        st.caption(f"Score {nt.score:+.0f} of ±100 · same side of the 50-day average for {nt.age_days} trading days")
with c2.container(border=True):
    st.markdown("**Breadth (large caps today)**")
    st.markdown(f"### {adv} up · {dec} down")
    st.caption(f"{above50:.0f}% above their 50-day average · {above200:.0f}% above their 200-day average")
with c3.container(border=True):
    st.markdown("**Fear gauge (India VIX)**")
    regime = ("calm" if vix_last < 13 else "normal" if vix_last < 18 else "nervous" if vix_last < 24 else "fearful")
    st.markdown(f"### {vix_last:.1f} · {regime}")
    st.caption("Implies Nifty's typical daily move ≈ ±" + f"{vix_last / np.sqrt(252):.2f}%")
with c4.container(border=True):
    st.markdown("**News mood (market headlines)**")
    ui.badge(mood["label"])
    st.caption(f"Score {mood['score']:+.2f} on −1…+1 · {mood['n']} headlines "
               f"({mood['positive']} positive, {mood['negative']} negative)")

# --- Sectors --------------------------------------------------------------------------------
st.subheader("Sector performance")
period = st.segmented_control("Period", ["1 day", "1 week", "1 month", "3 months", "1 year"], default="1 day",
                              key="sector_period") or "1 day"
bars = {"1 day": 1, "1 week": 5, "1 month": 21, "3 months": 63, "1 year": 250}[period]
sec_rows = [{"sector": name, "change": change_over(sectors.get(sym), bars),
             "trend": trend.analyze_trend(sectors[sym]).label if sym in sectors and len(sectors[sym]) > 60 else "–"}
            for name, sym in SECTOR_INDICES.items()]
sec = pd.DataFrame(sec_rows).dropna(subset=["change"]).sort_values("change", ascending=False)
left, right = st.columns([3, 2])
with left:
    ui.chart(charts.diverging_bars(sec["sector"], sec["change"], title=f"NSE sector indices, change over {period}"))
with right:
    st.dataframe(sec.rename(columns={"sector": "Sector", "change": f"Change ({period})", "trend": "Trend"}),
                 hide_index=True, column_config={f"Change ({period})": st.column_config.NumberColumn(format="%+.2f%%")})
    st.caption("Money rotating into a sector often shows up first as that sector's index trending while Nifty is flat.")

# --- Movers ---------------------------------------------------------------------------------
st.subheader("Large-cap movers today")
movers = pd.DataFrame([{"Stock": name, "Symbol": sym, "Sector": sector,
                        "Price": float(stocks[f"{sym}.NS"]["Close"].iloc[-1]),
                        "Change %": change_over(stocks[f"{sym}.NS"], 1), "1 month %": change_over(stocks[f"{sym}.NS"], 21)}
                       for sym, name, sector in LARGE_CAPS if f"{sym}.NS" in stocks]).dropna(subset=["Change %"])
cfg = {"Price": st.column_config.NumberColumn(format="₹%.2f"),
       "Change %": st.column_config.NumberColumn(format="%+.2f%%"),
       "1 month %": st.column_config.NumberColumn(format="%+.2f%%")}
g, l = st.columns(2)
g.markdown("**Top gainers**")
g.dataframe(movers.nlargest(6, "Change %"), hide_index=True, column_config=cfg)
l.markdown("**Top losers**")
l.dataframe(movers.nsmallest(6, "Change %"), hide_index=True, column_config=cfg)

# --- Global cues ----------------------------------------------------------------------------
st.subheader("Global cues")
st.caption("Indian markets often react to the overnight US session, Asian markets in the morning, crude oil "
           "(India imports most of its oil), the rupee and US bond yields (foreign fund flows).")
glob = data.batch_history(tuple(GLOBAL_CUES.values()), "3mo")
grows = []
for name, sym in GLOBAL_CUES.items():
    df = glob.get(sym)
    if df is None or df.empty:
        continue
    grows.append({"Market": name, "Last": float(df["Close"].iloc[-1]), "1 day %": change_over(df, 1),
                  "1 week %": change_over(df, 5), "1 month %": change_over(df, 21),
                  "As of": df.index[-1].strftime("%d %b"), "30 days": df["Close"].tail(30).tolist()})
st.dataframe(pd.DataFrame(grows), hide_index=True, column_config={
    "Last": st.column_config.NumberColumn(format="%.2f"),
    "1 day %": st.column_config.NumberColumn(format="%+.2f%%"),
    "1 week %": st.column_config.NumberColumn(format="%+.2f%%"),
    "1 month %": st.column_config.NumberColumn(format="%+.2f%%"),
    "30 days": st.column_config.LineChartColumn("Last 30 days", width="medium"),
})

# --- Nifty chart + headlines ----------------------------------------------------------------
st.subheader("Nifty 50 – last 6 months")
n6 = ind.add_all(analysis.daily("^NSEI", "2y")).tail(126)
ui.chart(charts.price_chart(n6, overlays={"50-day avg": (n6["sma50"], charts.BLUE),
                                          "200-day avg": (n6["sma200"], charts.VIOLET)},
                            show_volume=False, show_macd=False, height=480))

st.subheader("Market headlines")
if mkt_news.empty:
    st.info("News feeds did not respond. Try again in a minute.")
else:
    st.dataframe(mkt_news.head(15)[["published", "title", "source", "label", "sentiment", "link"]], hide_index=True,
                 column_config={"published": st.column_config.DatetimeColumn("Published (UTC)", format="DD MMM, HH:mm"),
                                "title": st.column_config.TextColumn("Headline", width="large"),
                                "label": "Tone", "sentiment": st.column_config.NumberColumn("Score", format="%+.2f"),
                                "link": st.column_config.LinkColumn("Link", display_text="Open")})
ui.disclaimer()
