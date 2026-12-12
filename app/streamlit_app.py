"""Stock Analysis Lab: market analysis for Indian stocks (NSE/BSE), F&O and intraday.

Run locally:   python scripts/run_app.py      (or: streamlit run app/streamlit_app.py)
Deploy:        Streamlit Community Cloud -> main file path = app/streamlit_app.py
"""
import streamlit as st

from lib import ui
from lib.universe import INDICES, base_symbol, display_name, normalize_symbol, picker_options

st.set_page_config(page_title="Stock Analysis Lab", page_icon=":material/candlestick_chart:", layout="wide",
                   initial_sidebar_state="expanded")

PAGES = {
    "Markets": [
        st.Page("views/market.py", title="Market pulse", icon=":material/monitoring:", default=True),
        st.Page("views/scanner.py", title="Trend scanner", icon=":material/radar:"),
    ],
    "Selected stock": [
        st.Page("views/stock.py", title="Stock analysis", icon=":material/candlestick_chart:"),
        st.Page("views/probability.py", title="Probability lab", icon=":material/casino:"),
        st.Page("views/news.py", title="News & sentiment", icon=":material/newspaper:"),
        st.Page("views/risk.py", title="Risk & position size", icon=":material/shield:"),
    ],
    "Trading": [
        st.Page("views/intraday.py", title="Intraday", icon=":material/timer:"),
        st.Page("views/options.py", title="F&O options", icon=":material/stacked_line_chart:"),
    ],
    "About": [st.Page("views/about.py", title="How it works", icon=":material/menu_book:")],
}
SUBTITLES = {
    "Market pulse": "Where Indian markets stand today: indices, sectors, breadth, global cues and the news mood.",
    "Trend scanner": "Scan many stocks at once for uptrends, breakouts and pullbacks.",
    "Stock analysis": "Today's move, the chart, the trend, past ups and downs, and one overall outlook.",
    "Probability lab": "The chance of going up or down, and of reaching a target - with an honest back-test.",
    "News & sentiment": "Headlines about the stock, its sector and the market, scored for tone.",
    "Risk & position size": "How much to buy, where to put the stop, what the trade costs, and the odds it works.",
    "Intraday": "Today's session: VWAP, opening range, pivots, and the chance of touching a level before the close.",
    "F&O options": "Option pricing, Greeks, strategy payoffs, probability of profit and option-chain analysis.",
    "How it works": "The methods behind every number, their limits, and the data sources.",
}

page = st.navigation(PAGES)

options = picker_options()
current = st.session_state.get("symbol", ui.DEFAULT_SYMBOL)
current_label = next((o for o in options if o.endswith(f"({base_symbol(current)})") or o.endswith(f"({current})")), None)
if current_label is None:
    current_label = f"{display_name(current)} ({current})"
    options = [current_label] + options

with st.sidebar:
    st.markdown("### :material/candlestick_chart: Stock Analysis Lab")
    choice = st.selectbox("Stock or index", options, index=options.index(current_label), accept_new_options=True,
                          help="Pick from the list or type any NSE symbol (e.g. `IRCTC`, `TATAPOWER`, `DMART`). "
                               "Add `.BO` for a BSE-only stock.")
    exch = st.segmented_control("Exchange", ["NSE", "BSE"], default=ui.exchange(), key="exchange_pick",
                                help="Used when you type a bare symbol.") or "NSE"
    st.session_state["exchange"] = exch
    sym = normalize_symbol(choice, exch)
    if sym and sym != st.session_state.get("symbol"):
        st.session_state["symbol"] = sym
        st.rerun()
    st.caption(f"Selected: **{display_name(ui.symbol())}** · `{ui.symbol()}`")
    st.divider()
    st.caption("Read-only analysis: the app never logs in to a broker or your Demat account and cannot place orders.")
    st.caption("Data: Yahoo Finance (prices, may be delayed) · news RSS from Google News, Economic Times, "
               "Moneycontrol, Livemint, Business Standard.")
    st.caption(f"Indices: {', '.join(INDICES)}")

st.title(page.title)
if page.title in SUBTITLES:
    st.caption(SUBTITLES[page.title])

page.run()
