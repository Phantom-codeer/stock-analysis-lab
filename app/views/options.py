"""F&O options: expected move, strategy builder with payoff and probability of profit, option-chain
analysis from an uploaded CSV, a theoretical chain with Greeks, and an implied-volatility calculator."""
from datetime import date

import numpy as np
import pandas as pd
import streamlit as st

from lib import analysis, charts, indicators as ind, options as opt, ui
from lib.universe import display_name

sym = ui.symbol()
choices = {"NIFTY 50": "^NSEI", "NIFTY BANK": "^NSEBANK", "SENSEX": "^BSESN"}
if sym not in choices.values():
    choices[f"Selected: {display_name(sym)}"] = sym
under_label = st.segmented_control("Underlying", list(choices), default="NIFTY 50", key="opt_under") or "NIFTY 50"
under = choices[under_label]
daily = analysis.daily(under, "2y")
ui.require(daily, under, 60)
spot = float(daily["Close"].iloc[-1])
vix = analysis.daily("^INDIAVIX", "1y")
hv20 = float(ind.realized_vol(daily["Close"], 20).iloc[-1])

today = date.today()
if under == "^BSESN":
    default_expiry = opt.next_weekday(today, 3)  # BSE weekly expiry: Thursday
elif under in ("^NSEI",):
    default_expiry = opt.next_weekday(today, 1)  # NSE weekly expiry: Tuesday
else:
    default_expiry = opt.last_weekday_of_month(today.year, today.month, 1)
    if default_expiry < today:
        nxt = date(today.year + (today.month == 12), today.month % 12 + 1, 1)
        default_expiry = opt.last_weekday_of_month(nxt.year, nxt.month, 1)

a, b, c, d = st.columns(4)
expiry = a.date_input("Expiry", default_expiry, min_value=today,
                      help="Defaults: Nifty weekly = Tuesday, Sensex weekly = Thursday, others = last Tuesday of the month. "
                           "Expiry moves a day earlier when it falls on a holiday - check the exchange calendar.")
use_vix = under == "^NSEI" and not vix.empty
iv_default = float(vix["Close"].iloc[-1]) if use_vix else round(hv20 * 100, 1)
iv = b.number_input("Implied volatility (%)", 1.0, 200.0, round(iv_default, 1), 0.5,
                    help="India VIX is Nifty's 30-day implied volatility. For other underlyings the default is the last "
                         "20 days' realised volatility - replace it with the IV your broker shows for better prices.") / 100
r = c.number_input("Interest rate (%)", 0.0, 15.0, 6.5, 0.25) / 100
lot = d.number_input("Lot size", 1, 100_000, opt.DEFAULT_LOT_SIZES.get(under, 1),
                     help="Lot sizes are revised by the exchange from time to time - confirm the current one on NSE/BSE.")
T = opt.years_to_expiry(expiry)
days_left = T * 365
move = opt.expected_move(spot, iv, days_left)
step = opt.strike_step(under, spot)

m = st.columns(4)
m[0].metric(f"{under_label.replace('Selected: ', '')} spot", f"{spot:,.2f}", border=True)
m[1].metric("Days to expiry", f"{days_left:.1f}", f"{expiry:%a %d %b %Y}", delta_color="off", delta_arrow="off", border=True)
m[2].metric("Expected move by expiry", f"± {move:,.0f}", f"{spot - move:,.0f} – {spot + move:,.0f}",
            delta_color="off", delta_arrow="off", border=True, help="One standard deviation: about 68% of outcomes land inside this range.")
richness = "rich" if iv > hv20 * 1.15 else "cheap" if iv < hv20 * 0.85 else "fair"
m[3].metric("Implied volatility", f"{iv:.1%}", f"realised {hv20:.1%} · {richness}", delta_color="off", delta_arrow="off", border=True,
            help="What options price in vs the last 20 days' actual volatility. Rich (IV well above realised) favours "
                 "option sellers; cheap favours buyers.")

tab_build, tab_chain, tab_theo, tab_iv = st.tabs(["Strategy builder", "Option chain (upload CSV)",
                                                  "Theoretical chain & Greeks", "Implied volatility calculator"])

with tab_build:
    preset = st.selectbox("Start from", opt.PRESETS, index=7)
    legs0 = pd.DataFrame(opt.preset_legs(preset, spot, step, T, r, iv))
    st.caption("Premiums are pre-filled with Black-Scholes prices at your IV. **Overwrite them with the live prices from "
               "your broker** for real numbers. Add or delete rows to build any strategy. For a Future, 'strike' is the entry price.")
    legs_df = st.data_editor(legs0, num_rows="dynamic", key=f"legs_{preset}_{under}_{expiry}", column_config={
        "type": st.column_config.SelectboxColumn("Type", options=["Call", "Put", "Future"], required=True),
        "action": st.column_config.SelectboxColumn("Buy/Sell", options=["Buy", "Sell"], required=True),
        "strike": st.column_config.NumberColumn("Strike", step=float(step), required=True),
        "premium": st.column_config.NumberColumn("Premium (₹)", min_value=0.0, format="%.2f"),
        "lots": st.column_config.NumberColumn("Lots", min_value=1, step=1, required=True)})
    legs = [dict(row, premium=float(row.get("premium") or 0), lots=int(row["lots"]), strike=float(row["strike"]))
            for row in legs_df.dropna(subset=["type", "action", "strike", "lots"]).to_dict("records")]
    if not legs:
        st.info("Add at least one leg.")
    else:
        stats = opt.strategy_stats(legs, spot, T, r, iv, lot)
        lo, hi = spot - max(4 * move, spot * 0.03), spot + max(4 * move, spot * 0.03)
        grid = np.linspace(lo, hi, 400)
        ui.chart(charts.payoff_chart(grid, opt.strategy_pnl(legs, grid, lot),
                                     opt.strategy_pnl(legs, grid, lot, T, r, iv), spot, stats["breakevens"],
                                     sd_range=(spot - move, spot + move)))
        fmt = lambda v: v if isinstance(v, str) else ui.inr(v, 0)
        s = st.columns(4)
        s[0].metric("Net premium", ui.inr(abs(stats["net_premium"]), 0),
                    "credit received" if stats["net_premium"] > 0 else "debit paid", delta_color="off", delta_arrow="off", border=True)
        s[1].metric("Max profit", fmt(stats["max_profit"]), border=True)
        s[2].metric("Max loss", fmt(stats["max_loss"]), border=True)
        s[3].metric("Probability of profit", f"{stats['pop']:.0f}%", "at expiry, lognormal at your IV", delta_color="off", delta_arrow="off",
                    border=True, help="Chance the underlying ends where this strategy makes money, if it moves as the IV implies.")
        g = stats["greeks"]
        s = st.columns(4)
        s[0].metric("Breakeven(s)", ", ".join(f"{b:,.0f}" for b in stats["breakevens"]) or "none", border=True)
        s[1].metric("Delta", f"{g['delta']:+,.1f}", "₹ P&L per ₹1 rise in spot", delta_color="off", delta_arrow="off", border=True)
        s[2].metric("Theta", ui.inr(g["theta"], 0) + " / day", "time decay", delta_color="off", delta_arrow="off", border=True)
        s[3].metric("Vega", ui.inr(g["vega"], 0), "per 1-point rise in IV", delta_color="off", delta_arrow="off", border=True)
        st.caption(f"Expected P&L at expiry under the same model: {ui.inr(stats['expected_pnl'], 0)} - close to zero "
                   "(minus costs) when premiums equal model prices, because option prices already reflect the odds. "
                   "Selling options also needs margin (often ₹1 lakh+ per lot for index options), not shown here.")

with tab_chain:
    st.markdown("Get the CSV from **nseindia.com → Market Data → Option Chain** → pick the symbol and expiry → "
                "**Download (.csv)**. A simple CSV with columns `strike, call_oi, put_oi, call_ltp, put_ltp, call_iv, put_iv` also works.")
    up = st.file_uploader("Option-chain CSV", type=["csv"])
    if up is None:
        st.info("Upload a CSV to see put-call ratio, max pain, open-interest walls and the volatility smile.")
    else:
        try:
            chain = opt.parse_option_chain_csv(up.getvalue())
        except (ValueError, StopIteration) as err:
            st.error(f"Could not read that file: {err}")
            chain = pd.DataFrame()
        if not chain.empty:
            ca = opt.chain_analytics(chain, spot)
            k = st.columns(5)
            k[0].metric("Put-call ratio (OI)", ui.num(ca["pcr_oi"], 2), border=True, help=opt.pcr_reading(ca["pcr_oi"]))
            k[1].metric("Max pain", f"{ca['max_pain']:,.0f}", f"{(ca['max_pain'] / spot - 1) * 100:+.1f}% from spot",
                        delta_color="off", delta_arrow="off", border=True, help="Expiry level where option buyers as a group would collect the least.")
            k[2].metric("Call wall (resistance)", f"{ca['call_wall']:,.0f}", "highest call OI", delta_color="off", delta_arrow="off", border=True)
            k[3].metric("Put wall (support)", f"{ca['put_wall']:,.0f}", "highest put OI", delta_color="off", delta_arrow="off", border=True)
            k[4].metric("ATM IV", f"{ca['atm_iv']:.1f}%" if np.isfinite(ca["atm_iv"]) else "–", border=True)
            st.caption("PCR reading: " + opt.pcr_reading(ca["pcr_oi"]) + ". OI walls often act as support/resistance into "
                       "expiry, but they shift as positions change during the day.")
            near = chain[(chain["strike"] > spot * 0.9) & (chain["strike"] < spot * 1.1)]
            ui.chart(charts.oi_chart(near, spot, "oi"), key="oi")
            if "call_chng_oi" in near and "put_chng_oi" in near:
                ui.chart(charts.oi_chart(near, spot, "chng_oi"), key="chng_oi")
                st.caption("Change in OI: fresh call writing above spot = sellers expect a ceiling; fresh put writing "
                           "below = sellers expect support.")
            if "call_iv" in near and "put_iv" in near:
                smile = near.set_index("strike")[["call_iv", "put_iv"]].replace(0, np.nan)
                ui.chart(charts.line({"Call IV": (smile["call_iv"], charts.ORANGE), "Put IV": (smile["put_iv"], charts.BLUE)},
                                     title="Volatility smile (IV % by strike)", height=300), key="smile")
            st.dataframe(chain, hide_index=True, height=360)

with tab_theo:
    n = st.slider("Strikes either side of at-the-money", 4, 20, 8)
    theo = opt.theoretical_chain(spot, T, r, iv, step, n)
    st.dataframe(theo, hide_index=True, height=520, column_config={
        "strike": st.column_config.NumberColumn("Strike", format="%.0f"),
        "call_price": st.column_config.NumberColumn("Call price", format="%.2f"),
        "call_delta": st.column_config.NumberColumn("Call delta", format="%.2f"),
        "call_prob_itm": st.column_config.ProgressColumn("Call ends ITM", format="%.0f%%", min_value=0, max_value=100),
        "put_price": st.column_config.NumberColumn("Put price", format="%.2f"),
        "put_delta": st.column_config.NumberColumn("Put delta", format="%.2f"),
        "put_prob_itm": st.column_config.ProgressColumn("Put ends ITM", format="%.0f%%", min_value=0, max_value=100),
        "gamma": st.column_config.NumberColumn("Gamma", format="%.5f"),
        "theta_call": st.column_config.NumberColumn("Call theta/day", format="%.2f"),
        "theta_put": st.column_config.NumberColumn("Put theta/day", format="%.2f"),
        "vega": st.column_config.NumberColumn("Vega (per 1% IV)", format="%.2f")})
    st.caption("Black-Scholes values at your IV and rate. Delta ≈ how much the premium moves per ₹1 in the underlying "
               "(and roughly the chance of ending in the money); theta = premium lost per day; vega = change per 1-point IV move.")

with tab_iv:
    x, y, z = st.columns(3)
    kind = x.radio("Option", ["Call", "Put"], horizontal=True)
    strike = y.number_input("Strike", 0.0, 1e7, float(round(spot / step) * step), float(step))
    prem = z.number_input("Market premium (₹)", 0.0, 1e6, float(round(float(opt.bs_price(spot, strike, T, r, iv, kind)), 2)), 0.05)
    ivx = opt.implied_vol(prem, spot, strike, T, r, kind)
    if np.isfinite(ivx):
        gk = opt.bs_greeks(spot, strike, T, r, ivx, kind)
        w = st.columns(5)
        w[0].metric("Implied volatility", f"{ivx:.1%}", border=True)
        w[1].metric("Delta", f"{gk['delta']:+.3f}", border=True)
        w[2].metric("Theta / day", f"{gk['theta']:.2f}", border=True)
        w[3].metric("Vega", f"{gk['vega']:.2f}", border=True)
        w[4].metric("Chance to end ITM", f"{opt.prob_itm(spot, strike, T, r, ivx, kind):.0%}", border=True)
    else:
        st.warning("That premium is below the option's intrinsic value or not reachable by any volatility - check the inputs.")

st.warning("F&O is leveraged: losses can exceed the premium or margin you start with when selling options or trading "
           "futures. SEBI's studies found about 9 in 10 individual F&O traders lose money.", icon=":material/warning:")
ui.disclaimer()
