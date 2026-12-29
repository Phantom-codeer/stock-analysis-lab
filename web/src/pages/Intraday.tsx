import { useState } from "react";
import { useApi, type Who } from "../api";
import { day, exact, num, pct, price, share, signed, times } from "../format";
import { PriceChart, type PriceData } from "../plots";
import { Link, useSymbol } from "../router";
import { Await, Meter, Mood, PageHead, Segs, Sheet, Stat, StockBand } from "../ui";

type Num = number | null;
type Session = Who & {
  live: boolean; minutesLeft: number; sessionDay: string; lastBar: string; spot: number; dayMove: number; vwap: Num; vwapGap: Num; orb: { minutes: number; high: Num; low: Num };
  relativeVolume: Num; move: number; movePct: number; bias: { score: number; label: string; notes: string[] };
  bars: PriceData & Record<"vwap" | "ema9" | "ema21", Num[]>; marks: { name: string; price: number }[];
  levels: { group: string; name: string; price: number; distance: number; touch: number }[]; cprWidth: number;
};

export default function Intraday() {
  const [symbol] = useSymbol();
  const [interval, setInterval] = useState<"1m" | "5m" | "15m">("5m"), [opening, setOpening] = useState<15 | 30>(15), [sessions, setSessions] = useState<1 | 2 | 3>(1);
  const of = useApi<Session>(`/api/intraday?symbol=${encodeURIComponent(symbol)}&interval=${interval}&opening=${opening}&sessions=${sessions}`), s = of.data;
  return (
    <div className="night">
      <PageHead title="Intraday" tone="ink">
        {s && <><p>{s.live ? `The market is open, with ${num(s.minutesLeft)} minutes to the 15:30 close. The last candle is ${s.lastBar}.` : `The market is closed. This is the session of ${day(s.sessionDay, { weekday: "long", day: "numeric", month: "long" })}, and the levels are for the next one.`}</p>
          <p className="price-l">{exact(s.spot, s.index)}</p><p>{pct(s.dayMove)} {s.live ? "today" : "on the day"}</p></>}
      </PageHead>
      <StockBand who={s} />
      <div className="page">
        <div className="controls bare"><Segs label="Candles" options={[["1m", "1 minute"], ["5m", "5 minutes"], ["15m", "15 minutes"]] as const} value={interval} onChange={setInterval} />
          <Segs label="Opening range" options={[[15, "First 15 minutes"], [30, "First 30 minutes"]] as const} value={opening} onChange={setOpening} /><Segs label="Sessions" options={[[1, "1"], [2, "2"], [3, "3"]] as const} value={sessions} onChange={setSessions} /></div>
        <Await of={of} tall={560}>
          {s && (
            <div className="stack">
              <dl className="tile t-line facts">
                <Stat label="VWAP" value={exact(s.vwap, s.index)} note={s.vwap === null ? "no volume is reported for an index" : `price is ${pct(s.vwapGap)} from it`} />
                <Stat label={`First ${s.orb.minutes} minutes`} value={s.orb.high === null ? "–" : `${price(s.orb.low, s.index)} – ${price(s.orb.high, s.index)}`} note="a break often sets the day's direction" />
                <Stat label="Volume so far" value={times(s.relativeVolume)} note="against the last 5 sessions by this time" /><Stat label={s.live ? "Move still expected today" : "A typical full day"} value={`± ${exact(s.move, s.index)}`} note={`± ${share(s.movePct, 2)}, two days in three`} />
              </dl>
              <div className="wide-right">
                <article className="tile t-gold"><h3>Bias so far</h3><p className="figure-xl">{signed(s.bias.score)}</p><p><Mood text={s.bias.label} /> on a scale of ±5</p>
                  <ul className="notes">{s.bias.notes.map((n) => <li key={n}>{n[0].toUpperCase() + n.slice(1)}</li>)}</ul><p className="ruled">A vote of five common signals. It describes the session so far and does not predict the close.</p></article>
                <article className="tile t-line"><PriceChart data={s.bars} index={s.index} name={`${s.name}, ${interval} candles`} height={440} show={["volume", "rsi"]}
                  overlays={[...(s.vwap === null ? [] : [{ name: "VWAP", values: s.bars.vwap, ink: "gold" as const }]), { name: "9 EMA", values: s.bars.ema9, ink: "ink" as const }, { name: "21 EMA", values: s.bars.ema21, ink: "mute" as const }]}
                  levels={[...s.marks.map((m) => ({ price: m.price, name: m.name })), ...(s.orb.high === null ? [] : [{ price: s.orb.high, name: "Opening high" }, { price: s.orb.low!, name: "Opening low" }])]} /></article>
              </div>
              <section className="block" aria-labelledby="levels"><div className="block-head"><h2 id="levels">Levels to watch</h2><p>With the chance of touching each one {s.live ? "before today's close" : "in the next session"}.</p></div>
                <div className="tile t-line"><Sheet caption="Levels to watch" head={<><th>Level</th><th className="n">Price</th><th className="n">From here</th><th colSpan={2}>Chance to touch</th></>}>
                  {s.levels.flatMap((l, i) => {
                    const here = l.price < s.spot && (i === 0 || s.levels[i - 1].price >= s.spot);
                    return [...(here ? [<tr key="here" className="here"><th scope="row">Price now</th><td className="n">{exact(s.spot, s.index)}</td><td /><td colSpan={2} /></tr>] : []),
                      <tr key={l.group + l.name}><th scope="row">{l.group} {l.name}</th><td className="n">{exact(l.price, s.index)}</td><td className="n">{pct(l.distance)}</td><td className="bar-cell"><Meter value={l.touch} /></td><td className="n"><b>{share(l.touch)}</b></td></tr>];
                  })}</Sheet></div>
                <p className="hint">The central range is {share(s.cprWidth, 2)} wide. A narrow one, under about 0.25%, often comes before a trending day, and a wide one before a sideways day. Touch chances treat the rest of the session as a random walk, so news can change them in minutes.</p></section>
              <p className="tile t-gold rule">Intraday trading has the highest costs and the lowest odds of any style. SEBI's studies found that most intraday and F&O traders lose money. Use a stop, and <Link href={`/risk?s=${encodeURIComponent(s.id)}`}>size the position first</Link>.</p>
            </div>
          )}
        </Await>
      </div>
    </div>
  );
}
