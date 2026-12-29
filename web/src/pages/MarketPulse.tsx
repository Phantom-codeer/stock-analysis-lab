import { useState } from "react";
import { useApi, type Quote, type Trend } from "../api";
import { Move, Spark } from "../charts";
import { day, fixed, num2, pct, plus, price, share, signed } from "../format";
import { PriceChart, type PriceData } from "../plots";
import { Link } from "../router";
import { Await, Bars, Mood, PageHead, Segs, Sheet } from "../ui";
import { Headlines, ToneMark, type Scope } from "./headlines";

type Mover = Quote & { sector: string; month: number | null };
type Pulse = {
  asOf: string; marketOpen: boolean; indices: { name: string; symbol: string; last: number; change: number | null; day: number | null; spark: number[] }[];
  trend: Trend; breadth: { up: number; down: number; above50: number; above200: number }; vix: { last: number; regime: string; dailyMove: number };
  periods: string[]; sectors: { name: string; trend: string | null; change: (number | null)[] }[]; gainers: Mover[]; losers: Mover[];
  world: { name: string; last: number; day: number | null; week: number | null; month: number | null; asOf: string; spark: number[] }[];
  nifty: PriceData & { sma50: (number | null)[]; sma200: (number | null)[]; rsi: (number | null)[] };
};

function Movers({ title, rows }: { title: string; rows: Mover[] }) {
  return (
    <article className="tile">
      <h3>{title}</h3>
      <Sheet caption={title} head={<><th>Stock</th><th className="n">Price</th><th className="n">Today</th><th className="n">1 month</th></>}>
        {rows.map((r) => (
          <tr key={r.symbol}><th scope="row"><Link href={`/stock?s=${encodeURIComponent(r.symbol)}`}>{r.name}</Link><small>{r.sector}</small></th>
            <td className="n">{price(r.price)}</td><td className="n"><Move value={r.day} /></td><td className="n">{pct(r.month, 1)}</td></tr>
        ))}
      </Sheet>
    </article>
  );
}

export default function MarketPulse() {
  const of = useApi<Pulse>("/api/market"), news = useApi<Scope>("/api/headlines/market");
  const [period, setPeriod] = useState(0);
  const m = of.data;
  const sectors = m ? [...m.sectors].filter((s) => s.change[period] !== null).sort((a, b) => b.change[period]! - a.change[period]!) : [];
  return (
    <>
      <PageHead title="Market pulse" tone="cream">
        <p>{m ? (m.marketOpen ? "The market is open. Prices can lag by a few minutes." : `Closing prices of ${day(m.asOf, { weekday: "long", day: "numeric", month: "long" })}.`) : "Indices, breadth, sectors and global cues in one place."}</p>
      </PageHead>
      <div className="page">
        <Await of={of} tall={560} wait="Reading indices, sectors and 54 large caps.">
          {m && (
            <>
              <section className="top" aria-label="Indices and mood">
                {m.indices.map((i) => (
                  <article className="tile index" key={i.symbol}><h3>{i.name}</h3><p className="figure-l">{num2(i.last)}</p>
                    <p><Move value={i.day} /> <span className="soft">{i.change !== null && `${i.change > 0 ? "+" : "−"}${num2(Math.abs(i.change))}`}</span></p><Spark values={i.spark} /></article>
                ))}
                <article className="tile t-blue w4"><h3>Nifty trend</h3><p className="figure-l">{signed(m.trend.score)}</p><p><Mood text={m.trend.label} /></p>
                  <p>On the same side of its 50-day average for {m.trend.age} trading days.</p></article>
                <article className="tile w4"><h3>Breadth</h3><p className="figure-l">{m.breadth.up} up, {m.breadth.down} down</p>
                  <dl className="pair"><div><dt>Above their 50-day average</dt><dd>{share(m.breadth.above50)}</dd></div><div><dt>Above their 200-day average</dt><dd>{share(m.breadth.above200)}</dd></div></dl></article>
                <article className="tile t-gold w2"><h3>Fear gauge</h3><p className="figure-l">{fixed(m.vix.last)}</p><p>India VIX, {m.vix.regime}. Nifty usually moves about {m.vix.dailyMove.toFixed(2)}% a day at this level.</p></article>
                <article className="tile t-sky w2"><h3>News mood</h3>{news.data ? <><p className="figure-l">{plus(news.data.score)}</p>
                  <p><ToneMark tone={news.data.label} /> {news.data.n} headlines, {news.data.positive} positive and {news.data.negative} negative.</p></> : <p>{news.error || "Reading the headlines."}</p>}</article>
              </section>

              <section className="block" aria-labelledby="sectors">
                <div className="block-head"><h2 id="sectors">Sectors</h2>
                  <Segs quiet label="Period" options={m.periods.map((p, i) => [i, p] as const)} value={period} onChange={setPeriod} /></div>
                <div className="tile t-sky sectors"><Bars rows={sectors.map((s) => ({ key: s.name, name: s.name, value: s.change[period], note: s.trend }))} format={(v) => pct(v)} /></div>
                <p className="hint">Money moving into a sector often shows first as that sector's index trending while Nifty is flat.</p>
              </section>

              <section className="block" aria-labelledby="movers"><div className="block-head"><h2 id="movers">Large-cap movers</h2></div>
                <div className="halves"><Movers title="Top gainers" rows={m.gainers} /><Movers title="Top losers" rows={m.losers} /></div></section>

              <section className="block" aria-labelledby="nifty"><div className="block-head"><h2 id="nifty">Nifty 50, six months</h2></div>
                <div className="tile"><PriceChart name="Nifty 50" index data={m.nifty} show={["rsi"]} overlays={[{ name: "50-day average", values: m.nifty.sma50, ink: "blue" }, { name: "200-day average", values: m.nifty.sma200, ink: "gold" }]} /></div></section>

              <section className="block" aria-labelledby="world"><div className="block-head"><h2 id="world">Global cues</h2>
                <p>Indian markets often react to the US session overnight, Asia in the morning, crude oil, the rupee and US bond yields.</p></div>
                <div className="tile"><Sheet caption="Global cues" head={<><th>Market</th><th className="wide">30 days</th><th className="n">Last</th><th className="n">1 day</th><th className="n">1 week</th><th className="n">1 month</th><th className="n">As of</th></>}>
                  {m.world.map((w) => <tr key={w.name}><th scope="row">{w.name}</th><td className="wide"><Spark values={w.spark} /></td><td className="n">{num2(w.last)}</td><td className="n"><Move value={w.day} /></td><td className="n">{pct(w.week)}</td><td className="n">{pct(w.month)}</td><td className="n">{day(w.asOf, { day: "numeric", month: "short" })}</td></tr>)}
                </Sheet></div></section>
            </>
          )}
        </Await>
        <section className="block" aria-labelledby="heads"><div className="block-head"><h2 id="heads">Market headlines</h2><Link className="pill small t-solid" href="/news">All the news</Link></div>
          <Await of={news}>{news.data && <Headlines rows={news.data.rows.slice(0, 15)} />}</Await></section>
      </div>
    </>
  );
}
