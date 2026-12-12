"""Probability lab: chance of going up/down, similar past setups, and chance of reaching targets."""
import numpy as np
import pandas as pd
import streamlit as st

from lib import analysis, charts, montecarlo as mc, ui
from lib.universe import display_name

sym = ui.symbol()
df = analysis.daily(sym, "10y")
ui.require(df, sym, 150)
price = float(df["Close"].iloc[-1])
st.markdown(f"**{display_name(sym)}** · last close {ui.inr(price)} on {df.index[-1]:%d %b %Y}")

with st.expander("Read this first: what these probabilities can and cannot do", icon=":material/lightbulb:"):
    st.markdown(
        "- Prices are close to a random walk day to day. Even professional models rarely get more than a few "
        "points above 50% on direction. **This page measures that honestly instead of hiding it.**\n"
        "- **Base rate**: how often this stock was higher N days later over the last ~10 years. Any model has to beat it.\n"
        "- **Skill-weighted probability**: the model's number, pulled back towards the base rate by however little "
        "skill it showed in walk-forward testing.\n"
        "- **Target probabilities** (e.g. +30%) come from 10,000 simulated price paths built from the stock's own "
        "past daily moves at today's volatility. They tell you what is *plausible*, not what *will* happen.\n"
        "- News and events (results, RBI policy, budget, global shocks) can move a stock beyond any of this.")

# ============ 1. Direction ===================================================================
st.subheader("1 · Will it be higher after N trading days?")
a, b = st.columns([2, 1])
horizon_label = a.segmented_control("Horizon", ["1 day", "1 week (5 days)", "1 month (20 days)", "3 months (60 days)"],
                                    default="1 month (20 days)", key="dir_h") or "1 month (20 days)"
horizon = {"1 day": 1, "1 week (5 days)": 5, "1 month (20 days)": 20, "3 months (60 days)": 60}[horizon_label]
thr = b.number_input("Count as 'up' only above (%)", 0.0, 20.0, 0.0, 0.5,
                     help="0 = any gain. Set e.g. 3 to ask 'chance of gaining more than 3%'.")
rep = analysis.model(sym, horizon, thr / 100)
if not rep.ok:
    st.warning(rep.message)
else:
    up_word = f"up more than {thr:g}%" if thr else "higher"
    m = st.columns(4)
    m[0].metric(f"Chance {up_word} in {horizon} days", f"{rep.p_final:.0%}", border=True,
                help="Skill-weighted: the model's view, shrunk towards the base rate by its tested skill.")
    m[1].metric("Chance of not", f"{1 - rep.p_final:.0%}", border=True)
    m[2].metric("Base rate (history)", f"{rep.base_rate:.0%}", border=True,
                help=f"Share of all past days when the stock was {up_word} {horizon} days later.")
    m[3].metric("Model's raw estimate", f"{rep.p_model:.0%}", f"weight given: {rep.skill_weight:.0%}", delta_color="off", delta_arrow="off",
                border=True, help="What the model says before skill-weighting.")
    (st.info if rep.skill_weight < 0.5 else st.success)(rep.verdict, icon=":material/fact_check:")

    st.markdown("**Walk-forward back-test** – trained only on the past, tested on the future, 5 times, "
                f"from {rep.test_start:%b %Y} to today ({rep.n_test_rows:,} test days).")
    t = st.columns(4)
    t[0].metric("Accuracy", f"{rep.accuracy:.1%}", f"{(rep.accuracy - rep.baseline_accuracy) * 100:+.1f} pts vs always guessing the usual outcome",
                border=True)
    t[1].metric("AUC", f"{rep.auc:.3f}", "0.50 = coin flip · 0.60 = good for prices", delta_color="off", delta_arrow="off", border=True,
                help="How well the model ranks up-days above down-days, regardless of threshold.")
    t[2].metric("Brier score", f"{rep.brier:.3f}", f"{rep.brier - rep.brier_baseline:+.3f} vs base rate", delta_color="inverse",
                border=True, help="Average squared error of the probabilities. Lower is better; below the base rate's means real skill.")
    t[3].metric("When it was confident", f"{rep.confident_accuracy:.1%}" if np.isfinite(rep.confident_accuracy) else "–",
                f"on {rep.confident_share:.0%} of days", delta_color="off", delta_arrow="off", border=True,
                help="Accuracy on days when the model said below 45% or above 55%.")
    left, right = st.columns(2)
    with left:
        ui.chart(charts.calibration_chart(rep.calibration))
        st.caption("Calibration: when the model said X%, how often did the stock actually go up? Points on the dotted "
                   "line = trustworthy probabilities; a flatter line = over-confident model.")
    with right:
        if not rep.drivers.empty:
            top = rep.drivers.head(8)
            ui.chart(charts.diverging_bars(top["name"], top["contribution"], suffix="",
                                           title="What is pushing today's estimate (log-odds)"))
            st.caption("From the logistic-regression half of the model: positive bars push the probability up, "
                       "negative bars push it down. Compares today's value of each feature with its 10-year average.")

# ============ 2. Similar setups ==============================================================
st.subheader("2 · What happened after similar setups in the past?")
st.caption("The 40 past days whose setup (1- and 3-month returns, distance from 50/200-day averages, RSI, volatility, "
           "52-week position, trend direction) looked most like today, spaced apart so one episode is not counted twice.")
an = analysis.analogs(sym, horizon)
if not an.get("ok"):
    st.info("Not enough history for this comparison.")
else:
    s = st.columns(4)
    s[0].metric(f"Higher {horizon} days later", f"{an['pct_up']:.0f}%", f"vs {an['all_pct_up']:.0f}% on all days",
                delta_color="off", delta_arrow="off", border=True)
    s[1].metric("Median return", ui.pct(an["median"]), f"vs {ui.pct(an['all_median'])} on all days", delta_color="off", delta_arrow="off", border=True)
    s[2].metric("Bad case (10th pct)", ui.pct(an["p10"]), border=True)
    s[3].metric("Good case (90th pct)", ui.pct(an["p90"]), border=True)
    left, right = st.columns([3, 2])
    with left:
        ui.chart(charts.histogram(an["returns"], vlines=[(0, "0%"), (an["median"], "median")], nbins=20,
                                  xaxis_title=f"Return {horizon} trading days later (%)",
                                  title=f"Outcomes after the {an['n']} most similar days"))
    with right:
        table = pd.DataFrame({"Similar day": an["dates"], f"Return after {horizon} days": an["returns"]}).sort_values("Similar day", ascending=False)
        st.dataframe(table, hide_index=True, height=330, column_config={
            "Similar day": st.column_config.DateColumn(format="DD MMM YYYY"),
            f"Return after {horizon} days": st.column_config.NumberColumn(format="%+.1f%%")})

# ============ 3. Targets =====================================================================
st.subheader("3 · Chance of reaching a target (e.g. +30% or +40%)")
c1, c2, c3 = st.columns(3)
window = c1.segmented_control("Within", ["1 month", "3 months", "6 months", "1 year"], default="6 months", key="mc_w") or "6 months"
days = {"1 month": 21, "3 months": 63, "6 months": 126, "1 year": 252}[window]
drift_label = c2.selectbox("Assume the trend going forward is…", ["Flat (cautious default)", "Same as the last 5 years", "Custom"],
                           help="Over months, the assumed trend matters as much as volatility. 'Flat' assumes no "
                                "expected gain - the honest default when you have no proven edge.")
custom = 0.0
if drift_label == "Custom":
    custom = c3.number_input("Expected yearly return (%)", -50.0, 100.0, 12.0, 1.0) / 100
drift = {"Flat (cautious default)": "zero", "Same as the last 5 years": "historical", "Custom": "custom"}[drift_label]
moves = st.multiselect("Targets to check (% from today's price)", [5, 10, 15, 20, 30, 40, 50, -5, -10, -15, -20, -30],
                       default=[10, 20, 30, 40, -10, -20])
sim = mc.simulate(df["Close"], days, drift=drift, custom_annual=custom)
tab = mc.target_table(sim, sorted(moves, reverse=True))
tab["check"] = [mc.analytic_touch(mv, sim.sigma_horizon_annual, days, sim.drift_annual) for mv in tab["move_pct"]]

k = st.columns(4)
k[0].metric("Volatility now", f"{sim.sigma_now_annual:.0%} / yr", f"long-run {sim.sigma_longrun_annual:.0%}", delta_color="off", delta_arrow="off", border=True,
            help="Today's volatility forecast (EWMA). Higher volatility = bigger moves both ways.")
k[1].metric("Assumed yearly trend", ui.pct(sim.drift_annual * 100, 1), drift_label.split(" (")[0], delta_color="off", delta_arrow="off", border=True)
k[2].metric("Actual growth, last 5 years", f"{sim.hist_cagr:+.1%} / yr", border=True)
k[3].metric("Typical range by the end", f"{ui.inr(float(np.percentile(sim.paths[:, -1], 25)), 0)} – {ui.inr(float(np.percentile(sim.paths[:, -1], 75)), 0)}",
            "middle 50% of paths", delta_color="off", delta_arrow="off", border=True)

st.dataframe(tab, hide_index=True, column_config={
    "move_pct": st.column_config.NumberColumn("Target", format="%+d%%"),
    "price": st.column_config.NumberColumn("Price", format="₹%.2f"),
    "p_touch": st.column_config.ProgressColumn(f"Chance to touch within {window}", format="%.1f%%", min_value=0, max_value=100),
    "p_end_beyond": st.column_config.ProgressColumn(f"Chance to still be there after {window}", format="%.1f%%", min_value=0, max_value=100),
    "median_days": st.column_config.NumberColumn("Typical days to get there", format="%.0f"),
    "check": st.column_config.NumberColumn("Textbook check (touch %)", format="%.1f%%",
                                           help="Closed-form Brownian-motion answer (normal returns, continuous monitoring) at the average volatility the simulation expects over this window; should be in the same ballpark, usually a little higher."),
})
future = pd.bdate_range(df.index[-1] + pd.Timedelta(days=1), periods=days + 1)
fan = mc.fan(sim)
fan_levels = [(price * (1 + mv / 100), f"{mv:+d}%") for mv in moves if abs(mv) >= 20]
left, right = st.columns([3, 2])
with left:
    ui.chart(charts.fan_chart(df["Close"].tail(250), fan, future, levels=fan_levels))
with right:
    final = (sim.paths[:, -1] / price - 1) * 100
    ui.chart(charts.histogram(final, vlines=[(0, "today")], xaxis_title=f"Return after {window} (%)",
                              title="Where the 10,000 simulated paths ended", nbins=50, height=400))

st.markdown("**Target before stop-loss** – which is hit first on a closing basis?")
x1, x2, x3 = st.columns(3)
tgt = x1.number_input("Target (% above today)", 1.0, 200.0, 20.0, 1.0)
stp = x2.number_input("Stop-loss (% below today)", 1.0, 50.0, 8.0, 0.5)
res = mc.target_before_stop(sim, price * (1 + tgt / 100), price * (1 - stp / 100))
x3.metric("Target first", f"{res['p_target_first']:.0f}%", f"stop first {res['p_stop_first']:.0f}% · neither {res['p_neither']:.0f}%",
          delta_color="off", delta_arrow="off", border=True)
rr = tgt / stp
st.caption(f"Reward-to-risk {rr:.1f} : 1 → you need to win more than {100 / (1 + rr):.0f}% of such trades to break even "
           f"(before costs). The simulation says {res['p_target_first']:.0f}% under the '{drift_label.split(' (')[0].lower()}' assumption.")
ui.disclaimer()
