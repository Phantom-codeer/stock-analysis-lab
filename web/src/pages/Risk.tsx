import { useEffect, useState } from "react";
import { useApi, usePost, type Who } from "../api";
import { exact, fixed, money, num, pct, share } from "../format";
import { useSymbol } from "../router";
import { Await, NumberField, PageHead, Pick, Segs, Sheet, Stat, StockBand, WhoLine } from "../ui";

type Rates = Record<string, number>;
type Setup = Who & { stops: { name: string; price: number; distance: number; note: string }[]; rates: Record<string, Rates> };
type Num = number | null;
type Plan = {
  qty: number; limitedBy: string; needed: number; share: number; loss: number; lossShare: number; target: number; targetMove: number; gain: number;
  odds: { target: number; stop: number; neither: number; wins: number; needed: number; expected: number; kelly: number }; charges: { name: string; amount: number }[];
  stock: null | { cagr: number; volatility: number; sharpe: Num; sortino: Num; max_drawdown: number; var95: number; cvar95: number; beta?: Num; correlation?: Num; varMoney: number };
};

const HOLD = [[10, "2 weeks"], [21, "1 month"], [63, "3 months"], [126, "6 months"]] as const;
const RATE_NAMES: Record<string, string> = { brokerage_pct: "Brokerage, %", brokerage_cap: "Brokerage cap, ₹", stt_buy: "STT on buying, %", stt_sell: "STT on selling, %", exchange: "Exchange charges, %", stamp_buy: "Stamp duty, %", sebi: "SEBI fee, %", gst: "GST on fees, %" };

export default function Risk() {
  const [symbol] = useSymbol();
  const of = useApi<Setup>(`/api/trade?symbol=${encodeURIComponent(symbol)}`), s = of.busy ? null : of.data;
  return (
    <>
      <PageHead title="Risk and position size" tone="gold"><p>Decide how much you can lose on one trade. Put the stop where the idea is proved wrong, and the gap between the two sets the quantity.</p></PageHead>
      <StockBand who={of.data} />
      <div className="page">{s ? <Planner key={s.id} s={s} /> : <Await of={{ ...of, data: null }} tall={520}>{null}</Await>}</div>
    </>
  );
}

function Planner({ s }: { s: Setup }) {
  const close = Math.round(s.price * 100) / 100;
  const [capital, setCapital] = useState(500_000), [risk, setRisk] = useState(1), [entry, setEntry] = useState(close), [reward, setReward] = useState(2), [lot, setLot] = useState(1);
  const [method, setMethod] = useState(s.stops.length > 1 ? "1" : s.stops.length ? "0" : "own"), [ownStop, setOwnStop] = useState(Math.round(close * 95) / 100);
  const [days, setDays] = useState(21), [drift, setDrift] = useState<"zero" | "historical">("zero"), [riskFree, setRiskFree] = useState(6.5);
  const [segment, setSegment] = useState("Equity delivery"), [rates, setRates] = useState(s.rates);
  const picked = method === "own" ? null : s.stops[Number(method)], stop = picked?.price ?? ownStop;
  const of = usePost<Plan>("/api/trade/plan", { symbol: s.id, capital, risk, entry, stop, reward, lot, days, drift, segment, rates: rates[segment], riskFree });
  const [p, setP] = useState<Plan | null>(null);
  useEffect(() => { if (of.data) setP(of.data); }, [of.data]);
  const hold = HOLD.find(([v]) => v === days)![1];
  return (
    <>
      <WhoLine who={s} />
      <section className="planner" aria-label="Plan a trade">
        <form className="tile t-ink" onSubmit={(e) => e.preventDefault()}>
          <h3>Your trade</h3>
          <NumberField label="Trading capital" unit="₹" value={capital} onChange={setCapital} min={1000} max={1e10} hint={money(capital)} />
          <NumberField label="Most you would lose, of capital" unit="%" value={risk} onChange={setRisk} min={0.1} max={10} hint={`${money((capital * risk) / 100)}. Most traders use 0.5 to 2%`} />
          <NumberField label="Buying price" unit="₹" value={entry} onChange={setEntry} min={0.01} max={1e7} />
          <Pick label="Stop-loss" value={method} onChange={setMethod} options={[...s.stops.map((x, i) => [String(i), x.name] as const), ["own", "My own price"]]} hint={picked ? `${exact(stop)}, ${pct((stop / entry - 1) * 100, 1)} from your entry. ${picked.note[0].toUpperCase()}${picked.note.slice(1)}` : undefined} />
          {!picked && <NumberField label="Stop price" unit="₹" value={ownStop} onChange={setOwnStop} min={0.01} max={1e7} hint={`${pct((stop / entry - 1) * 100, 1)} from your entry`} />}
          <NumberField label="Target, as a multiple of the risk" unit="×" value={reward} onChange={setReward} min={0.5} max={10} step={0.5} hint={`${exact(entry + reward * (entry - stop))}, ${fixed(reward, 1)} times as far as the stop`} />
          <NumberField label="Lot size" value={lot} onChange={setLot} min={1} max={100000} step={1} hint="1 for shares, the contract size for futures" />
        </form>
        <div className="answer" aria-live="polite" aria-busy={of.busy}>
          {of.error && <p className="tile oops" role="alert">{of.error}</p>}
          {p && !of.error && (
            <>
              <article className="tile t-blue buy"><h3>Buy</h3><p className="figure-xxl">{num(p.qty)}</p><p>{p.qty === 1 ? "share" : "shares"}, limited by your {p.limitedBy}.</p></article>
              <dl className="tile facts two"><Stat label="Money needed" value={money(p.needed)} note={`${share(p.share, 1)} of capital`} /><Stat label="Lost if stopped out" value={money(-p.loss)} note={`${share(p.lossShare, 2)} of capital`} />
                <Stat label="Target price" value={exact(p.target)} note={pct(p.targetMove, 1)} /><Stat label="Gained at the target" value={money(p.gain)} note="before charges" /></dl>
              <p className="tile t-gold rule">Ten losses in a row at 1% risk cost about 10% of capital. At 10% risk they cost about two-thirds of it.</p>
            </>
          )}
        </div>
      </section>
      <section className="block" aria-labelledby="odds">
        <div className="block-head"><h2 id="odds">Do the odds justify it?</h2></div>
        <div className="controls bare"><Segs label="Give the trade up to" options={HOLD} value={days} onChange={setDays} /><Segs label="Assume the trend is" options={[["zero", "Flat"], ["historical", "Like the last 5 years"]] as const} value={drift} onChange={setDrift} /></div>
        {p && !of.error && (
          <div className="stack">
            <article className="tile"><h3>Within {hold}, from 10,000 simulated paths</h3>
              <div className="race" role="img" aria-label={`Target first ${Math.round(p.odds.target)}%, neither ${Math.round(p.odds.neither)}%, stop first ${Math.round(p.odds.stop)}%`}>
                <span className="r-target" style={{ flexGrow: p.odds.target }}>{Math.round(p.odds.target)}%</span><span className="r-none" style={{ flexGrow: p.odds.neither }}>{Math.round(p.odds.neither)}%</span><span className="r-stop" style={{ flexGrow: p.odds.stop }}>{Math.round(p.odds.stop)}%</span></div>
              <ul className="race-key"><li className="r-target">Target first</li><li className="r-none">Neither</li><li className="r-stop">Stop first</li></ul></article>
            <dl className="tile t-sky facts"><Stat label="Wins needed to break even" value={share(p.odds.needed)} note={`the simulation wins ${share(p.odds.wins)} of decided trades`} />
              <Stat label="Average result a trade" value={money(p.odds.expected)} note="after charges, if these odds hold" /><Stat label="Kelly fraction" value={share(p.odds.kelly, 1)} note="of capital at risk: a ceiling. Professionals use half of it or less" /></dl>
            <p className="hint">With a flat trend most trades lose a little on average after costs. The edge has to come from your analysis, not from the reward-to-risk ratio.</p>
          </div>
        )}
      </section>
      <section className="block" aria-labelledby="costs">
        <div className="block-head"><h2 id="costs">What the trade costs</h2><p>Brokerage, taxes and fees for buying at your entry and selling at the target.</p></div>
        <div className="halves">
          <article className="tile"><Pick label="Kind of trade" value={segment} onChange={setSegment} options={Object.keys(s.rates).map((k) => [k, k] as const)} />
            {p && <Sheet caption="Charges" head={<><th>Charge</th><th className="n">Amount</th></>}>{p.charges.map((c) => <tr key={c.name} className={c.name === "Total" ? "total" : ""}><th scope="row">{c.name}</th><td className="n">{exact(c.amount)}</td></tr>)}</Sheet>}</article>
          <article className="tile t-sky"><h3>Rates used</h3><div className="rates">{Object.entries(rates[segment]).map(([k, v]) => <NumberField key={segment + k} label={RATE_NAMES[k] ?? k} value={v} min={0} max={1000} onChange={(x) => setRates((r) => ({ ...r, [segment]: { ...r[segment], [k]: x } }))} />)}</div>
            <p className="hint">Approximate, and changed by budgets and exchange circulars. Check your broker's calculator.</p></article>
        </div>
      </section>
      <section className="block" aria-labelledby="stock-risk">
        <div className="block-head"><h2 id="stock-risk">How risky has it been?</h2><NumberField label="Risk-free rate, a year" unit="%" value={riskFree} onChange={setRiskFree} min={0} max={15} step={0.25} hint="Roughly what a treasury bill pays" /></div>
        {p?.stock && (
          <dl className="tile facts four">
            <Stat label="Volatility" value={`${share(p.stock.volatility)} a year`} note="Nifty is usually 13 to 18%" /><Stat label="Worst fall from a peak" value={share(p.stock.max_drawdown)} note="in the last 5 years" />
            <Stat label="A bad day, 1 in 20" value={`${share(p.stock.var95, 1)} or worse`} note={`about ${money(-p.stock.varMoney)} on this position`} /><Stat label="Average of those bad days" value={share(-p.stock.cvar95, 1)} note="expected shortfall" />
            <Stat label="Growth a year" value={pct(p.stock.cagr, 1)} /><Stat label="Sharpe ratio" value={fixed(p.stock.sharpe, 2)} note="return for each unit of risk. Above 1 is very good" />
            <Stat label="Sortino ratio" value={fixed(p.stock.sortino, 2)} note="the same, counting only falls" /><Stat label="Beta to Nifty" value={fixed(p.stock.beta ?? null, 2)} note={p.stock.correlation != null ? `correlation ${fixed(p.stock.correlation, 2)}` : "this is Nifty itself"} />
          </dl>
        )}
      </section>
    </>
  );
}
