"""How it works: methods, honest limits, data sources."""
import streamlit as st

st.markdown("""
This app turns free public market data into the questions a trader actually asks: *Is it trending? How far does it
usually swing? What are the odds of +30%? How much should I buy, and where is my stop?* Every number is computed in
plain Python (pandas, NumPy, SciPy, scikit-learn) so the method can be read and tested.

**It is read-only.** It never logs in to a broker or a Demat account, cannot see holdings and cannot place orders.
""")

with st.expander("Data sources", icon=":material/database:", expanded=True):
    st.markdown("""
| What | Source | Notes |
|---|---|---|
| Daily and intraday prices, NSE/BSE stocks and indices, sector indices, global markets | Yahoo Finance (`yfinance`) | Split/dividend adjusted. Can lag a few minutes; intraday history is 1-minute for ~7 days, 5/15-minute for ~60 days |
| Company profile, valuation, analyst targets | Yahoo Finance | Coverage varies by company |
| News | Google News search, Economic Times Markets, Moneycontrol, Livemint Markets, Business Standard Markets, Yahoo Finance | Public RSS feeds, refreshed every 15 minutes |
| Option chain | CSV you download from nseindia.com (or your broker) | The app does not scrape NSE |
""")

with st.expander("Trend score (−100 to +100)", icon=":material/trending_up:"):
    st.markdown("""
Five independent pieces of evidence, each capped so no single indicator dominates:

| Part | Max | How it is measured |
|---|---|---|
| Moving-average stack | ±30 | Price above/below the 20-, 50- and 200-day averages, and whether 20 > 50 > 200 |
| Price slope | ±25 | Straight line fitted to log price over 60 days, annualised, weighted by how straight it is (R²) |
| ADX direction | ±20 | Trend strength (ADX) signed by +DI vs −DI |
| Swing structure | ±15 | Higher highs + higher lows, or lower highs + lower lows |
| 3-month momentum | ±10 | 63-day return through a tanh curve so extremes saturate |

Labels: ≥ 50 strong uptrend · ≥ 20 uptrend · −20…20 sideways · ≤ −20 downtrend · ≤ −50 strong downtrend.
**Trend age** counts trading days on the same side of the 50-day average, forgiving up to two whipsaw days.
""")

with st.expander("Chance of going up (direction model)", icon=":material/casino:"):
    st.markdown("""
- **Features (about 24):** returns over 1–60 days; distance from 20/50/200-day averages; RSI; MACD histogram;
  Bollinger %B; ATR %; 1-month volatility and its ratio to 3-month; volume vs average; ADX and +DI−DI; position in the
  52-week range; Nifty's 1-week and 1-month return and its distance from its 200-day average; return relative to Nifty;
  India VIX level and change.
- **Target:** is the close N trading days later above today's close (or above a chosen threshold)?
- **Models:** a regularised logistic regression and a shallow gradient-boosted tree model, averaged.
- **Walk-forward test:** train on everything before a test block, leave a gap of N days (so overlapping targets cannot
  leak), predict the block; repeat for 5 blocks covering the most recent half of the history.
- **Metrics:** accuracy vs always predicting the usual outcome, AUC (0.5 = coin flip), Brier score vs the base rate,
  and a calibration curve.
- **Skill-weighted probability:** `base rate + w × (model − base rate)`, where `w` rises from 0 at AUC 0.50 to 1 at
  AUC 0.60 and is halved if the model's Brier score was worse than the base rate's.

**Finding:** across large caps and horizons of 1, 5 and 20 days the out-of-sample AUC sits around 0.50–0.58. Price-based
indicators carry very little reliable information about direction, which is what market-efficiency research predicts.
The app shows this rather than a confident-looking 80%.
""")

with st.expander("Similar past setups (nearest neighbours)", icon=":material/history:"):
    st.markdown("""
Eight setup features are standardised (z-scores); the 40 past days closest to today in that space are picked, at
least N days apart so one long episode is not counted many times, and their returns N days later are summarised.
It answers "what usually happened next when the chart looked like this?" - with ~40 cases, expect noisy answers.
""")

with st.expander("Chance of reaching a target (Monte Carlo)", icon=":material/scatter_plot:"):
    st.markdown("""
**Filtered historical simulation**, 10,000 paths:

1. Daily log returns over the last 5 years are divided by the volatility at the time (EWMA, λ = 0.94), leaving
   standardised shocks that keep the stock's real fat tails.
2. Shocks are drawn in blocks of 5 consecutive days and scaled by today's volatility; volatility updates every
   simulated day and drifts slowly back to its long-run level (about 2% of the gap per day).
3. The trend assumption is explicit: **flat** (expected price unchanged - the default), **historical** (the last
   5 years' growth continues) or a custom yearly rate.

Reported: chance to touch each target on a daily close, chance to still be beyond it at the end, typical days to get
there, and which comes first - target or stop. A closed-form check (Brownian motion with drift, reflection principle)
is shown next to the simulation.
""")

with st.expander("Overall outlook scorecard", icon=":material/scoreboard:"):
    st.markdown("""
A weighted average of five scores, each on −100…+100: **Trend 35%**, **Market & sector 20%** (Nifty's and the sector
index's trend scores), **Momentum 15%** (RSI, MACD histogram vs ATR, Supertrend), **Model 15%** (skill-weighted
20-day probability, (p − 0.5) × 400), **News 15%** (recency-weighted sentiment × 200, damped below 8 headlines).
It is a structured summary of evidence, not a probability and not a recommendation.
""")

with st.expander("News sentiment", icon=":material/newspaper:"):
    st.markdown("""
VADER (a rule-based sentiment model for short text) with about 150 finance-specific words and phrases added
("downgrade", "plunges", "order win", "lower circuit", "FII selling"…). Each headline scores −1…+1; ≥ 0.15 is
positive, ≤ −0.15 negative. Aggregates weight each headline by 0.5^(age in hours / 72). Headline tone misses context,
numbers and sarcasm, and free feeds give no long news history, so sentiment is **not** part of the back-tested model.
""")

with st.expander("Risk, intraday and options formulas", icon=":material/functions:"):
    st.markdown("""
- **Position size** = ⌊(capital × risk %) ÷ (entry − stop)⌋, rounded down to whole lots and capped by capital.
- **Break-even win rate** = 1 ÷ (1 + reward/risk). **Kelly** = p − (1 − p) ÷ b.
- **Value at Risk (95%)** = 5th percentile of daily returns; **expected shortfall** = the average of returns beyond it.
- **Charges**: brokerage, STT, exchange fees, SEBI fee, stamp duty and GST at editable approximate rates.
- **VWAP** = Σ(typical price × volume) ÷ Σ volume, reset each session. **Pivots**: classic, Camarilla and CPR from the
  previous session's high, low and close.
- **Touch chance before the close** = 2 × (1 − Φ(|ln(level/price)| ÷ (σ_day × √(minutes left / 375)))), with σ_day
  from Parkinson's high-low estimator.
- **Options**: Black-Scholes prices and Greeks (European exercise, as for Indian index and stock options), implied
  volatility by Brent's root-finding method, probability of profit from the lognormal distribution at the chosen IV,
  max pain = the strike minimising total payout to option holders, PCR = total put OI ÷ total call OI.
""")

with st.expander("Limits - please read", icon=":material/warning:", expanded=True):
    st.markdown("""
- Past patterns do not guarantee future results. Results, policy decisions, budgets, global shocks and company
  news can move a price far beyond any historical range.
- Free data can be delayed, missing or occasionally wrong. Check prices with your broker before trading.
- Lot sizes, expiry days and charge rates change through exchange circulars and budgets; the defaults are editable
  starting points.
- This is an analysis and learning tool. It is not investment advice, and it is not registered with SEBI as an
  investment adviser or research analyst.
""")
