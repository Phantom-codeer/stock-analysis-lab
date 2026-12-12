"""Stock analysis: today's move, overall outlook, chart, trend, past ups and downs, fundamentals, drivers."""
import numpy as np
import pandas as pd
import streamlit as st

from lib import analysis, charts, data, history, trend, ui
from lib.universe import GLOBAL_CUES, display_name, is_index

sym = ui.symbol()
df = analysis.daily_with_indicators(sym, "10y")
ui.require(df, sym, 30)
prof = analysis.profile(sym)
info = prof["info"]
last = df.iloc[-1]
price, chg, chg_pct = data.day_change(df)

st.markdown(f"## {prof['name']}  \n"
            f"<span style='color:#666'>`{sym}`{' · ' + prof['sector'] if prof['sector'] else ''}"
            f"{' · ' + prof['industry'] if prof['industry'] else ''} · last bar {df.index[-1]:%d %b %Y}</span>",
            unsafe_allow_html=True)

# --- Today ----------------------------------------------------------------------------------
prev_close = float(df["Close"].iloc[-2])
gap = (float(last["Open"]) / prev_close - 1) * 100
atr_pct = float(last["atr14"]) / prev_close * 100
move_vs_typical = abs(chg_pct) / atr_pct if atr_pct > 0 else float("nan")
rng52 = (price - last["low_252"]) / (last["high_252"] - last["low_252"]) * 100 if last["high_252"] > last["low_252"] else np.nan
dec = 0 if price >= 1000 else 1 if price >= 100 else 2
c = st.columns(5)
c[0].metric("Price", ui.price(price, sym), f"{chg:+,.2f} ({chg_pct:+.2f}%)", border=True)
c[1].metric("Day low – high", f"{last['Low']:,.{dec}f}–{last['High']:,.{dec}f}", f"gap at open {gap:+.2f}%",
            delta_color="off", delta_arrow="off", border=True, help="Gap at open: today's open vs yesterday's close.")
c[2].metric("Move vs a typical day", f"{move_vs_typical:.1f}×" if np.isfinite(move_vs_typical) else "–",
            help=f"A typical day (14-day ATR) moves about {atr_pct:.1f}%. Above 1.5× is an unusually big day.", border=True)
if last["Volume"] > 0 and last["avg_vol20"] > 0:
    c[3].metric("Volume vs 20-day avg", f"{last['Volume'] / last['avg_vol20']:.1f}×",
                help="Big moves on high volume are more meaningful than on thin volume.", border=True)
else:
    c[3].metric("Volume vs 20-day avg", "–", help="Yahoo reports no volume for this index.", border=True)
c[4].metric("Position in 52-week range", f"{rng52:.0f}%" if np.isfinite(rng52) else "–",
            f"{last['low_252']:,.0f} – {last['high_252']:,.0f}", delta_color="off", delta_arrow="off", border=True,
            help="0% = at the 52-week low, 100% = at the 52-week high.")

# --- Overall outlook ------------------------------------------------------------------------
with st.container(border=True):
    st.markdown("#### Overall outlook (next few weeks)")
    out = analysis.outlook(sym)
    if out:
        a, b = st.columns([1, 2])
        with a:
            ui.badge(out["label"])
            st.markdown(f"### {out['score']:+.0f} <span style='font-size:0.9rem;color:#666'>on a −100…+100 scale</span>",
                        unsafe_allow_html=True)
            rep = out["model"]
            if rep.ok:
                st.caption(f"Chance of being higher in 20 trading days: **{rep.p_final:.0%}** "
                           f"(historical base rate {rep.base_rate:.0%}). {rep.verdict}")
            st.caption("A weighted scorecard of five kinds of evidence, not a promise. See *How it works*.")
        with b:
            t = out["table"]
            ui.chart(charts.diverging_bars(t["part"] + " (" + (t["weight"] * 100).round().astype(int).astype(str) + "%)",
                                           t["score"], suffix="", title="Score of each part (−100…+100) and its weight"))
        st.dataframe(out["table"][["part", "score", "weight", "contribution", "detail"]], hide_index=True,
                     column_config={"part": "Evidence", "score": st.column_config.NumberColumn("Score", format="%+.0f"),
                                    "weight": st.column_config.NumberColumn("Weight", format="percent"),
                                    "contribution": st.column_config.NumberColumn("Adds to total", format="%+.1f"),
                                    "detail": st.column_config.TextColumn("Why", width="large")})

tab_chart, tab_trend, tab_hist, tab_fund, tab_drivers = st.tabs(
    ["Chart", "Trend & levels", "Past ups & downs", "Fundamentals", "What moves it"])

# --- Chart ----------------------------------------------------------------------------------
with tab_chart:
    a, b = st.columns([1, 2])
    span = a.segmented_control("Period", ["3M", "6M", "1Y", "2Y", "5Y", "10Y"], default="1Y", key="chart_span") or "1Y"
    layers = b.pills("Show", ["20-day avg", "50-day avg", "200-day avg", "Bollinger band", "Supertrend",
                              "Support/resistance", "Volume", "RSI", "MACD"],
                     default=["50-day avg", "200-day avg", "Volume", "RSI", "MACD"], selection_mode="multi", key="chart_layers")
    bars = {"3M": 63, "6M": 126, "1Y": 252, "2Y": 504, "5Y": 1260, "10Y": 2520}[span]
    view = df.tail(bars)
    overlays = {}
    for name, col, color in (("20-day avg", "sma20", charts.ORANGE), ("50-day avg", "sma50", charts.BLUE),
                             ("200-day avg", "sma200", charts.VIOLET)):
        if name in layers:
            overlays[name] = (view[col], color)
    if "Supertrend" in layers:
        overlays["Supertrend"] = (view["supertrend"], charts.YELLOW)
    levels = []
    if "Support/resistance" in layers:
        sr = trend.support_resistance(df)
        levels = [(r.level, f"{r.kind[0].upper()} {r.level:,.0f}") for r in sr.itertuples()]
    ui.chart(charts.price_chart(view, overlays=overlays,
                                bands=(view["bb_upper"], view["bb_lower"]) if "Bollinger band" in layers else None,
                                levels=levels, show_volume="Volume" in layers, show_rsi="RSI" in layers,
                                show_macd="MACD" in layers, height=680))
    st.caption("Hollow candles closed higher than they opened, filled candles closed lower. "
               "RSI above 70 = stretched up, below 30 = stretched down.")

# --- Trend ----------------------------------------------------------------------------------
with tab_trend:
    tr = trend.analyze_trend(df.tail(600))
    a, b, c3, d = st.columns(4)
    with a.container(border=True):
        st.markdown("**Trend**")
        ui.badge(tr.label)
        st.caption(f"Score {tr.score:+.0f} of ±100")
    b.metric("Trend age", f"{tr.age_days} days", f"since {tr.since:%d %b %Y}" if tr.since is not None else None,
             delta_color="off", delta_arrow="off", border=True, help="Trading days the price has stayed on the same side of its 50-day average.")
    c3.metric("60-day slope", ui.pct(tr.slope_annual * 100, 0) + " / yr", f"fit R² {tr.r2:.2f}", delta_color="off", delta_arrow="off",
              border=True, help="Where a straight line through the last 60 closes points, annualised. R² near 1 = a clean, steady trend.")
    d.metric("ADX", ui.num(tr.adx, 0), "strong trend" if tr.adx >= 25 else "weak / no trend", delta_color="off", delta_arrow="off", border=True)
    comp = pd.DataFrame(tr.components)
    left, right = st.columns([1, 1])
    with left:
        ui.chart(charts.diverging_bars(comp["part"], comp["points"], suffix=" pts", title="What makes up the trend score"))
        st.dataframe(comp, hide_index=True, column_config={
            "part": "Evidence", "points": st.column_config.NumberColumn("Points", format="%+.1f"),
            "max": st.column_config.NumberColumn("Max ±"), "detail": st.column_config.TextColumn("Detail", width="large")})
    with right:
        recent = df["Close"].tail(120)
        series = {"Close": (recent, charts.TEXT)}
        if tr.fitted is not None and not tr.fitted.empty:
            series["60-day trend line"] = (tr.fitted, charts.ORANGE)
        ui.chart(charts.line(series, title="Last 6 months with the fitted 60-day trend line", height=330))
        st.markdown("**Support and resistance zones** (where the price turned before)")
        sr = trend.support_resistance(df)
        st.dataframe(sr, hide_index=True, column_config={
            "level": st.column_config.NumberColumn("Level", format="₹%.2f"), "kind": "Type", "touches": "Turns there",
            "last_touch": st.column_config.DateColumn("Last turn", format="DD MMM YYYY"),
            "distance_pct": st.column_config.NumberColumn("Distance", format="%+.1f%%")})

# --- Past ups and downs ---------------------------------------------------------------------
with tab_hist:
    close = df["Close"]
    pr = history.period_returns(close)
    a, b = st.columns([1, 1])
    with a:
        ui.chart(charts.diverging_bars(pr["period"], pr["return_pct"], title="Returns by period (3Y and 5Y are per year)"))
    with b:
        ds = history.daily_stats(close.tail(252))
        st.markdown("**Last 12 months, day by day**")
        st.markdown(f"- Up on **{ds['pct_up_days']:.0f}%** of days; average up day **{ds['avg_up_day']:+.2f}%**, "
                    f"average down day **{ds['avg_down_day']:+.2f}%**\n"
                    f"- Current streak: **{abs(ds['streak'])} {'up' if ds['streak'] > 0 else 'down'} day(s)** in a row")
        gains, losses = history.biggest_moves(close.tail(1260), 5)
        cfg = {"date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
               "close": st.column_config.NumberColumn("Close", format="%.2f"),
               "change_pct": st.column_config.NumberColumn("Change", format="%+.2f%%")}
        g, l = st.columns(2)
        g.markdown("Biggest up days (5 years)")
        g.dataframe(gains, hide_index=True, column_config=cfg)
        l.markdown("Biggest down days (5 years)")
        l.dataframe(losses, hide_index=True, column_config=cfg)

    st.markdown("#### Swings: the big rallies and falls")
    threshold = st.slider("Count a swing once the price has reversed by at least", 5, 25, 10, format="%d%%",
                          help="Smaller = more, shorter swings. 10% suits most large caps; use 15–20% for volatile stocks.")
    legs = history.zigzag(close, threshold / 100)
    if legs.empty:
        st.info("No swing that large in the available history.")
    else:
        stats = history.swing_stats(legs)
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Average rally", ui.pct(stats["Up"]["avg_pct"]), f"median {ui.pct(stats['Up']['median_pct'])}", delta_color="off", delta_arrow="off", border=True)
        s2.metric("Average rally length", f"{stats['Up']['avg_days']:.0f} days", f"{stats['Up']['count']} rallies", delta_color="off", delta_arrow="off", border=True)
        s3.metric("Average fall", ui.pct(stats["Down"]["avg_pct"]), f"median {ui.pct(stats['Down']['median_pct'])}", delta_color="off", delta_arrow="off", border=True)
        s4.metric("Average fall length", f"{stats['Down']['avg_days']:.0f} days", f"{stats['Down']['count']} falls", delta_color="off", delta_arrow="off", border=True)
        pivots = pd.concat([legs["start"], legs["end"].iloc[[-1]]]).to_numpy()
        zz = pd.Series(close.reindex(pivots).to_numpy(), index=pivots)
        ui.chart(charts.line({"Close": (close, charts.MUTED), "Swings": (zz, charts.BLUE)},
                             title=f"Price with swings of {threshold}% or more", height=340))
        now_leg = legs.iloc[-1]
        st.caption(f"Current swing: **{now_leg['direction'].lower()} {now_leg['change_pct']:+.1f}%** over "
                   f"{now_leg['trading_days']} trading days since {now_leg['start']:%d %b %Y} (still running). "
                   f"Compare it with the averages above to judge how stretched it is.")
        st.dataframe(legs.iloc[::-1], hide_index=True, column_config={
            "start": st.column_config.DateColumn("From", format="DD MMM YYYY"),
            "end": st.column_config.DateColumn("To", format="DD MMM YYYY"),
            "start_price": st.column_config.NumberColumn("From price", format="%.2f"),
            "end_price": st.column_config.NumberColumn("To price", format="%.2f"),
            "change_pct": st.column_config.NumberColumn("Change", format="%+.1f%%"),
            "trading_days": "Days", "ongoing": "Still running"})

    st.markdown("#### Drawdowns: how far it fell from a peak, and how long recovery took")
    dd = history.drawdown_series(close)
    ui.chart(charts.line({"Below previous peak": (dd, charts.RED)}, yaxis_title="% below peak", height=260, hline=0))
    st.dataframe(history.drawdowns(close), hide_index=True, column_config={
        "peak": st.column_config.DateColumn("Peak", format="DD MMM YYYY"),
        "trough": st.column_config.DateColumn("Bottom", format="DD MMM YYYY"),
        "recovered": st.column_config.DateColumn("Back at peak", format="DD MMM YYYY"),
        "depth_pct": st.column_config.NumberColumn("Fall", format="%.1f%%"),
        "days_to_bottom": "Days to bottom", "days_to_recover": "Days to recover"})

    st.markdown("#### Month by month")
    a, b = st.columns([3, 2])
    with a:
        ui.chart(charts.heatmap(history.monthly_returns(close), title="Monthly returns (%)"))
    with b:
        seas = history.seasonality(close)
        ui.chart(charts.diverging_bars(seas.index, seas["avg_pct"], horizontal=False, height=300,
                                       title="Average return by calendar month"))
        st.caption("Seasonality is weak evidence: with ~10 years there are only ~10 samples per month.")

# --- Fundamentals ---------------------------------------------------------------------------
with tab_fund:
    if is_index(sym) or not info:
        st.info("Fundamentals are available for individual companies, not indices.")
    else:
        f = info
        rows = [
            ("Market cap", ui.crore(f.get("market_cap", np.nan)), "Company size."),
            ("P/E (trailing)", ui.num(f.get("pe", np.nan), 1), "Price ÷ last 12 months' earnings per share. Compare within the sector."),
            ("P/E (forward)", ui.num(f.get("forward_pe", np.nan), 1), "Price ÷ analysts' expected earnings."),
            ("Price / book", ui.num(f.get("pb", np.nan), 2), "Price ÷ book value per share."),
            ("Return on equity", ui.pct(f.get("roe", np.nan) * 100 if "roe" in f else np.nan, 1, False), "Profit earned on shareholders' money; above 15% is good."),
            ("Debt / equity", ui.num(f.get("debt_to_equity", np.nan) / 100 if "debt_to_equity" in f else np.nan, 2), "Borrowing relative to equity."),
            ("Profit margin", ui.pct(f.get("profit_margin", np.nan) * 100 if "profit_margin" in f else np.nan, 1, False), "Net profit per ₹100 of sales."),
            ("Revenue growth (yoy)", ui.pct(f.get("revenue_growth", np.nan) * 100 if "revenue_growth" in f else np.nan), "Latest quarter vs a year ago."),
            ("Earnings growth (yoy)", ui.pct(f.get("earnings_growth", np.nan) * 100 if "earnings_growth" in f else np.nan), "Latest quarter vs a year ago."),
            ("Dividend yield", ui.pct(f.get("dividend_yield", np.nan), 2, False), "Yearly dividend ÷ price."),
            ("Beta (Yahoo)", ui.num(f.get("beta", np.nan), 2), "Sensitivity to the market; 1.2 = moves ~20% more than the market."),
        ]
        a, b = st.columns([3, 2])
        a.dataframe(pd.DataFrame(rows, columns=["Measure", "Value", "What it means"]), hide_index=True)
        with b:
            if "target_mean" in f:
                up = (f["target_mean"] / price - 1) * 100
                st.metric("Analysts' average target", ui.inr(f["target_mean"]), f"{up:+.1f}% from here", border=True)
                st.caption(f"Range {ui.inr(f.get('target_low', np.nan))} – {ui.inr(f.get('target_high', np.nan))} · "
                           f"{f.get('analysts', '?')} analysts · consensus: {str(f.get('recommendation', 'n/a')).replace('_', ' ')}")
                st.caption("Analyst targets are opinions that are often revised after the price moves.")
            if f.get("summary"):
                with st.expander("About the company"):
                    st.write(f["summary"])

# --- What moves it --------------------------------------------------------------------------
with tab_drivers:
    st.markdown("Correlation of this stock's daily returns with other markets over the last 2 years. "
                "+1 = always moves together, −1 = always opposite, 0 = unrelated.")
    factors = {"Nifty 50": "^NSEI"}
    if prof["sector_index"] and prof["sector_index"] != sym:
        factors[f"Sector: {display_name(prof['sector_index'])}"] = prof["sector_index"]
    factors.update({k: GLOBAL_CUES[k] for k in ("USD/INR", "Brent crude ($)", "Gold ($)", "US 10Y yield (%)")})
    factors["S&P 500 (previous US session)"] = "^GSPC"
    own = df["Close"].tail(504).pct_change()
    rows = []
    for name, fsym in factors.items():
        if fsym == sym:
            continue
        fdf = data.history(fsym, "3y")
        if fdf.empty:
            continue
        fr = fdf["Close"].pct_change()
        if "previous" in name:  # US closes after India: today's Indian move reacts to yesterday's US move
            fr.index = fr.index + pd.Timedelta(days=1)
            fr = fr.reindex(own.index, method="ffill", limit=3)
        joined = pd.concat([own, fr.reindex(own.index)], axis=1).dropna()
        if len(joined) < 60:
            continue
        corr = joined.corr().iloc[0, 1]
        beta = np.cov(joined.iloc[:, 0], joined.iloc[:, 1])[0, 1] / np.var(joined.iloc[:, 1], ddof=1)
        rows.append({"Factor": name, "Correlation": corr, "Beta": beta})
    fac = pd.DataFrame(rows)
    if not fac.empty:
        a, b = st.columns([3, 2])
        a.plotly_chart(charts.diverging_bars(fac["Factor"], fac["Correlation"], suffix="", title="Correlation of daily returns"),
                       theme=None, config={"displayModeBar": False})
        b.dataframe(fac, hide_index=True, column_config={"Correlation": st.column_config.NumberColumn(format="%+.2f"),
                                                         "Beta": st.column_config.NumberColumn(format="%+.2f")})
        b.caption("Beta: the stock's average % move for a 1% move in the factor. Beta to Nifty of 1.3 means a 1% Nifty "
                  "day tends to come with a ~1.3% move in this stock.")
        if sym != "^NSEI":
            nif = data.history("^NSEI", "5y")["Close"].pct_change()
            roll = df["Close"].pct_change().rolling(60).corr(nif.reindex(df.index)).tail(750)
            ui.chart(charts.line({"60-day correlation with Nifty": (roll, charts.BLUE)}, height=260,
                                 title="How tightly it has followed Nifty over time"))
ui.disclaimer()
