import { useState } from "react";
import { useApi, type Who } from "../api";
import { Move } from "../charts";
import { chance, crore, day, exact, fixed, long, money, num, pct, plural, plus, price, share, signed, times } from "../format";
import { AsTable, Columns, Lines, PriceChart, type PriceData } from "../plots";
import { useParam, useSymbol } from "../router";
import { Await, Bars, Mood, PageHead, Segs, Sheet, Stat, StockBand, Tabs, Toggles } from "../ui";

type Num = number | null;
type Zone = { level: number; kind: "support" | "resistance"; touches: number; last: string; distance: number };
type StockData = Who & {
  industry: string; change: Num;
  today: { low: number; high: number; gap: number; typical: number; vsTypical: Num; volume: Num; low52: number; high52: number; place52: Num };
  trend: { score: number; label: string; age: number; since: string | null; slope: Num; fit: Num; adx: Num; parts: { part: string; points: number; max: number; detail: string }[];
    line: { date: string[]; close: Num[]; fitted: Num[] }; levels: Zone[] };
  facts: { rows: { name: string; value: Num; kind: string; note: string }[]; about: string | null; analysts: { mean: number; low: Num; high: Num; count: Num; view: string; upside: number } | null } | null;
};
type Outlook = { score: number; label: string; parts: { part: string; score: number; weight: number; contribution: number; detail: string }[]; chanceUp: Num; baseRate: Num; verdict: string };

function Verdict({ symbol }: { symbol: string }) {
  const of = useApi<Outlook>(`/api/outlook?symbol=${encodeURIComponent(symbol)}`), o = of.data;
  return (
    <section className="block" aria-labelledby="outlook">
      <div className="block-head"><h2 id="outlook">The next few weeks</h2><p>Five kinds of evidence, weighted into one score. It is a summary, not a promise.</p></div>
      <Await of={of} tall={380} wait="Training the model on ten years of prices and reading the news.">
        {o && (
          <div className="verdict">
            <article className="tile t-gold"><h3>Overall outlook</h3><p className="figure-xl">{signed(o.score)}</p><p><Mood text={o.label} /> on a scale from −100 to +100</p>
              {o.chanceUp !== null && <p className="ruled"><b>{chance(o.chanceUp)}</b> chance of being higher in 20 trading days, against {chance(o.baseRate)} in its own history.</p>}<p>{o.verdict}</p></article>
            <article className="tile evidence"><h3>What it is made of</h3>
              <ul>{o.parts.map((p) => (
                <li key={p.part}><span><b>{p.part}</b><small>{Math.round(p.weight * 100)}% weight</small></span>
                  <span className="bar-track"><i className={p.score >= 0 ? "up" : "down"} style={{ width: `${Math.abs(p.score) / 2}%` }} /></span>
                  <b className="n">{signed(p.score)}</b><small>{p.detail}. Adds {fixed(p.contribution)} to the total.</small></li>
              ))}</ul></article>
          </div>
        )}
      </Await>
    </section>
  );
}

const SPANS = [["3M", "3 months"], ["6M", "6 months"], ["1Y", "1 year"], ["2Y", "2 years"], ["5Y", "5 years"], ["10Y", "10 years"]] as const;
const LAYERS = [["sma20", "20-day average"], ["sma50", "50-day average"], ["sma200", "200-day average"], ["bands", "Bollinger band"], ["supertrend", "Supertrend"], ["levels", "Support and resistance"], ["volume", "Volume"], ["rsi", "RSI"], ["macd", "MACD"]] as const;
type Layer = (typeof LAYERS)[number][0];
type ChartData = PriceData & Record<"sma20" | "sma50" | "sma200" | "upper" | "lower" | "supertrend", Num[]> & { levels: Zone[] };

function ChartTab({ symbol, who }: { symbol: string; who: Who }) {
  const [span, setSpan] = useState<(typeof SPANS)[number][0]>("1Y");
  const [layers, setLayers] = useState<Layer[]>(["sma50", "sma200", "volume", "rsi", "macd"]);
  const of = useApi<ChartData>(`/api/chart?symbol=${encodeURIComponent(symbol)}&span=${span}`), d = of.data;
  const on = (l: Layer) => layers.includes(l);
  return (
    <div className="tile">
      <div className="controls"><Segs label="Period" options={SPANS} value={span} onChange={setSpan} /><Toggles label="Show" options={LAYERS} value={layers} onChange={setLayers} /></div>
      <Await of={of} tall={560}>{d && <PriceChart data={d} index={who.index} name={who.name} height={420}
        overlays={[...(on("sma20") ? [{ name: "20-day average", values: d.sma20, ink: "mute" as const }] : []), ...(on("sma50") ? [{ name: "50-day average", values: d.sma50, ink: "blue" as const }] : []),
          ...(on("sma200") ? [{ name: "200-day average", values: d.sma200, ink: "gold" as const }] : []), ...(on("supertrend") ? [{ name: "Supertrend", values: d.supertrend, ink: "ink" as const }] : [])]}
        band={on("bands") ? { upper: d.upper, lower: d.lower } : undefined} levels={on("levels") ? d.levels.map((l) => ({ price: l.level, name: `${l.kind === "support" ? "Support" : "Resistance"} ${num(l.level)}` })) : []}
        show={(["volume", "rsi", "macd"] as const).filter(on)} />}</Await>
      <p className="hint">{span === "5Y" || span === "10Y" ? "Beyond two years the chart draws closing prices as a line. " : "Hollow candles closed higher than they opened, filled candles closed lower. "}RSI above 70 is stretched up, below 30 stretched down.</p>
    </div>
  );
}

function TrendTab({ s }: { s: StockData }) {
  const t = s.trend;
  return (
    <div className="stack">
      <dl className="tile t-ink facts"><div><dt>Trend</dt><dd>{signed(t.score)}</dd><dd className="note"><Mood text={t.label} /></dd></div>
        <div><dt>Trend age</dt><dd>{plural(t.age, "day")}</dd><dd className="note">{t.since && `on this side of its 50-day average since ${long(t.since)}`}</dd></div>
        <div><dt>60-day slope</dt><dd>{pct(t.slope, 0)} a year</dd><dd className="note">fit {fixed(t.fit, 2)}, where 1 is a perfectly steady line</dd></div>
        <div><dt>ADX, trend strength</dt><dd>{fixed(t.adx, 0)}</dd><dd className="note">{(t.adx ?? 0) >= 25 ? "a strong trend" : "weak, or no trend"}</dd></div></dl>
      <div className="halves">
        <article className="tile"><h3>What makes up the score</h3>
          <Bars most={30} rows={t.parts.map((p) => ({ name: p.part, value: p.points, note: `Out of ±${p.max}. ${p.detail[0].toUpperCase()}${p.detail.slice(1)}.` }))} format={(v) => signed(v)} /></article>
        <article className="tile"><h3>Six months and the 60-day line</h3>
          <Lines name={`${s.name}, last six months`} labels={t.line.date} format={(v) => price(v, s.index)} height={330} series={[{ name: "Close", values: t.line.close, ink: "ink" }, { name: "60-day trend line", values: t.line.fitted, ink: "gold" }]} /></article>
      </div>
      <article className="tile"><h3>Where the price turned before</h3>
        {t.levels.length ? <Sheet caption="Support and resistance zones" head={<><th>Zone</th><th className="n">Level</th><th className="n">From here</th><th className="n">Turns there</th><th className="n">Last turn</th></>}>
          {t.levels.map((l) => <tr key={l.level}><th scope="row">{l.kind === "support" ? "Support" : "Resistance"}</th><td className="n">{exact(l.level, s.index)}</td><td className="n">{pct(l.distance, 1)}</td><td className="n">{l.touches}</td><td className="n">{long(l.last)}</td></tr>)}
        </Sheet> : <p>No turning points in the last year.</p>}</article>
    </div>
  );
}

type Leg = { direction: "Up" | "Down"; start: string; end: string; start_price: number; end_price: number; change_pct: number; trading_days: number; ongoing: boolean };
type Side = { count: number; avg_pct: Num; median_pct: Num; avg_days: Num };
type PastData = {
  periods: { period: string; return_pct: number }[]; days: { pct_up_days: number; avg_up_day: number; avg_down_day: number; streak: number }; gains: Day[]; losses: Day[]; date: string[]; close: number[]; below: number[];
  falls: { peak: string; trough: string; recovered: string | null; depth_pct: number; days_to_bottom: number; days_to_recover: Num }[]; months: { year: number; values: Num[] }[]; season: { month: string; avg: Num; positive: Num; years: Num }[];
};
type Day = { date: string; close: number; change_pct: number };

const BigDays = ({ title, rows, index }: { title: string; rows: Day[]; index: boolean }) => (
  <article className="tile"><h3>{title}</h3><Sheet caption={title} head={<><th>Date</th><th className="n">Close</th><th className="n">Change</th></>}>
    {rows.map((r) => <tr key={r.date}><th scope="row">{long(r.date)}</th><td className="n">{price(r.close, index)}</td><td className="n"><Move value={r.change_pct} /></td></tr>)}</Sheet></article>
);

function Swings({ symbol, past, index }: { symbol: string; past: PastData; index: boolean }) {
  const [size, setSize] = useState(10);
  const of = useApi<{ legs: Leg[]; stats: { Up: Side; Down: Side } | null }>(`/api/swings?symbol=${encodeURIComponent(symbol)}&size=${size}`), d = of.data;
  const turns = new Map<string, number>();
  d?.legs.forEach((l) => { turns.set(l.start, l.start_price); turns.set(l.end, l.end_price); });
  // Straight lines between turning points, so the swings sit on the price they summarise.
  const zig: Num[] = past.date.map(() => null), at = past.date.flatMap((x, i) => (turns.has(x) ? [i] : []));
  at.forEach((i, k) => { const j = at[k + 1]; if (j === undefined) { zig[i] = turns.get(past.date[i])!; return; } const a = turns.get(past.date[i])!, b = turns.get(past.date[j])!; for (let q = i; q < j; q++) zig[q] = a + ((b - a) * (q - i)) / (j - i); });
  const now = d?.legs[0];
  return (
    <section className="block" aria-labelledby="swings">
      <div className="block-head"><h2 id="swings">Rallies and falls</h2>
        <Segs label="Count a swing once the price turns by" options={[5, 8, 10, 15, 20, 25].map((v) => [v, `${v}%`] as const)} value={size} onChange={setSize} /></div>
      <Await of={of}>{d && (d.stats && now ? (
        <div className="stack">
          <dl className="tile t-sky facts">
            <div><dt>Average rally</dt><dd>{pct(d.stats.Up.avg_pct, 1)}</dd><dd className="note">median {pct(d.stats.Up.median_pct, 1)}</dd></div><div><dt>How long it lasts</dt><dd>{fixed(d.stats.Up.avg_days, 0)} days</dd><dd className="note">{plural(d.stats.Up.count, "rally", "rallies")}</dd></div>
            <div><dt>Average fall</dt><dd>{pct(d.stats.Down.avg_pct, 1)}</dd><dd className="note">median {pct(d.stats.Down.median_pct, 1)}</dd></div><div><dt>How long it lasts</dt><dd>{fixed(d.stats.Down.avg_days, 0)} days</dd><dd className="note">{plural(d.stats.Down.count, "fall")}</dd></div></dl>
          <article className="tile"><p className="lede">Right now it is {now.direction.toLowerCase()} <b>{pct(now.change_pct, 1)}</b> over {plural(now.trading_days, "trading day")}, since {long(now.start)}.</p>
            <Lines name={`Price with swings of ${size}% or more`} labels={past.date} format={(v) => price(v, index)} height={320} series={[{ name: "Close", values: past.close, ink: "mute" }, { name: "Swings", values: zig, ink: "blue" }]} />
            <Sheet tall={320} caption="Every swing" head={<><th>From</th><th>To</th><th className="n">From price</th><th className="n">To price</th><th className="n">Change</th><th className="n">Trading days</th></>}>
              {d.legs.map((l) => <tr key={l.start}><th scope="row">{long(l.start)}</th><td>{l.ongoing ? `${long(l.end)}, still running` : long(l.end)}</td><td className="n">{price(l.start_price, index)}</td><td className="n">{price(l.end_price, index)}</td><td className="n"><Move value={l.change_pct} digits={1} /></td><td className="n">{l.trading_days}</td></tr>)}</Sheet></article>
        </div>
      ) : <p className="tile none">No swing that large in the last ten years.</p>)}</Await>
    </section>
  );
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function PastTab({ symbol, index }: { symbol: string; index: boolean }) {
  const of = useApi<PastData>(`/api/past?symbol=${encodeURIComponent(symbol)}`), p = of.data;
  const top = Math.max(...(p?.months.flatMap((m) => m.values.map((v) => Math.abs(v ?? 0))) ?? [1]));
  return (
    <Await of={of} tall={520}>{p && (
      <div className="stack">
        <div className="halves">
          <article className="tile t-sky"><h3>Returns by period</h3><Bars rows={p.periods.map((r) => ({ name: r.period, value: r.return_pct }))} format={(v) => pct(v, 1)} /></article>
          <article className="tile t-blue"><h3>Day by day, last 12 months</h3><p className="figure-xl">{share(p.days.pct_up_days)}</p><p>of days closed higher.</p>
            <dl className="pair"><div><dt>Average up day</dt><dd>{pct(p.days.avg_up_day)}</dd></div><div><dt>Average down day</dt><dd>{pct(p.days.avg_down_day)}</dd></div>
              <div><dt>Current run</dt><dd>{p.days.streak === 0 ? "Unchanged" : `${plural(Math.abs(p.days.streak), "day")} ${p.days.streak > 0 ? "up" : "down"}`}</dd></div></dl></article>
          <BigDays title="Biggest up days, 5 years" rows={p.gains} index={index} /><BigDays title="Biggest down days, 5 years" rows={p.losses} index={index} />
        </div>
        <Swings symbol={symbol} past={p} index={index} />
        <section className="block" aria-labelledby="falls"><div className="block-head"><h2 id="falls">Below its peak</h2><p>How far it fell from a high, and how long the way back took.</p></div>
          <div className="tile"><Lines area zero name="Percent below the previous peak" labels={p.date} format={(v) => pct(v, 0)} height={240} series={[{ name: "Below peak", values: p.below, ink: "ink" }]} />
            <Sheet caption="Deepest falls" head={<><th>Peak</th><th>Bottom</th><th>Back at peak</th><th className="n">Fall</th><th className="n">Days to bottom</th><th className="n">Days to recover</th></>}>
              {p.falls.map((f) => <tr key={f.peak}><th scope="row">{long(f.peak)}</th><td>{long(f.trough)}</td><td>{f.recovered ? long(f.recovered) : "Not yet"}</td><td className="n">{pct(f.depth_pct, 1)}</td><td className="n">{num(f.days_to_bottom)}</td><td className="n">{f.days_to_recover === null ? "–" : num(f.days_to_recover)}</td></tr>)}</Sheet></div></section>
        <section className="block" aria-labelledby="months"><div className="block-head"><h2 id="months">Month by month</h2></div>
          <div className="stack"><article className="tile"><h3>Monthly returns, %</h3>
            <div className="sheet" tabIndex={0} role="region" aria-label="Monthly returns"><table className="heat"><thead><tr><th>Year</th>{MONTHS.map((m) => <th key={m}>{m}</th>)}</tr></thead><tbody>
              {p.months.map((r) => <tr key={r.year}><th scope="row">{r.year}</th>{r.values.map((v, i) => <td key={i} className={v === null ? "" : v >= 0 ? "up" : "down"} style={{ "--k": v === null ? 0 : 0.12 + 0.7 * Math.min(1, Math.abs(v) / (top * 0.7)) } as React.CSSProperties}>{v === null ? "" : fixed(v)}</td>)}</tr>)}</tbody></table></div></article>
            <article className="tile"><h3>Average return by calendar month</h3><Columns signed name="Average return by calendar month" labels={p.season.map((r) => r.month)} values={p.season.map((r) => r.avg)} format={(v) => pct(v, 1)} notes={p.season.map((r) => `Up in ${share(r.positive)} of ${r.years ?? 0} years`)} />
              <p className="hint">Weak evidence: ten years give only about ten samples for each month.</p>
              <AsTable head={["Month", "Average", "Years up"]} rows={p.season.map((r) => [r.month, pct(r.avg, 1), `${share(r.positive)} of ${r.years ?? 0}`])} /></article></div></section>
      </div>
    )}</Await>
  );
}

const READ: Record<string, (v: Num) => string> = { crore, x1: (v) => fixed(v, 1), x2: (v) => fixed(v, 2), share1: (v) => share(v, 1), share2: (v) => share(v, 2), move1: (v) => pct(v, 1) };

function FactsTab({ s }: { s: StockData }) {
  const f = s.facts;
  if (!f) return <p className="tile none">{s.index ? "Fundamentals exist for companies, not for an index." : "Yahoo Finance has no company data for this stock."}</p>;
  return (
    <div className="stack"><div className="wide-left">
      <article className="tile"><h3>The company in numbers</h3><Sheet caption="Fundamentals" head={<><th>Measure</th><th className="n">Value</th><th>What it means</th></>}>
        {f.rows.map((r) => <tr key={r.name}><th scope="row">{r.name}</th><td className="n"><b>{READ[r.kind](r.value)}</b></td><td className="long">{r.note}</td></tr>)}</Sheet></article>
      {f.analysts && <article className="tile t-gold target"><h3>Analysts' average target</h3><p className="figure-xl">{money(f.analysts.mean)}</p><p>{pct(f.analysts.upside, 1)} from here, on {f.analysts.count ?? "an unknown number of"} opinions between {money(f.analysts.low)} and {money(f.analysts.high)}. Consensus: {f.analysts.view}.</p><p className="ruled">Targets are opinions, and are often revised after the price has moved.</p></article>}</div>
      {f.about && <article className="tile about-company"><h3>About the company</h3><p>{f.about}</p></article>}
    </div>
  );
}

function DriversTab({ symbol, name }: { symbol: string; name: string }) {
  const of = useApi<{ factors: { name: string; correlation: number; beta: number }[]; rolling: { date: string[]; value: Num[] } | null }>(`/api/drivers?symbol=${encodeURIComponent(symbol)}`), d = of.data;
  return (
    <Await of={of} wait="Comparing two years of daily moves.">{d && (
      <div className="stack">
        <article className="tile"><h3>What {name} moves with</h3><p className="lede">Two years of daily returns. +1 always moves together, −1 always the opposite way, 0 is unrelated.</p>
          <Bars most={1} rows={d.factors.map((f) => ({ name: f.name, value: f.correlation, note: `A 1% move there came with ${pct(f.beta)} here on average` }))} format={(v) => plus(v)} /></article>
        {d.rolling && <article className="tile"><h3>How tightly it has followed Nifty</h3><Lines zero name="60-day correlation with Nifty" labels={d.rolling.date} height={260} format={(v) => fixed(v, 2)} series={[{ name: "60-day correlation", values: d.rolling.value, ink: "blue" }]} /></article>}
      </div>
    )}</Await>
  );
}

const TABS = [["chart", "Chart"], ["trend", "Trend and levels"], ["past", "Past ups and downs"], ["facts", "Fundamentals"], ["drivers", "What moves it"]] as const;

export default function Stock() {
  const [symbol] = useSymbol();
  const [tab, setTab] = useParam("tab", "chart");
  const of = useApi<StockData>(`/api/stock?symbol=${encodeURIComponent(symbol)}`), s = of.busy ? null : of.data; // never one stock's name over another's numbers
  const t = s?.today;
  return (
    <>
      <PageHead title={s?.name ?? symbol.replace(/\.(NS|BO)$/, "")} tone="blue">
        {s && t && <><p className="price-l">{exact(s.price, s.index)}</p><p><Move value={s.day} /> <span>{s.open ? "Market open, prices may be delayed" : `Close of ${day(s.asOf)}`}</span></p>
          {!s.index && <p>{[`${s.exchange}: ${s.symbol}`, s.sector, s.industry].filter(Boolean).join(", ")}</p>}</>}
      </PageHead>
      <StockBand who={s} />
      <div className="page">
        <Await of={{ ...of, data: s }} tall={420} wait={`Loading ten years of ${symbol}.`}>
          {s && t && (
            <>
              <dl className="tile facts five">
                <Stat label="Low and high today" value={`${price(t.low, s.index)} – ${price(t.high, s.index)}`} note={`opened ${pct(t.gap)} from the last close`} />
                <Stat label="Against a typical day" value={times(t.vsTypical)} note={`a typical day moves ${fixed(t.typical)}%`} />
                <Stat label="Volume against 20 days" value={times(t.volume)} note={t.volume === null ? "no volume is reported for an index" : "big moves on high volume mean more"} />
                <Stat label="Place in its 52-week range" value={share(t.place52)} note={<><span className="meter"><i style={{ width: `${t.place52 ?? 0}%` }} /></span>{price(t.low52, s.index)} to {price(t.high52, s.index)}</>} />
              </dl>
              <Verdict symbol={s.id} />
              <section className="block" aria-label="Details">
                <Tabs label="Details" tabs={TABS} value={tab as (typeof TABS)[number][0]} onChange={setTab} />
                <div role="tabpanel" id="panel" aria-labelledby={`tab-${tab}`}>
                  {tab === "trend" ? <TrendTab s={s} /> : tab === "past" ? <PastTab symbol={s.id} index={s.index} /> : tab === "facts" ? <FactsTab s={s} /> : tab === "drivers" ? <DriversTab symbol={s.id} name={s.name} /> : <ChartTab symbol={s.id} who={s} />}
                </div>
              </section>
            </>
          )}
        </Await>
      </div>
    </>
  );
}
