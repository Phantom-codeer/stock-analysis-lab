# Stock Analysis Lab: probability-based analysis for Indian stocks, intraday and F&O

A website that pulls NSE/BSE prices and Indian market news, then answers the questions a trader actually asks.
Python does the calculations behind a small HTTP API; React and TypeScript draw the pages.

- **Is this stock trending, and since when?**
- **How far does it usually rally or fall?** What were its worst drawdowns, and how long did recovery take?
- **What is the chance it is higher in 1 week / 1 month?** Is that number better than a coin flip? (tested, not assumed)
- **What is the chance it rises 30% or 40% within 6 months?** And will the target or the stop-loss come first?
- **How many shares should I buy, and where is my stop?** What does the trade cost after STT, GST and brokerage?
- **Intraday and F&O:** VWAP, opening range, pivots, option Greeks, strategy payoffs, probability of profit, max pain.

It is **read-only**: it never logs in to a broker or a Demat account and cannot place orders.

**Live site:** [aryan-stock-lab.vercel.app](https://aryan-stock-lab.vercel.app)

> Educational analysis, not investment advice. Not registered with SEBI as an investment adviser or research analyst.

---

## Contents

1. [Key findings](#1-key-findings)
2. [What the site does](#2-what-the-site-does)
3. [How it works](#3-how-it-works)
4. [The methods in plain language](#4-the-methods-in-plain-language)
5. [Project structure](#5-project-structure)
6. [Run it on your computer](#6-run-it-on-your-computer)
7. [Tests](#7-tests)
8. [Put it online](#8-put-it-online)
9. [Explaining it in an interview](#9-explaining-it-in-an-interview)
10. [Resume bullets](#10-resume-bullets)
11. [Glossary](#11-glossary)
12. [Limitations and next steps](#12-limitations-and-next-steps)
13. [Credits and license](#13-credits-and-license)

---

## 1. Key findings

Numbers below were produced by the app on market data up to **11 Dec 2026**.

**1. Technical indicators barely predict direction, and the app proves it instead of hiding it.**
The direction model (24 features, logistic regression + gradient-boosted trees) was tested walk-forward on
5 instruments (Reliance, HDFC Bank, Infosys, Tata Steel, Nifty 50) × 3 horizons (1, 5, 20 trading days):

| | Result |
|---|---|
| Out-of-sample AUC (0.50 = coin flip) | 0.45 – 0.58, average **0.505** |
| Beat the "base rate" on Brier score (probability accuracy) | **2 of 15** combinations |
| Over-confidence, larger model (top 20% of predictions) | predicted 71% → actually up 55% |
| Over-confidence, final regularised model | predicted 65% → actually up 57% |

So the app shows a **skill-weighted probability**: the model's view shrunk towards the historical base rate in
proportion to the skill it showed in testing. For Nifty (AUC 0.485) the app shows the base rate and says
"No reliable edge"; it never shows a confident-looking 80% the back-test does not support.

**2. "Chance of +30%" is answerable, but it depends on volatility and on your trend assumption.**
Monte Carlo (10,000 paths, filtered historical simulation) for Reliance at ₹1,284.70, 6 months, flat trend:

| Target | Chance to touch | Chance to still be there at the end | Closed-form check |
|---|---|---|---|
| +10% | 48% | 25% | 56% |
| +30% | 10% | 5% | 12% |
| +40% | 5% | 3% | 5% |
| −10% | 50% | 28% | 58% |

The closed-form check (reflection principle, at the 24.7% average volatility the simulation expects over the six
months) agrees within 2 points for the far targets. It runs higher for near targets because it counts touches
*between* daily closes, which the simulation (daily closes only) does not, which is the expected direction of the gap.

**3. Good risk sizing turns a vague trade idea into numbers you can check.**
₹5,00,000 capital, 1% risk, Reliance entry ₹1,284.70, stop 2 × ATR below at ₹1,226.02 →
**85 shares**, ₹1.09 lakh deployed, ₹4,988 maximum loss. With a 2R target (₹1,402), the simulation gives
**17% target first, 44% stop first, 39% neither within a month**, so the trade's expected value after charges
is **−₹1,068** under a flat-trend assumption. The edge has to come from the analysis, not from the reward-to-risk ratio.

**4. Market snapshot (11 Dec 2026):** Nifty 50 trend score +88 ("strong uptrend"); 40 of 54 large caps in
uptrends; 74% above their 200-day average; India VIX 14.9 ("normal").

---

## 2. What the site does

| Page | What you get |
|---|---|
| **Home** | The day at a glance: Nifty's last session, sectors, the strongest trends, and a worked example of each question the site answers |
| **Market pulse** | Nifty, Sensex, Bank Nifty, India VIX with sparklines; Nifty trend; breadth (advancers/decliners, % above 50/200-day averages); sector performance for 1D–1Y; top movers; global cues (US, Asia, crude, gold, USD/INR, US 10Y); market news mood |
| **Trend scanner** | Scores 54 large caps (or your own list) and filters: strong uptrends, fresh uptrends, near 52-week high on volume, pullbacks in uptrends, oversold, downtrends. Click a row to open the stock |
| **Stock analysis** | Today's move vs a typical day; an **overall outlook** scorecard; candlestick chart with averages, Bollinger, Supertrend, support/resistance, volume, RSI, MACD; trend breakdown and age; past swings, drawdowns, biggest days, monthly heatmap, seasonality; fundamentals and analyst targets; correlation and beta to Nifty, sector, rupee, crude, gold, US yields and the previous US session |
| **Probability lab** | Chance of being higher after 1/5/20/60 days with a walk-forward back-test and calibration chart; what pushed today's estimate; the 40 most similar past setups and what happened next; Monte Carlo targets (+10…+50%, −5…−30%), fan chart, target-before-stop |
| **News & sentiment** | Headlines for the stock, its sector and the market from 6 sources, each scored −1…+1; tone and headline count by day; score any headline yourself |
| **Risk & position size** | Quantity from capital and risk %; stop-loss suggestions (ATR, chandelier, swing lows, Supertrend); break-even win rate, expected value after charges, Kelly fraction; Indian charges (STT, exchange, SEBI, stamp duty, GST); volatility, max drawdown, VaR, expected shortfall, Sharpe, Sortino, beta |
| **Intraday** | 1/5/15-minute candles with VWAP and EMAs; opening-range breakout; classic, Camarilla and CPR pivots; relative volume; a five-signal intraday bias; chance of touching each level before the close |
| **F&O options** | Expected move by expiry; strategy builder (9 presets or any legs) with payoff at expiry and today, max profit/loss, breakevens, probability of profit, net Greeks; option-chain CSV analysis (PCR, max pain, OI walls, change in OI, IV smile); theoretical chain; implied-volatility calculator |
| **How it works** | Every method, formula, data source and limitation, on the site itself |

---

## 3. How it works

```
 Yahoo Finance (NSE/BSE prices, indices,      Public RSS: Google News, Economic Times,
 sector indices, global markets, profiles)    Moneycontrol, Livemint, Business Standard
               │                                              │
          lib/data.py  (cached 5 min–1 h)              lib/news.py  (cached 15 min)
               │                                              │  VADER + finance lexicon
               ▼                                              ▼
 lib/indicators.py ──► lib/trend.py ──► lib/scorecard.py ◄── sentiment scores
        │                  │                  ▲
        │                  ▼                  │
        ├──────► lib/probability.py ──────────┘   (walk-forward ML + nearest neighbours)
        ├──────► lib/montecarlo.py                (filtered historical simulation)
        ├──────► lib/history.py                   (swings, drawdowns, seasonality)
        ├──────► lib/risk.py                      (sizing, stops, VaR, charges)
        ├──────► lib/intraday.py                  (VWAP, pivots, touch probability)
        └──────► lib/options.py                   (Black-Scholes, payoffs, chain CSV)
                                   │
                    lib/analysis.py (shared, cached per symbol)
                                   │
              api/pages/*.py  ──►  JSON over HTTP (api/server.py, answers kept 5 min)
                                   │
              web/src  ──►  React pages + hand-written SVG charts
```

Design choices:

- **All calculation code is plain Python in `app/lib`**, with no page or drawing code in it, so it is unit-tested
  offline. The website and the earlier Streamlit version (`app/views`) both use it, so their numbers agree.
- **The view is in the address.** The stock and the open tab are part of the URL, so any view can be shared.
- **Caching** keeps the app fast and polite to data providers: prices 5 min, profiles and models 1 hour, news 15 min.
  A failed lookup is never kept, so the next visitor gets a fresh try.
- **No NSE scraping.** Option-chain numbers come from a CSV the user downloads from nseindia.com, or are computed
  with Black-Scholes from an implied volatility the user chooses (India VIX by default for Nifty).
- **Charts never rely on colour alone.** Up candles are hollow and down candles filled, lines differ by dash as well
  as colour, and most charts have a "See the numbers" table.
- **Recent sessions are never silently missing.** When Yahoo's newest daily bar is late, it is rebuilt from the
  5-minute bars of that session.

---

## 4. The methods in plain language

**Trend score (−100…+100).** Five pieces of evidence with fixed caps: moving-average stack (±30), 60-day
regression slope weighted by R² (±25), ADX signed by +DI/−DI (±20), higher highs/lows (±15), 3-month return (±10).
**Trend age** = trading days on the same side of the 50-day average, forgiving up to 2 whipsaw days.

**Direction model.** Each day is described by 24 features known at that close. The target is "higher N days later?".
Training is walk-forward: fit on the past, leave an N-day gap so overlapping targets cannot leak, predict the next
block, five times. Reported: accuracy vs the base rate, AUC, Brier score vs the base rate, calibration.
Final probability = `base rate + w × (model − base rate)`, with `w` from 0 (AUC 0.50) to 1 (AUC 0.60), halved if
the Brier score was worse than the base rate's.

**Similar setups.** Standardise 8 setup features, find the 40 nearest past days (spaced at least N days apart),
and summarise what happened N days later.

**Monte Carlo targets.** Divide 5 years of daily returns by the volatility at the time (EWMA, λ = 0.94) to get
"shocks" with the stock's real fat tails; resample them in 5-day blocks, scale by today's volatility, let volatility
update daily with a slow pull back to its long-run level, and apply an explicit trend assumption (flat by default).

**Outlook scorecard.** Trend 35%, market & sector 20%, momentum 15%, model 15%, news 15%. A structured summary,
not a probability.

**News sentiment.** VADER with ~150 finance words and phrases ("downgrade", "plunges", "order win",
"lower circuit", "FII selling"); recent headlines weigh more (half-life 3 days).

**Risk.** Quantity = (capital × risk %) ÷ (entry − stop). Break-even win rate = 1 ÷ (1 + reward/risk).
VaR 95% = 5th percentile of daily returns. Charges at editable approximate Indian rates.

**Options.** Black-Scholes prices and Greeks (Indian index and stock options are European), implied volatility by
Brent's method, probability of profit from the lognormal distribution, max pain, put-call ratio.

---

## 5. Project structure

```
stock-analysis-lab/
├── api/
│   ├── server.py             HTTP API: routes, input checks, caching; also serves the built site
│   └── pages/                one file per group of pages (home, market, stock, odds, headlines, trade, session, fno)
├── web/
│   ├── src/pages/            one file per page
│   ├── src/sections/         home page sections, header, footer
│   ├── src/plots.tsx         SVG charts: candles, lines, bars, histogram, fan, payoff
│   ├── src/ui.tsx            shared parts: stock picker, tabs, fields, tables
│   └── src/api.ts            reads the API, with loading, error and retry states
├── app/
│   ├── streamlit_app.py      the earlier Streamlit version of the site
│   ├── lib/                  all calculations (no UI), unit-tested
│   │   ├── universe.py       symbols: indices, sector indices, global cues, 54 large caps, symbol parsing
│   │   ├── data.py           Yahoo Finance prices, batch downloads, company info (cached)
│   │   ├── cache.py          keeps answers for a set time; failed lookups are never kept
│   │   ├── news.py           RSS feeds, de-duplication, finance-aware sentiment, aggregation
│   │   ├── indicators.py     SMA/EMA, RSI, MACD, Bollinger, ATR, ADX, OBV, stochastic, Supertrend
│   │   ├── trend.py          trend score, regression slope, swing points, trend age, support/resistance
│   │   ├── history.py        period returns, zigzag swings, drawdowns, big days, monthly returns, seasonality
│   │   ├── probability.py    features, walk-forward direction model, skill weighting, nearest neighbours
│   │   ├── montecarlo.py     filtered historical simulation, target/stop probabilities, closed-form check
│   │   ├── scorecard.py      momentum/news/model scores and the overall outlook
│   │   ├── risk.py           position sizing, stops, Kelly, VaR/CVaR, Sharpe/Sortino/beta, Indian charges
│   │   ├── intraday.py       VWAP, opening range, pivots, Parkinson volatility, touch probability, bias
│   │   ├── options.py        Black-Scholes, Greeks, IV, strategies, payoff stats, NSE chain CSV, max pain
│   │   ├── analysis.py       cached per-symbol building blocks shared by pages
│   │   ├── charts.py         Plotly figures (Streamlit version)
│   │   └── ui.py             formatting, badges, notices (Streamlit version)
│   └── views/                one file per page (Streamlit version)
├── tests/                    107 offline tests on synthetic data
├── scripts/run_app.py        start the Streamlit version from any folder
├── .streamlit/config.toml    theme and server settings
├── requirements.txt          what the website needs (pinned)
├── requirements-streamlit.txt  adds Streamlit and Plotly for the earlier version
├── requirements-dev.txt      adds pytest
├── vercel.json               how the site is hosted (section 8)
└── pyproject.toml            project metadata and pytest settings
```

---

## 6. Run it on your computer

Needs Python 3.12 or newer, Node.js 22.12 or newer, and an internet connection (prices and news are fetched live).

```powershell
cd "stock-analysis-lab"
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
cd web
npm install
npm run build
cd ..
.venv\Scripts\python.exe api\server.py
```

Open http://localhost:8600. On macOS/Linux use `.venv/bin/python` instead of `.venv\Scripts\python.exe`.

To work on the pages, keep the server running and start `npm run dev` in `web`; http://localhost:5200 then updates as
you save.

Using it:

1. Type a company name or any NSE symbol (`IRCTC`, `TATAPOWER`, `DMART`) in the stock bar of any stock page. Choose
   **BSE** for BSE prices, or add `.BO` yourself. The other pages follow the stock you picked.
2. Start at **Market pulse**, find candidates in **Trend scanner**, study one in **Stock analysis** and
   **Probability lab**, check **News**, then size the trade in **Risk & position size**.
3. For options, download the option chain CSV from nseindia.com (Market Data → Option Chain → Download (.csv))
   and upload it on the **F&O options** page.

---

## 7. Tests

```powershell
.venv\Scripts\python.exe -m pytest
```

107 tests run offline on synthetic price series in under a minute. They check, among other things:

- indicators against hand-computed values (RSI = 100 on a rising series, ATR on constant bars);
- the trend score on synthetic up- and downtrends, regression slope recovery, trend-age whipsaw handling;
- swings and drawdowns on hand-built price paths;
- **no look-ahead**: features computed on truncated data equal those computed on full data;
- the model on a random walk shows no edge, and skill weighting never moves the estimate further from the base rate;
- Monte Carlo: zero drift keeps the expected price, touch ≥ end-beyond, target/stop/neither sum to 100%;
- Black-Scholes against the textbook value (10.4506), put-call parity, IV round trip, iron condor max profit/loss
  and breakevens, unlimited-risk detection;
- parsing a real-format NSE option-chain CSV, PCR, max pain and OI walls;
- position sizing, Kelly, charges, Indian number formatting, symbol parsing, sentiment direction;
- **the API over real HTTP**: every address answers, prices match the source series, sizing respects the risk budget,
  and bad input gets a readable message instead of a crash.

---

## 8. Put it online

The site runs on [Vercel](https://vercel.com). `vercel.json` describes one project with two parts: the built React site,
and the Python API as a function in Mumbai, close to its visitors. Addresses under `/api` go to Python and
everything else to the site.

```powershell
npx vercel@latest deploy --prod
```

- Vercel builds both parts itself: `npm run build` in `web`, and the packages in `requirements.txt`.
- Its CDN keeps each answer for 5 minutes and shares it between visitors. While it fetches the next one it may show the
  previous answer: for 5 more minutes in trading hours, up to an hour when the market is closed.
- The first visitor after a quiet spell waits longer, because the server starts and reads about 80 price series.

Any host that runs a long-lived Python process also works:

- Build: `pip install -r requirements.txt && cd web && npm ci && npm run build`
- Start: `python api/server.py`
- Environment: `HOST=0.0.0.0`; most hosts set `PORT` themselves.

Note: Yahoo Finance sometimes rate-limits shared cloud servers. If a page says market data is not available, wait a
minute and try again.

---

## 9. Explaining it in an interview

### 30-second pitch

"I built a web app for analysing Indian stocks. It pulls live NSE prices and news from six sources and answers
practical questions: is the stock trending, how big are its usual swings, what's the chance it's up in a month or
reaches +30% in six months, and how many shares to buy with a stop-loss. The part I'm proudest of is the honesty
layer: I back-tested the prediction model walk-forward and found it's barely better than a coin flip, so the app
measures its own skill and shrinks the probability towards the base rate instead of showing a fake 80%."

### 2-minute walkthrough (situation → task → action → result)

- **Situation:** retail traders in India see charts, tips and news everywhere, but rarely numbers they can test.
  SEBI's own studies show most individual F&O traders lose money.
- **Task:** build one tool that turns free data into probabilities and risk limits, and is honest about uncertainty.
- **Action:** a Python data layer (Yahoo Finance + RSS), indicator and trend-scoring modules, a walk-forward
  machine-learning model with calibration, a Monte Carlo simulator for price targets, a nearest-neighbour
  "similar setups" view, position sizing with Indian charges, intraday pivots and VWAP, and a Black-Scholes options
  toolkit, served by a small HTTP API to a React and TypeScript website, with 107 automated tests.
- **Result:** across 15 stock/horizon tests, out-of-sample AUC averaged 0.505, so the app reports base rates rather
  than false confidence. The Monte Carlo matched the closed-form formula within a few points, and the risk page shows
  concretely why a 2:1 trade can still have negative expected value after costs.

### Live demo script (4 minutes)

1. **Market pulse:** "Nifty is in a strong uptrend; 40 of 54 large caps agree; VIX is calm."
2. **Trend scanner:** filter "Pullback in an uptrend", click a stock.
3. **Stock analysis:** outlook scorecard, then the *Past ups & downs* tab: "its average rally is X%, the current one is Y%."
4. **Probability lab:** show the calibration chart and the "No reliable edge / Mixed" verdict, then the +30% target table.
5. **Risk & position size:** quantity, loss at stop, target-before-stop odds, expected value after charges.
6. **F&O options:** an iron condor payoff with breakevens and probability of profit.

### Questions you will probably get, with answers

**Why not just train a deep-learning model to predict prices?**
More complex models fit noise faster. When I tried a larger model, its out-of-sample ranking (AUC) did not improve
but its probabilities became more over-confident (predicted 71%, actual 55%). Daily price direction is close to a
random walk, so evaluation discipline matters more than model size.

**How did you prevent look-ahead bias?**
Features use only data up to each day's close (a unit test recomputes them on truncated data and checks they are
identical). The target looks N days ahead, so training data ends N days before each test block (a gap). Tests are
walk-forward: the model never sees the future it is scored on.

**What is AUC and why did you use it alongside accuracy?**
Accuracy depends on a 50% cut-off and on class balance: a stock that rose 55% of days gives 55% accuracy for
"always up". AUC measures how well the model *ranks* up-days above down-days regardless of threshold;
0.5 is random. Brier score checks whether the probabilities themselves are accurate.

**What is calibration?**
If a model says 70% on 100 days, about 70 of them should go up. I bin the out-of-sample predictions and plot
predicted vs actual; a flatter line than the diagonal means over-confidence.

**How does the skill-weighted probability work?**
`base rate + w × (model − base rate)`. `w` goes from 0 at AUC 0.50 to 1 at AUC 0.60 and is halved if the Brier score
lost to the base rate. It's a simple form of shrinkage: the less proven the model, the closer to the prior.

**How do you estimate the chance of +30% in 6 months?**
Filtered historical simulation: standardise past returns by their volatility at the time, resample those shocks in
5-day blocks, rescale by today's volatility with daily updates, and simulate 10,000 paths. The trend assumption is
explicit (flat by default), and I check results against the reflection-principle formula.

**Why is the default trend assumption flat?**
Expected return is the hardest number in finance to estimate and has the biggest effect over months. Using the
last 5 years' growth assumes the past repeats. Flat is the cautious default; the user can change it and see the impact.

**How does the news sentiment work and what are its limits?**
VADER, a rule-based sentiment model, plus ~150 finance terms it doesn't know ("downgrade", "order win",
"lower circuit"). It reads headlines only, so it misses context and numbers, and because free feeds have no long
history, I did not put sentiment into the back-tested model; it only feeds the scorecard, with a stated weight.

**How is position size calculated?**
Risk budget ÷ distance to the stop. With ₹5 lakh and 1% risk, the most I can lose is ₹5,000; if the stop is ₹58.68
below entry, that's 85 shares. The stop comes from volatility (ATR) so it sits outside normal daily noise.

**What are max pain and PCR?**
Max pain is the expiry price at which option holders as a group collect the least. PCR is total put open interest ÷
call open interest; high PCR is usually read as put writers expecting support. Both are sentiment gauges, not forecasts.

**Why didn't you scrape NSE for the option chain?**
NSE restricts automated access to its site. The app reads the CSV that NSE offers for download instead, and
otherwise prices options with Black-Scholes from a volatility the user chooses.

**What would you improve next?**
A proper backtest of full trading rules with costs and slippage, earnings-date awareness, a news archive so
sentiment can be tested, portfolio-level risk across several positions, and alerts.

---

## 10. Resume bullets

- Built a 10-page website for Indian equities, intraday and F&O analysis with a **Python** API (pandas, scikit-learn,
  SciPy, Starlette) and a **React/TypeScript** front end with hand-written SVG charts, using NSE/BSE prices and news
  from 6 sources, with 107 automated tests.
- Designed a **walk-forward back-tested** direction model (24 features, logistic regression + gradient boosting) with
  calibration and a skill-weighting rule; documented that out-of-sample AUC averaged **0.505 across 15 tests**, and
  built the app to show base rates instead of over-confident predictions.
- Implemented a **Monte Carlo** engine (10,000 paths, filtered historical simulation) for target and stop
  probabilities, validated against a closed-form reflection-principle formula.
- Built risk tooling: volatility-based position sizing, VaR/expected shortfall, Kelly sizing and Indian transaction
  charges (STT, GST, stamp duty), plus a **Black-Scholes** options module with Greeks, implied volatility, strategy
  payoffs and NSE option-chain analysis (PCR, max pain).

---

## 11. Glossary

| Term | Meaning |
|---|---|
| ATR | Average true range: the typical daily price move |
| ADX, +DI, −DI | Trend strength (ADX above 25 = trending) and direction |
| RSI | 0–100 momentum gauge; above 70 stretched up, below 30 stretched down |
| MACD | Difference of 12- and 26-day EMAs; its histogram shows momentum turning |
| VWAP | Volume-weighted average price for the session |
| CPR | Central pivot range from yesterday's high/low/close |
| Drawdown | Fall from the previous peak |
| Base rate | How often the stock was higher N days later, historically |
| AUC | Probability the model ranks a random up-day above a random down-day (0.5 = chance) |
| Brier score | Mean squared error of probabilities (lower is better) |
| VaR / expected shortfall | Loss exceeded on 5% of days / average loss on those days |
| Implied volatility (IV) | Volatility priced into options; India VIX is Nifty's 30-day IV |
| Greeks | Delta (price), gamma (delta change), theta (time decay), vega (IV sensitivity) |
| PCR | Put-call ratio of open interest |
| Max pain | Expiry price where option holders collectively receive the least |

---

## 12. Limitations and next steps

- Probabilities describe the past; earnings, policy, budgets and global shocks can break any pattern.
- Free data can be delayed or occasionally wrong; always confirm prices with a broker before trading.
- Daily-close simulation slightly understates intraday touches; options assume constant volatility (no smile).
- Lot sizes, expiry weekdays and charge rates change through circulars and budgets; defaults are editable.
- Next: rule-based backtests with costs and slippage, earnings calendar, saved watchlists and alerts,
  portfolio-level risk, and an archived news dataset so sentiment can be back-tested.

---

## 13. Credits and license

Data: Yahoo Finance (via `yfinance`), Google News, Economic Times, Moneycontrol, Livemint and Business Standard
RSS feeds. Sentiment: VADER (Hutto & Gilbert, 2014). Code is released under the MIT License (see `LICENSE`).
No market data is stored in this repository: prices and news are fetched
at run time and remain subject to those providers' terms of use.
