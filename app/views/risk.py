"""Risk & position size: how much to buy, where to stop, the odds, the costs and the stock's risk profile."""
import numpy as np
import pandas as pd
import streamlit as st

from lib import analysis, montecarlo as mc, risk, ui
from lib.universe import display_name

sym = ui.symbol()
df = analysis.daily(sym, "10y")
ui.require(df, sym, 150)
price = float(df["Close"].iloc[-1])
st.markdown(f"**{display_name(sym)}** · last close {ui.inr(price)} on {df.index[-1]:%d %b %Y}")

with st.expander("The one rule that matters most", icon=":material/lightbulb:", expanded=True):
    st.markdown("Decide **how much you can lose on one trade** (most traders use 0.5–2% of capital), put the stop-loss "
                "where the trade idea is proved wrong, and let the gap between entry and stop decide the quantity. "
                "Ten losses in a row at 1% risk costs about 10% of capital; at 10% risk it costs about two-thirds.")

# --- Plan the trade -------------------------------------------------------------------------
st.subheader("Plan a trade (buying)")
a, b, c = st.columns(3)
capital = a.number_input("Trading capital (₹)", 1_000.0, 1e10, 500_000.0, 10_000.0, format="%.0f")
risk_pct = b.number_input("Risk per trade (% of capital)", 0.1, 10.0, 1.0, 0.25)
entry = c.number_input("Entry price (₹)", 0.01, 1e7, round(price, 2), 0.05, format="%.2f")

stops = risk.stop_suggestions(df)
a, b, c = st.columns(3)
choices = [f"{r.method} (₹{r.stop:,.2f}, {r.distance_pct:+.1f}%)" for r in stops.itertuples()] + ["Custom price"]
pick = a.selectbox("Stop-loss", choices, index=min(1, len(choices) - 1),
                   help="ATR = average true range, the typical daily move. Stops tighter than ~1 ATR get hit by normal noise.")
if pick == "Custom price" or stops.empty:
    stop = b.number_input("Stop price (₹)", 0.01, 1e7, round(entry * 0.95, 2), 0.05, format="%.2f")
else:
    stop = float(stops.iloc[choices.index(pick)]["stop"])
    b.metric("Stop price", ui.inr(stop), ui.pct((stop / entry - 1) * 100), delta_color="off", delta_arrow="off")
r_mult = c.number_input("Target, in multiples of the risk (R)", 0.5, 10.0, 2.0, 0.5,
                        help="2R = the target is twice as far above entry as the stop is below it.")
lot = st.number_input("Lot size (1 for cash shares; use the F&O lot size for futures)", 1, 100_000, 1)

if stop >= entry:
    st.error("For a buy trade the stop must be below the entry price.")
    st.stop()
pos = risk.position_size(capital, risk_pct, entry, stop, lot)
target = entry + r_mult * (entry - stop)
m = st.columns(4)
m[0].metric("Quantity", f"{pos['qty']:,}", f"limited by {pos['limited_by']}", delta_color="off", delta_arrow="off", border=True)
m[1].metric("Money needed", ui.inr(pos["position_value"], 0), f"{pos['pct_capital']:.1f}% of capital", delta_color="off", delta_arrow="off", border=True)
m[2].metric("Loss if stopped out", ui.inr(-pos["max_loss"], 0), f"{pos['max_loss'] / capital * 100:.2f}% of capital",
            delta_color="off", delta_arrow="off", border=True)
m[3].metric("Target price", ui.inr(target), f"{(target / entry - 1) * 100:+.1f}% · gain {ui.inr(pos['qty'] * (target - entry), 0)}",
            delta_color="off", delta_arrow="off", border=True)

# --- Odds and expected value ---------------------------------------------------------------
st.subheader("Do the odds justify it?")
a, b = st.columns(2)
window = a.segmented_control("Give the trade up to", ["2 weeks", "1 month", "3 months", "6 months"], default="1 month",
                             key="risk_window") or "1 month"
days = {"2 weeks": 10, "1 month": 21, "3 months": 63, "6 months": 126}[window]
drift_label = b.selectbox("Assumed trend", ["Flat (cautious default)", "Same as the last 5 years"], key="risk_drift")
sim = mc.simulate(df["Close"], days, drift="zero" if drift_label.startswith("Flat") else "historical")
scale = entry / price  # simulate from today's price, then apply to the planned entry
res = mc.target_before_stop(sim, target / scale, stop / scale)

segment = st.selectbox("Charges for", list(risk.DEFAULT_RATES), index=0,
                       help="Approximate Indian charges (brokerage, STT, exchange, SEBI, stamp duty, GST). Edit the rates below.")
with st.expander("Edit charge rates (% of turnover unless noted)"):
    rates = dict(risk.DEFAULT_RATES[segment])
    cols = st.columns(4)
    for i, (k, v) in enumerate(rates.items()):
        rates[k] = cols[i % 4].number_input(k.replace("_", " "), 0.0, 1000.0, float(v), format="%.5f", key=f"rate_{segment}_{k}")
    st.caption("Defaults are approximate and change with budgets and exchange circulars; check your broker's calculator.")
win_cost = risk.trade_charges(pos["qty"] * entry, pos["qty"] * target, rates)["Total"]
loss_cost = risk.trade_charges(pos["qty"] * entry, pos["qty"] * stop, rates)["Total"]
p_win = res["p_target_first"] / (res["p_target_first"] + res["p_stop_first"]) * 100 if res["p_stop_first"] + res["p_target_first"] > 0 else 0
reward, loss = pos["qty"] * (target - entry), pos["max_loss"]
ev = risk.expected_value(p_win, reward, loss, (win_cost * p_win + loss_cost * (100 - p_win)) / 100)
k = st.columns(4)
k[0].metric(f"Target hit first (within {window})", f"{res['p_target_first']:.0f}%",
            f"stop first {res['p_stop_first']:.0f}% · neither {res['p_neither']:.0f}%", delta_color="off", delta_arrow="off", border=True,
            help="From 10,000 simulated paths built from this stock's own past daily moves at today's volatility.")
k[1].metric("Win rate needed to break even", f"{risk.breakeven_win_rate(r_mult):.0f}%",
            f"simulated: {p_win:.0f}% of decided trades", delta_color="off", delta_arrow="off", border=True)
k[2].metric("Expected result per trade", ui.inr(ev, 0), "after estimated charges", delta_color="off", delta_arrow="off",
            border=True, help="Average over many such trades if these odds hold: win% × gain − loss% × loss − charges.")
k[3].metric("Kelly fraction", f"{risk.kelly_fraction(p_win, r_mult):.1f}%", "of capital at risk (theoretical max)",
            delta_color="off", delta_arrow="off", border=True,
            help="The growth-maximising bet size given these odds. Professionals use a half or a quarter of it, if that.")
st.caption("Under a flat-trend assumption most trades have slightly negative expected value after costs: the edge "
           "has to come from your analysis (trend, news, setup), not from the reward-to-risk ratio alone.")

# --- Stock risk profile ---------------------------------------------------------------------
st.subheader("How risky is this stock?")
nifty = analysis.daily("^NSEI", "10y")["Close"] if sym != "^NSEI" else None
rf = st.number_input("Risk-free rate for Sharpe ratio (% per year)", 0.0, 15.0, 6.5, 0.25,
                     help="Roughly what a government T-bill pays.") / 100
rm = risk.risk_metrics(df["Close"].tail(1260), nifty, rf)
if rm:
    r1 = st.columns(4)
    r1[0].metric("Volatility", f"{rm['volatility']:.0f}% / yr", border=True,
                 help="How much returns swing. Nifty is usually ~13–18%; single stocks 20–40%.")
    r1[1].metric("Worst fall from a peak", f"{rm['max_drawdown']:.0f}%", "last 5 years", delta_color="off", delta_arrow="off", border=True)
    r1[2].metric("1-day Value at Risk (95%)", f"{rm['var95']:.1f}%",
                 f"≈ {ui.inr(-rm['var95'] / 100 * pos['position_value'], 0)} on this position", delta_color="off", delta_arrow="off", border=True,
                 help="On 1 day in 20, the loss was at least this big.")
    r1[3].metric("Average loss on those bad days", f"{rm['cvar95']:.1f}%", "expected shortfall", delta_color="off", delta_arrow="off", border=True)
    r2 = st.columns(4)
    r2[0].metric("Growth per year (CAGR)", ui.pct(rm["cagr"]), border=True)
    r2[1].metric("Sharpe ratio", ui.num(rm["sharpe"], 2), border=True, help="Return above the risk-free rate per unit of volatility. Above 1 is very good.")
    r2[2].metric("Sortino ratio", ui.num(rm["sortino"], 2), border=True, help="Like Sharpe but only counts downside swings.")
    r2[3].metric("Beta to Nifty", ui.num(rm.get("beta", np.nan), 2), f"correlation {ui.num(rm.get('correlation', np.nan), 2)}",
                 delta_color="off", delta_arrow="off", border=True, help="1.3 = tends to move 1.3% when Nifty moves 1%.")

st.subheader("Charges on this trade (if the target is hit)")
ch = risk.trade_charges(pos["qty"] * entry, pos["qty"] * target, rates)
st.dataframe(pd.DataFrame({"Charge": list(ch), "Amount (₹)": list(ch.values())}), hide_index=True,
             column_config={"Amount (₹)": st.column_config.NumberColumn(format="₹%.2f")})
ui.disclaimer()
