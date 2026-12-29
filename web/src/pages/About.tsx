import { useEffect, type ReactNode } from "react";
import { bring } from "../motion";
import { Sheet } from "../ui";

const Weights = ({ caption, head, rows }: { caption: string; head: [string, string, string]; rows: [string, string, string][] }) => (
  <Sheet caption={caption} head={<><th>{head[0]}</th><th className={/\d/.test(rows[0][1]) ? "n" : ""}>{head[1]}</th><th>{head[2]}</th></>}>
    {rows.map(([a, b, c]) => <tr key={a}><th scope="row">{a}</th><td className={/\d/.test(rows[0][1]) ? "n" : "long"}>{b}</td><td className="long">{c}</td></tr>)}
  </Sheet>
);

const METHODS: { id: string; title: string; body: ReactNode }[] = [
  { id: "sources", title: "Where the data comes from", body: (
    <Weights caption="Data sources" head={["What", "Source", "Good to know"]} rows={[
      ["Prices", "Yahoo Finance", "NSE and BSE stocks, indices, sector indices and world markets, daily and intraday. Adjusted for splits and dividends. They can lag by a few minutes. One-minute history goes back about 7 days, 5 and 15 minutes about 60."],
      ["Company facts", "Yahoo Finance", "Profile, valuation and analyst targets. Coverage differs from company to company."],
      ["News", "Public RSS feeds", "Google News search, Economic Times Markets, Moneycontrol, Mint Markets, Business Standard Markets and Yahoo Finance, refreshed every 15 minutes."],
      ["Option chain", "A CSV you download", "From nseindia.com or your broker. Stock Lab does not scrape NSE."]]} />
  ) },
  { id: "trend", title: "Trend score", body: (
    <>
      <p>Five separate pieces of evidence add up to a score from −100 to +100. Each one is capped, so no single indicator decides.</p>
      <Weights caption="Parts of the trend score" head={["Part", "Most", "How it is measured"]} rows={[
        ["Moving averages", "±30", "Price above or below its 20, 50 and 200-day averages, and whether they are in order"],
        ["Slope", "±25", "A straight line through 60 days of log prices, a year's worth, weighted by how well it fits"],
        ["ADX direction", "±20", "Strength of the trend, signed by which side is stronger"],
        ["Swings", "±15", "Higher highs and higher lows, or lower highs and lower lows"],
        ["Three-month momentum", "±10", "The 63-day return, flattened so extremes stop counting extra"]]} />
      <p>50 or more is a strong uptrend, 20 or more an uptrend, −20 to 20 sideways, −20 or less a downtrend and −50 or less a strong downtrend. Trend age counts trading days on the same side of the 50-day average, forgiving up to two whipsaw days.</p>
    </>
  ) },
  { id: "direction", title: "Chance of going up", body: (
    <>
      <p>The question is whether the close some days from now will be above today's close, or above a level you choose. Two models answer it, a regularised logistic regression and a shallow gradient-boosted tree, and their answers are averaged.</p>
      <p>They read about 24 things: returns over 1 to 60 days, distance from the averages, RSI, MACD, Bollinger position, ATR, volatility, volume, ADX, the place in the 52-week range, Nifty's own moves and trend, return against Nifty, and the level and change of India VIX.</p>
      <p>Each test trains only on the past, leaves a gap so overlapping answers cannot leak, then predicts the next block. This repeats for five blocks over the most recent half of the history. The results are checked by accuracy against always guessing the usual outcome, by AUC, by Brier score and by a calibration curve.</p>
      <p className="formula">final chance = base rate + w × (model − base rate)</p>
      <p>The weight w rises from 0 at an AUC of 0.50 to 1 at 0.60, and is halved if the model's Brier score was worse than the base rate's.</p>
      <p className="finding">Across 15 tests on different stocks and horizons, the AUC ran from 0.45 to 0.58 and averaged <b>0.505</b>, where 0.50 is a coin flip. Price indicators carry very little reliable information about direction, so the page shows that instead of a confident 80%.</p>
    </>
  ) },
  { id: "similar", title: "Similar past days", body: <p>Eight features of the setup are put on one scale, and the 40 past days closest to today are picked. They are spaced apart by at least the horizon, so one long episode is not counted many times. Their later returns show what usually followed. With about 40 cases, expect noisy answers.</p> },
  { id: "targets", title: "Chance of reaching a target", body: (
    <>
      <p>This is a filtered historical simulation of 10,000 paths.</p>
      <ol><li>Five years of daily returns are divided by the volatility of their time, which leaves shocks that keep the stock's real extremes.</li>
        <li>Shocks are drawn in runs of five days in a row and scaled by today's volatility, which updates every simulated day and drifts slowly back to its long-run level.</li>
        <li>The trend is your choice: flat, which is the default, the last five years' growth, or your own yearly rate.</li></ol>
      <p>The page reports the chance to touch each target on a daily close, to still be beyond it at the end, the typical days to get there, and whether the target or the stop comes first. A textbook formula for a random walk is shown next to it as a check.</p>
    </>
  ) },
  { id: "outlook", title: "Overall outlook", body: (
    <>
      <p>A weighted average of five scores, each from −100 to +100. It summarises evidence. It is not a probability or a recommendation.</p>
      <Weights caption="Parts of the outlook" head={["Part", "Weight", "What it uses"]} rows={[
        ["Trend", "35%", "The stock's own trend score"], ["Market and sector", "20%", "The trend scores of Nifty and of the sector index"], ["Momentum", "15%", "RSI, MACD against ATR, and Supertrend"],
        ["Model", "15%", "The 20-day chance above, measured from 50%"], ["News", "15%", "The tone of recent headlines, damped when there are fewer than 8"]]} />
    </>
  ) },
  { id: "news", title: "News tone", body: <p>VADER, a rule-based model for short text, with about 150 finance words and phrases added, such as "downgrade", "order win", "lower circuit" and "FII selling". Each headline scores −1 to +1: 0.15 or more is positive, −0.15 or less negative. A headline's weight halves every 72 hours. Tone misses context, numbers and sarcasm, and free feeds have no long history, so news is not part of the tested model.</p> },
  { id: "formulas", title: "Risk, intraday and options", body: (
    <dl className="formulas">
      <div><dt>Position size</dt><dd>(capital × risk %) ÷ (entry − stop), rounded down to whole lots and capped by your capital</dd></div>
      <div><dt>Break-even win rate</dt><dd>1 ÷ (1 + reward ÷ risk)</dd></div>
      <div><dt>Kelly fraction</dt><dd>p − (1 − p) ÷ b, where p is the chance to win and b the reward for each rupee risked</dd></div>
      <div><dt>Value at risk, 95%</dt><dd>The 5th percentile of daily returns. Expected shortfall is the average of the days beyond it</dd></div>
      <div><dt>Charges</dt><dd>Brokerage, STT, exchange fees, SEBI fee, stamp duty and GST, at approximate rates you can edit</dd></div>
      <div><dt>VWAP</dt><dd>Sum of typical price × volume ÷ sum of volume, starting again each session</dd></div>
      <div><dt>Pivots</dt><dd>Classic, Camarilla and central range, from the previous session's high, low and close</dd></div>
      <div><dt>Chance to touch a level today</dt><dd>2 × (1 − Φ(|ln(level ÷ price)| ÷ (σ × √(minutes left ÷ 375)))), with σ from Parkinson's high and low estimator</dd></div>
      <div><dt>Option prices and Greeks</dt><dd>Black-Scholes with European exercise, as Indian index and stock options have</dd></div>
      <div><dt>Implied volatility</dt><dd>Solved with Brent's root-finding method</dd></div>
      <div><dt>Chance of profit</dt><dd>From the lognormal distribution at the volatility you choose</dd></div>
      <div><dt>Max pain and put-call ratio</dt><dd>The strike where option holders collect least in total, and total put OI ÷ total call OI</dd></div>
    </dl>
  ) },
];

export default function About() {
  // Arriving from another page with a #section in the address: the section did not exist when the browser looked for it.
  useEffect(() => {
    const target = location.hash && document.getElementById(location.hash.slice(1));
    if (target) requestAnimationFrame(() => bring(target, true));
  }, []);
  return (
    <>
      <header className="manifesto" data-bar="dark">
        <h1 id="title" tabIndex={-1}>Every number here can be <em>read, tested</em> and <em className="sky">doubted</em></h1>
        <div className="head-side"><p>Stock Lab turns free public market data into the questions a trader asks. Is it trending? How far does it swing? What are the odds of a 30% gain? How much should I buy, and where is my stop?</p>
          <p>The calculations are plain Python: pandas, NumPy, SciPy and scikit-learn. It never logs in to a broker or a Demat account, cannot see holdings and cannot place orders.</p></div>
      </header>
      <div className="page methods">
        <nav aria-label="On this page"><ul>{[...METHODS, { id: "limits", title: "Limits" }].map((m) => <li key={m.id}><a href={`#${m.id}`}>{m.title}</a></li>)}</ul></nav>
        <div>{METHODS.map((m) => <section key={m.id} id={m.id} aria-labelledby={`${m.id}-h`}><h2 id={`${m.id}-h`}>{m.title}</h2><div className="prose">{m.body}</div></section>)}</div>
      </div>
      <section className="limits" id="limits" data-bar="gold" aria-labelledby="limits-h"><h2 id="limits-h">Read the limits first</h2>
        <ul><li>Past patterns do not guarantee future results. Earnings, policy decisions, budgets and global shocks can move a price far beyond any range it has shown before.</li>
          <li>Free data can be late, missing or sometimes wrong. Check prices with your broker before trading.</li>
          <li>Lot sizes, expiry days and charges change through exchange circulars and budgets. The defaults are starting points you can edit.</li>
          <li>This is a tool for analysis and learning. It is not investment advice, and it is not registered with SEBI as an investment adviser or research analyst.</li></ul></section>
    </>
  );
}
