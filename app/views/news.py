"""News & sentiment for the selected stock, its sector and the market."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lib import analysis, charts, news, ui
from lib.universe import COMPANY_SECTORS, base_symbol, display_name, is_index

sym = ui.symbol()
prof = analysis.profile(sym)
sector = COMPANY_SECTORS.get(base_symbol(sym)) or prof["sector"]

stock_df = analysis.stock_headlines(sym)
sector_df = analysis.sector_headlines(sector) if sector and not is_index(sym) else news.to_frame([])
market_df = news.market_news()

st.caption("Each headline is scored from −1 (very negative) to +1 (very positive) by VADER with a finance word list "
           "(\"upgrade\", \"plunges\", \"order win\", \"SEBI probe\"…). Overall scores weight recent news more "
           "(half-life 3 days). Headline tone is a rough signal: sarcasm, context and numbers are missed.")

cols = st.columns(3)
for col, (title, frame) in zip(cols, ((display_name(sym), stock_df), (f"Sector: {sector or 'n/a'}", sector_df),
                                     ("Whole market", market_df))):
    agg = news.aggregate(frame)
    with col.container(border=True):
        st.markdown(f"**{title}**")
        ui.badge(agg["label"])
        st.markdown(f"### {agg['score']:+.2f}")
        st.caption(f"{agg['n']} headlines · {agg['positive']} positive · {agg['neutral']} neutral · {agg['negative']} negative")


def headlines(frame: pd.DataFrame, key: str) -> None:
    if frame.empty:
        st.info("No headlines found right now (feeds may be slow or the company is rarely in the news).")
        return
    daily = news.daily_sentiment(frame).tail(14)
    if len(daily) >= 2:
        a, b = st.columns([3, 2])
        with a:
            ui.chart(charts.diverging_bars(pd.to_datetime(daily["date"]).dt.strftime("%d %b"), daily["avg_sentiment"],
                                           suffix="", horizontal=False, height=280,
                                           title="Average headline tone per day (−1…+1)"), key=f"{key}_tone")
        with b:
            fig = go.Figure(go.Bar(x=pd.to_datetime(daily["date"]).dt.strftime("%d %b"), y=daily["headlines"],
                                   marker_color=charts.BLUE, hovertemplate="%{x}: %{y} headlines<extra></extra>"))
            ui.chart(charts.style(fig, height=280, title="Headlines per day (attention)", legend=False,
                                  hovermode="closest"), key=f"{key}_count")
    tone = st.segmented_control("Show", ["All", "Positive", "Negative", "Neutral"], default="All", key=f"{key}_filter") or "All"
    view = frame if tone == "All" else frame[frame["label"] == tone]
    st.dataframe(view[["published", "title", "source", "label", "sentiment", "link"]], hide_index=True, height=420,
                 column_config={"published": st.column_config.DatetimeColumn("Published (UTC)", format="DD MMM, HH:mm"),
                                "title": st.column_config.TextColumn("Headline", width="large"), "source": "Source",
                                "label": "Tone", "sentiment": st.column_config.NumberColumn("Score", format="%+.2f"),
                                "link": st.column_config.LinkColumn("Link", display_text="Open")})


t1, t2, t3, t4 = st.tabs([display_name(sym), "Sector", "Market", "Score your own headline"])
with t1:
    headlines(stock_df, "stock")
with t2:
    headlines(sector_df, "sector")
with t3:
    headlines(market_df, "market")
with t4:
    text = st.text_area("Paste any headline or short news paragraph",
                        "Brokerages upgrade the stock after strong quarterly results; shares surge 6%")
    score = news.score_text(text)
    ui.badge(news.sentiment_label(score))
    st.markdown(f"Score **{score:+.2f}**")
st.caption("Sources: Google News search, Economic Times Markets, Moneycontrol, Livemint Markets, Business Standard "
           "Markets and Yahoo Finance - all public RSS feeds, read-only. Links open the original article.")
ui.disclaimer()
