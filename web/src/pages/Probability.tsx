import { useState } from "react";
import { useApi, type Who } from "../api";
import { chance, exact, fixed, long, num, pct, plus, price, share, signed } from "../format";
import { Calibration, FanChart, Histogram, type Bin, type FanPoint } from "../plots";
import { useSymbol } from "../router";
import { Await, Bars, Meter, NumberField, PageHead, Segs, Sheet, Stat, StockBand, Toggles, WhoLine } from "../ui";

type Direction = Who & {
  horizon: number; threshold: number; message: string;
  model: null | { chance: number; raw: number; base: number; weight: number; verdict: string; since: string; testDays: number; accuracy: number; usual: number; auc: number; brier: number; brierBase: number;
    sureAccuracy: number | null; sureShare: number; calibration: { predicted: number; actual: number; days: number }[]; drivers: { name: string; contribution: number }[] };
  similar: null | { count: number; up: number; allUp: number; median: number; allMedian: number; low: number; high: number; bins: Bin[]; days: { date: string; after: number }[] };
};
type Drift = "zero" | "historical" | "custom";
type Targets = Who & {
  days: number; volNow: number; volUsual: number; driftYear: number; growth: number; midLow: number; midHigh: number;
  rows: { move: number; price: number; touch: number; end: number; days: number | null; check: number }[]; past: { date: string[]; close: number[] }; fan: FanPoint[]; ends: Bin[];
  race: { target: number; stop: number; first: number; stopFirst: number; neither: number; needed: number };
};

const HORIZONS = [[1, "1 day"], [5, "1 week"], [20, "1 month"], [60, "3 months"]] as const;
const WINDOWS = [[21, "1 month"], [63, "3 months"], [126, "6 months"], [252, "1 year"]] as const;
const DRIFTS = [["zero", "Flat"], ["historical", "Like the last 5 years"], ["custom", "My own"]] as const;
const MOVES = [50, 40, 30, 20, 15, 10, 5, -5, -10, -15, -20, -30].map((m) => [m, signed(m) + "%"] as const);
const small = (v: number) => (v > 0 && v < 1 ? "<1%" : share(v));

function Backtest({ m }: { m: NonNullable<Direction["model"]> }) {
  const better = (m.accuracy - m.usual) * 100;
  return (
    <>
      <div className="block-head minor"><h3>How the model did when tested</h3><p>Trained only on the past and tested on what came next, five times over, from {long(m.since)}: {num(m.testDays)} test days.</p></div>
      <dl className="tile facts">
        <Stat label="Right about the direction" value={share(m.accuracy * 100, 1)} note={`${plus(better, 1)} points against always guessing the usual outcome`} />
        <Stat label="AUC" value={fixed(m.auc, 3)} note="0.50 is a coin flip, 0.60 is good for prices" />
        <Stat label="Brier score" value={fixed(m.brier, 3)} note={`${fixed(m.brierBase, 3)} for its own history. Lower is better`} />
        <Stat label="When it was confident" value={m.sureAccuracy === null ? "–" : share(m.sureAccuracy * 100, 1)} note={`right, on ${share(m.sureShare * 100)} of days`} />
      </dl>
      <div className="halves">
        <article className="tile"><h3>Can its percentages be trusted?</h3><Calibration points={m.calibration} /><p className="hint">On the dotted line, a stated 55% really happened 55% of the time. A flatter line means the model is too sure of itself.</p></article>
        <article className="tile"><h3>What pushes today's estimate</h3><Bars rows={m.drivers.map((d) => ({ name: d.name[0].toUpperCase() + d.name.slice(1), value: d.contribution }))} format={(v) => plus(v)} />
          <p className="hint">From the logistic-regression half of the model, in log-odds, comparing today with its ten-year average.</p></article>
      </div>
    </>
  );
}

function Race({ r }: { r: Targets["race"] }) {
  return (
    <>
      <div className="race" role="img" aria-label={`Target first ${Math.round(r.first)}%, neither ${Math.round(r.neither)}%, stop first ${Math.round(r.stopFirst)}%`}>
        <span className="r-target" style={{ flexGrow: r.first }}>{Math.round(r.first)}%</span><span className="r-none" style={{ flexGrow: r.neither }}>{Math.round(r.neither)}%</span><span className="r-stop" style={{ flexGrow: r.stopFirst }}>{Math.round(r.stopFirst)}%</span></div>
      <ul className="race-key"><li className="r-target">Target first</li><li className="r-none">Neither</li><li className="r-stop">Stop first</li></ul>
    </>
  );
}

export default function Probability() {
  const [symbol] = useSymbol(), s = encodeURIComponent(symbol);
  const [horizon, setHorizon] = useState(20), [threshold, setThreshold] = useState(0);
  const [days, setDays] = useState(126), [drift, setDrift] = useState<Drift>("zero"), [custom, setCustom] = useState(12);
  const [moves, setMoves] = useState([40, 30, 20, 10, -10, -20]), [target, setTarget] = useState(20), [stop, setStop] = useState(8);
  const one = useApi<Direction>(`/api/direction?symbol=${s}&horizon=${horizon}&threshold=${threshold}`);
  const two = useApi<Targets>(`/api/targets?symbol=${s}&days=${days}&drift=${drift}&custom=${custom}&moves=${[...moves].sort((a, b) => a - b).join(",")}&target=${target}&stop=${stop}`);
  const d = one.data, m = d?.model, k = d?.similar, t = two.data;
  const window = WINDOWS.find(([v]) => v === days)![1], up = threshold ? `up more than ${threshold}%` : "higher", word = HORIZONS.find(([v]) => v === horizon)![1];
  const who = [t, d].find((x) => x?.id === symbol) ?? (one.busy ? null : d);
  return (
    <>
      <PageHead title="Probability lab" tone="cream">
        <p>Three ways to ask for the odds. Even good models rarely beat 50% by more than a few points on direction, and this page shows that instead of hiding it.</p>
      </PageHead>
      <StockBand who={who} />
      <div className="page">
        {who && <WhoLine who={who} />}
        <section className="block" aria-labelledby="q1">
          <div className="block-head"><h2 id="q1">Will it be higher?</h2></div>
          <div className="controls bare"><Segs label="After" options={HORIZONS} value={horizon} onChange={setHorizon} /><NumberField label="Count as up only above" unit="%" value={threshold} onChange={setThreshold} min={0} max={20} step={0.5} hint="0 counts any gain" /></div>
          <Await of={one} tall={420} wait="Training the model and testing it on years it has not seen.">
            {m ? (
              <div className="stack">
                <div className="verdict">
                  <article className="tile t-blue"><h3>Chance it is {up} in {word}</h3><p className="figure-xl gold">{chance(m.chance)}</p><p>and {chance(1 - m.chance)} that it is not.</p></article>
                  <article className="tile made"><h3>How that number is made</h3>
                    <ol><li><b>{chance(m.base)}</b><span>Its own history: how often it was {up} {word} later over ten years.</span></li><li><b>{chance(m.raw)}</b><span>What the model says about today.</span></li>
                      <li><b>{chance(m.weight)}</b><span>How much of the model's view is kept, by the skill it showed in testing.</span></li></ol><p className="ruled">{m.verdict}</p></article>
                </div>
                <Backtest m={m} />
              </div>
            ) : d && <p className="tile none">{d.message}</p>}
          </Await>
        </section>
        <section className="block" aria-labelledby="q2">
          <div className="block-head"><h2 id="q2">What happened last time?</h2><p>The {k?.count ?? 40} past days whose returns, averages, RSI, volatility and trend looked most like today, spaced apart so one episode is not counted twice.</p></div>
          <Await of={one}>{k ? (
            <div className="stack">
              <dl className="tile t-gold facts"><Stat label={`Higher ${word} later`} value={share(k.up)} note={`${share(k.allUp)} on all days`} /><Stat label="Middle return" value={pct(k.median, 1)} note={`${pct(k.allMedian, 1)} on all days`} />
                <Stat label="A bad case, 1 in 10" value={pct(k.low, 1)} /><Stat label="A good case, 1 in 10" value={pct(k.high, 1)} /></dl>
              <div className="wide-left"><article className="tile"><h3>What followed those days</h3><Histogram name={`Returns ${word} after the most similar days`} bins={k.bins} marks={[{ value: 0, name: "0%" }, { value: k.median, name: "Middle" }]} height={320} /></article>
                <article className="tile"><h3>The days themselves</h3><Sheet tall={330} caption="Similar days" head={<><th>Similar day</th><th className="n">{word} later</th></>}>{k.days.map((r) => <tr key={r.date}><th scope="row">{long(r.date)}</th><td className="n">{pct(r.after, 1)}</td></tr>)}</Sheet></article></div>
            </div>
          ) : d && <p className="tile none">There is not enough history for this comparison.</p>}</Await>
        </section>
      </div>
      <section className="deep" data-bar="dark" aria-labelledby="q3">
        <div className="page">
          <div className="block-head"><h2 id="q3">Can it reach my target?</h2><p>10,000 simulated paths built from the stock's own past moves at today's volatility. They show what is plausible, not what will happen.</p></div>
          <div className="controls bare"><Segs label="Within" options={WINDOWS} value={days} onChange={setDays} /><Segs label="Assume its trend stays" options={DRIFTS} value={drift} onChange={setDrift} />
            {drift === "custom" && <NumberField label="Expected yearly return" unit="%" value={custom} onChange={setCustom} min={-50} max={100} />}<Toggles label="Targets" options={MOVES} value={moves} onChange={setMoves} /></div>
          <Await of={two} tall={520} wait="Drawing 10,000 paths.">
            {t && (
              <div className="stack">
                <div className="wide-left">
                  <article className="tile"><h3>Chance of each target within {window}</h3>
                    {t.rows.length ? <Sheet caption={`Chance of each target within ${window}`} head={<><th>Target</th><th className="n">Price</th><th colSpan={2}>Touches it</th><th colSpan={2}>Still there at the end</th><th className="n">Typical days</th><th className="n">Textbook</th></>}>
                      {t.rows.map((r) => <tr key={r.move}><th scope="row">{signed(r.move)}%</th><td className="n">{exact(r.price, t.index)}</td><td className="bar-cell"><Meter value={r.touch} /></td><td className="n"><b>{small(r.touch)}</b></td><td className="bar-cell"><Meter value={r.end} /></td><td className="n"><b>{small(r.end)}</b></td><td className="n">{fixed(r.days, 0)}</td><td className="n">{small(r.check)}</td></tr>)}
                    </Sheet> : <p>Pick at least one target above.</p>}
                    <p className="hint">Textbook is a formula for a plain random walk at the same volatility. It checks the simulation, and usually lands a little higher.</p></article>
                  <article className="tile t-gold race-tile"><h3>Target or stop first?</h3>
                    <div className="two"><NumberField label="Target above today" unit="%" value={target} onChange={setTarget} min={1} max={200} /><NumberField label="Stop below today" unit="%" value={stop} onChange={setStop} min={1} max={50} /></div>
                    <Race r={t.race} /><p>The gain is {fixed(t.race.target / t.race.stop)} times the loss, so you need to win more than <b>{share(t.race.needed)}</b> of such trades to break even before costs.</p></article>
                </div>
                <article className="tile"><h3>Where the paths go</h3><FanChart name={t.name} index={t.index} past={t.past} fan={t.fan} levels={moves.filter((v) => Math.abs(v) >= 20).map((v) => ({ price: t.price * (1 + v / 100), name: `${signed(v)}%` }))} /></article>
                <div className="wide-left"><article className="tile"><h3>Where they end after {window}</h3><Histogram name={`Simulated returns after ${window}`} unit="paths" bins={t.ends} marks={[{ value: 0, name: "Today" }]} height={300} /></article>
                  <article className="tile"><h3>What it assumes</h3><dl className="pair tall"><div><dt>Volatility now, a year</dt><dd>{share(t.volNow)}</dd></div><div><dt>Its usual volatility</dt><dd>{share(t.volUsual)}</dd></div><div><dt>Trend assumed, a year</dt><dd>{pct(t.driftYear, 1)}</dd></div>
                    <div><dt>Growth in the last 5 years, a year</dt><dd>{pct(t.growth, 1)}</dd></div><div><dt>Half the paths end between</dt><dd>{price(t.midLow, t.index)} and {price(t.midHigh, t.index)}</dd></div></dl></article></div>
              </div>
            )}
          </Await>
        </div>
      </section>
    </>
  );
}
