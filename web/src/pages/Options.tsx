import { useState, type ChangeEvent } from "react";
import { post, useApi, usePost, type Who } from "../api";
import { exact, fixed, long, money, num, pct, price, share } from "../format";
import { AsTable, ByStrike, Lines, Payoff } from "../plots";
import { useParam, useSymbol } from "../router";
import { Await, Meter, NumberField, PageHead, Pick, Segs, Sheet, Stat, StockBand, Tabs } from "../ui";

type Num = number | null;
type Leg = { type: "Call" | "Put" | "Future"; action: "Buy" | "Sell"; strike: number; premium: number; lots: number };
type Setup = Who & { expiry: string; days: number; iv: number; rate: number; lot: number; step: number; move: number; realised: number; rich: string; presets: { name: string; legs: Leg[] }[] };
type Result = {
  spot: number; low: number; high: number; price: number[]; atExpiry: number[]; today: number[]; breakevens: number[]; chance: number; expected: number; premium: number;
  maxProfit: number | string; maxLoss: number | string; greeks: { delta: number; gamma: number; theta: number; vega: number };
};
type Theory = { spot: number; rows: Record<"strike" | "call_price" | "call_delta" | "call_prob_itm" | "put_price" | "put_delta" | "put_prob_itm" | "gamma" | "theta_call" | "theta_put" | "vega", number>[] };
type Chain = {
  spot: number; pcr: Num; pcrVolume: Num; reading: string; maxPain: number; painMove: number; callWall: number; putWall: number; atmIv: Num; columns: string[];
  near: Record<string, Num>[]; rows: Record<string, Num>[];
};
type Contract = { query: string; symbol: string; expiry: string; iv: number; rate: number; lot: number };

const limit = (v: number | string) => (typeof v === "string" ? v : money(v));

function Builder({ s, c }: { s: Setup; c: Contract }) {
  const [preset, setPreset] = useState("Iron Condor");
  const [own, setOwn] = useState<Leg[] | null>(null);
  // Until a leg is changed by hand the strategy follows the model prices; after that it is the visitor's.
  const legs = own ?? s.presets.find((p) => p.name === preset)!.legs;
  const change = (at: number, part: Partial<Leg>) => setOwn(legs.map((l, i) => (i === at ? { ...l, ...part } : l)));
  const add = () => setOwn([...legs, { type: "Call", action: "Buy", strike: Math.round(s.price / s.step) * s.step, premium: 0, lots: 1 }]);
  const of = usePost<Result>("/api/options/payoff", legs.length ? { symbol: c.symbol, expiry: c.expiry, iv: c.iv, rate: c.rate, lot: c.lot, legs } : null), r = of.data;
  return (
    <div className="stack">
      <div className="tile">
        <div className="legs-head"><Pick label="Start from" value={preset} onChange={(v) => { setPreset(v); setOwn(null); }} options={s.presets.map((p) => [p.name, p.name] as const)} />
          <p>Premiums start at Black-Scholes prices for your volatility. Type in your broker's live prices for real numbers. For a future, the strike is the entry price.</p></div>
        <ul className="legs">{legs.map((l, i) => (
          <li key={i}>
            <Pick label="Buy or sell" value={l.action} options={[["Buy", "Buy"], ["Sell", "Sell"]]} onChange={(v) => change(i, { action: v as Leg["action"] })} />
            <Pick label="Type" value={l.type} options={[["Call", "Call"], ["Put", "Put"], ["Future", "Future"]]} onChange={(v) => change(i, { type: v as Leg["type"], ...(v === "Future" ? { premium: 0 } : {}) })} />
            <NumberField label="Strike" value={l.strike} min={0.01} max={9e7} onChange={(v) => change(i, { strike: v })} />
            <NumberField label="Premium" unit="₹" value={l.premium} min={0} max={9e7} onChange={(v) => change(i, { premium: v })} />
            <NumberField label="Lots" value={l.lots} min={1} max={10000} step={1} onChange={(v) => change(i, { lots: Math.round(v) })} />
            <button type="button" className="remove" onClick={() => setOwn(legs.filter((_, k) => k !== i))} aria-label={`Remove leg ${i + 1}, ${l.action.toLowerCase()} ${l.type.toLowerCase()} ${num(l.strike)}`}>Remove</button>
          </li>
        ))}</ul>
        <div className="row">{legs.length < 12 && <button type="button" className="pill small t-solid" onClick={add}>Add a leg</button>}
          {own && <button type="button" className="pill small t-soft" onClick={() => setOwn(null)}>Back to {preset}</button>}</div>
      </div>
      {!legs.length ? <p className="tile none">Add at least one leg to see the payoff.</p> : (
        <Await of={of} tall={420}>{r && (
          <div className="stack">
            <dl className="tile t-blue facts">
              <Stat label="Chance of profit" value={share(r.chance)} note="at expiry, if it moves as the volatility implies" />
              <Stat label={r.premium > 0 ? "You receive" : "You pay"} value={money(Math.abs(r.premium))} note="net premium" />
              <Stat label="Most you can make" value={limit(r.maxProfit)} /><Stat label="Most you can lose" value={limit(r.maxLoss)} />
            </dl>
            <article className="tile"><h3>Profit and loss</h3><Payoff {...r} />
              <AsTable head={[`${s.name} at`, "At expiry", "Today"]} rows={r.price.flatMap((p, i) => (i % 8 ? [] : [[num(p), money(r.atExpiry[i]), money(r.today[i])]]))} /></article>
            <dl className="tile t-sky facts">
              <Stat label="Breaks even at" value={r.breakevens.length ? r.breakevens.map((b) => num(b)).join(" and ") : "No level"} />
              <Stat label="Delta" value={fixed(r.greeks.delta)} note="₹ gained for each ₹1 rise" /><Stat label="Theta" value={`${money(r.greeks.theta)} a day`} note="gained or lost as time passes" />
              <Stat label="Vega" value={money(r.greeks.vega)} note="for each point volatility rises" />
            </dl>
            <p className="hint">Average result under the same model: {money(r.expected)}. It sits near zero, before costs, whenever premiums equal model prices, because option prices already reflect the odds. Selling options also needs margin, often ₹1 lakh or more a lot for index options, which is not shown here.</p>
          </div>
        )}</Await>
      )}
    </div>
  );
}

const NAMES: Record<string, string> = { callOi: "Call OI", putOi: "Put OI", callChange: "Call OI change", putChange: "Put OI change", callIv: "Call IV", putIv: "Put IV", callPrice: "Call price", putPrice: "Put price", callVolume: "Call volume", putVolume: "Put volume" };

function Upload({ symbol }: { symbol: string }) {
  const [state, setState] = useState<{ name?: string; busy?: boolean; error?: string; chain?: Chain }>({});
  const read = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (file.size > 2_000_000) { setState({ name: file.name, error: "That file is larger than 2 MB, so it is not an option chain." }); return; }
    setState({ name: file.name, busy: true });
    try { setState({ name: file.name, chain: await post<Chain>(`/api/options/chain?symbol=${encodeURIComponent(symbol)}`, await file.text()) }); }
    catch (err) { setState({ name: file.name, error: (err as Error).message }); }
  };
  const c = state.chain, has = (...k: string[]) => k.every((x) => c?.columns.includes(x));
  return (
    <div className="stack">
      <div className="tile t-sky upload">
        <div><h3>Read a real option chain</h3><p>On nseindia.com open Market Data, then Option Chain, pick the symbol and expiry, and choose Download (.csv). A simple CSV with the columns strike, call_oi, put_oi, call_ltp, put_ltp, call_iv and put_iv also works.</p></div>
        <label className="pill t-solid">Choose a CSV<input className="sr" type="file" accept=".csv,text/csv" onChange={read} /></label>
        <p role="status">{state.busy ? `Reading ${state.name}.` : state.error ? state.error : state.name ? `Showing ${state.name}. The file is read once and not kept.` : ""}</p>
      </div>
      {c && (
        <>
          <dl className="tile facts">
            <Stat label="Put-call ratio" value={fixed(c.pcr, 2)} note={`${c.reading[0].toUpperCase()}${c.reading.slice(1)}${c.pcrVolume !== null ? `. By volume ${fixed(c.pcrVolume, 2)}` : ""}`} />
            <Stat label="Max pain" value={num(c.maxPain)} note={`${pct(c.painMove, 1)} from spot. Option buyers as a group collect least here`} />
            <Stat label="Call wall" value={num(c.callWall)} note="most call OI, often resistance" /><Stat label="Put wall" value={num(c.putWall)} note="most put OI, often support" />
            <Stat label="Volatility at the money" value={share(c.atmIv, 1)} />
          </dl>
          {c.near.length > 0 && <>
            {has("callOi", "putOi") && <article className="tile"><h3>Open interest by strike</h3><ByStrike rows={c.near} call="callOi" put="putOi" spot={c.spot} name="Open interest by strike" /></article>}
            {has("callChange", "putChange") && <article className="tile"><h3>Change in open interest</h3><ByStrike rows={c.near} call="callChange" put="putChange" spot={c.spot} name="Change in open interest by strike" />
              <p className="hint">New calls written above spot mean sellers expect a ceiling. New puts written below it mean they expect support.</p></article>}
            {has("callIv", "putIv") && <article className="tile"><h3>Volatility smile</h3><Lines name="Implied volatility by strike" xName="Strike" labels={c.near.map((r) => num(r.strike!))} read={(l) => `Strike ${l}`} format={(v) => share(v, 1)}
              series={[{ name: "Call IV", values: c.near.map((r) => r.callIv || null), ink: "gold" }, { name: "Put IV", values: c.near.map((r) => r.putIv || null), ink: "blue" }]} /></article>}
          </>}
          <article className="tile"><h3>The whole chain</h3><Sheet tall={420} caption="Option chain" head={<><th>Strike</th>{c.columns.map((k) => <th key={k} className="n">{NAMES[k]}</th>)}</>}>
            {c.rows.map((r) => <tr key={r.strike}><th scope="row">{num(r.strike!)}</th>{c.columns.map((k) => <td key={k} className="n">{r[k] === null ? "–" : /Iv|Price/.test(k) ? fixed(r[k], 2) : num(r[k]!)}</td>)}</tr>)}</Sheet></article>
          <p className="hint">Walls often hold into expiry, but they shift as positions change during the day.</p>
        </>
      )}
    </div>
  );
}

function Greeks({ c }: { c: Contract }) {
  const [strikes, setStrikes] = useState(8);
  const of = useApi<Theory>(`/api/options/theory?${c.query}&strikes=${strikes}`), t = of.data;
  const middle = t?.rows.reduce((a, b) => (Math.abs(b.strike - t.spot) < Math.abs(a.strike - t.spot) ? b : a)).strike;
  return (
    <div className="tile">
      <div className="controls"><NumberField label="Strikes on each side" value={strikes} onChange={(v) => setStrikes(Math.round(v))} min={4} max={20} step={1} /></div>
      <Await of={of} tall={480}>{t && <Sheet caption="Model prices and Greeks by strike" head={<><th>Strike</th><th className="n">Call price</th><th className="n">Call delta</th><th colSpan={2}>Call ends in the money</th><th className="n">Put price</th><th className="n">Put delta</th><th colSpan={2}>Put ends in the money</th><th className="n">Gamma</th><th className="n">Call theta</th><th className="n">Put theta</th><th className="n">Vega</th></>}>
        {t.rows.map((r) => <tr key={r.strike} className={r.strike === middle ? "here" : ""}><th scope="row">{num(r.strike)}</th><td className="n">{fixed(r.call_price, 2)}</td><td className="n">{fixed(r.call_delta, 2)}</td><td className="bar-cell"><Meter value={r.call_prob_itm} /></td><td className="n">{share(r.call_prob_itm)}</td>
          <td className="n">{fixed(r.put_price, 2)}</td><td className="n">{fixed(r.put_delta, 2)}</td><td className="bar-cell"><Meter value={r.put_prob_itm} /></td><td className="n">{share(r.put_prob_itm)}</td><td className="n">{r.gamma.toFixed(5)}</td><td className="n">{fixed(r.theta_call, 2)}</td><td className="n">{fixed(r.theta_put, 2)}</td><td className="n">{fixed(r.vega, 2)}</td></tr>)}
      </Sheet>}</Await>
      <p className="hint">Delta is how far the premium moves for each ₹1 in the underlying, and roughly the chance of ending in the money. Theta is the premium lost each day. Vega is the change for each point of volatility.</p>
    </div>
  );
}

function Implied({ s, c }: { s: Setup; c: Contract }) {
  const [kind, setKind] = useState<"Call" | "Put">("Call"), [strike, setStrike] = useState(Math.round(s.price / s.step) * s.step), [own, setOwn] = useState<number | null>(null);
  const model = useApi<Theory>(`/api/options/theory?${c.query}&strikes=20`).data?.rows.find((r) => r.strike === strike);
  const premium = own ?? (model ? Math.round((kind === "Call" ? model.call_price : model.put_price) * 100) / 100 : s.presets[kind === "Call" ? 0 : 1].legs[0].premium);
  const of = useApi<{ iv: number; itm: number; delta: number; gamma: number; theta: number; vega: number }>(`/api/options/implied?symbol=${encodeURIComponent(c.symbol)}&expiry=${c.expiry}&rate=${c.rate}&kind=${kind}&strike=${strike}&premium=${premium}`), r = of.data;
  return (
    <div className="stack">
      <div className="tile controls"><Segs label="Option" options={[["Call", "Call"], ["Put", "Put"]] as const} value={kind} onChange={(v) => { setKind(v); setOwn(null); }} />
        <NumberField label="Strike" value={strike} onChange={(v) => { setStrike(v); setOwn(null); }} min={0.01} max={1e7} step={s.step} /><NumberField label="Premium in the market" unit="₹" value={premium} onChange={setOwn} min={0} max={1e6} step={0.05} hint={own === null ? "Starts at the model price" : undefined} /></div>
      <Await of={of} tall={120}>{r && <dl className="tile t-gold facts"><Stat label="Implied volatility" value={share(r.iv, 1)} /><Stat label="Delta" value={fixed(r.delta, 3)} /><Stat label="Theta, a day" value={fixed(r.theta, 2)} /><Stat label="Vega" value={fixed(r.vega, 2)} /><Stat label="Chance to end in the money" value={share(r.itm)} /></dl>}</Await>
    </div>
  );
}

const TABS = [["build", "Strategy builder"], ["chain", "Real option chain"], ["greeks", "Prices and Greeks"], ["implied", "Implied volatility"]] as const;
/** The first day that can still expire: today in India, or tomorrow once trading has closed at 15:30. */
const earliest = () => new Date(Date.now() + 8.5 * 3_600_000).toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });

function Desk({ symbol }: { symbol: string }) {
  const [tab, setTab] = useParam("tab", "build");
  const [expiry, setExpiry] = useState(""), [iv, setIv] = useState<number | null>(null), [rate, setRate] = useState(6.5), [ownLot, setLot] = useState<number | null>(null);
  const of = useApi<Setup>(`/api/options?symbol=${encodeURIComponent(symbol)}${expiry && `&expiry=${expiry}`}${iv === null ? "" : `&iv=${iv}`}&rate=${rate}`), s = of.data;
  const lot = ownLot ?? s?.lot ?? 1;
  const c = s && { symbol, expiry: s.expiry, iv: s.iv, rate: s.rate, lot, query: `symbol=${encodeURIComponent(symbol)}&expiry=${s.expiry}&iv=${s.iv}&rate=${s.rate}` };
  return (
    <Await of={of} tall={560}>
      {s && c && (
        <>
          <form className="tile t-ink contract" onSubmit={(e) => e.preventDefault()}>
            <div className="field"><label htmlFor="expiry">Expiry</label><div className="entry"><input id="expiry" type="date" min={earliest()} value={expiry || s.expiry} onChange={(e) => { if (e.target.value >= earliest()) setExpiry(e.target.value); }} /></div><p>A day earlier when it falls on a holiday</p></div>
            <NumberField label="Implied volatility, a year" unit="%" value={iv ?? s.iv} onChange={setIv} min={1} max={200} step={0.5} hint={symbol === "^NSEI" ? "Starts at India VIX" : "Starts at the last 20 days. Your broker shows the live one"} />
            <NumberField label="Interest rate" unit="%" value={rate} onChange={setRate} min={0} max={15} step={0.25} />
            <NumberField label="Lot size" value={lot} onChange={(v) => setLot(Math.round(v))} min={1} max={100000} step={1} hint="Exchanges revise it. Check the current one" />
          </form>
          <dl className="tile facts">
            <Stat label={s.name} value={exact(s.price, s.index)} note={`${pct(s.day)} on the day`} /><Stat label="Time to expiry" value={`${fixed(s.days)} days`} note={long(s.expiry)} />
            <Stat label="Expected move by then" value={`± ${num(s.move)}`} note={`${price(s.price - s.move, s.index)} to ${price(s.price + s.move, s.index)}, about 2 times in 3`} />
            <Stat label="Implied volatility" value={share(s.iv, 1)} note={`${share(s.realised, 1)} in the last 20 days, so options look ${s.rich}`} />
          </dl>
          <section className="block" aria-label="Option tools"><Tabs label="Option tools" tabs={TABS} value={tab as (typeof TABS)[number][0]} onChange={setTab} />
            <div role="tabpanel" id="panel" aria-labelledby={`tab-${tab}`}>
              {tab === "chain" ? <Upload symbol={symbol} /> : tab === "greeks" ? <Greeks c={c} /> : tab === "implied" ? <Implied key={s.expiry} s={s} c={c} /> : <Builder key={s.expiry} s={s} c={c} />}
            </div></section>
        </>
      )}
    </Await>
  );
}

const INDICES = [["^NSEI", "Nifty 50"], ["^NSEBANK", "Nifty Bank"], ["^BSESN", "Sensex"]] as const;

export default function Options() {
  const [stock] = useSymbol();
  const [on, setOn] = useParam("on", "^NSEI");
  const mine = !INDICES.some(([v]) => v === stock), under = on === "stock" ? stock : on;
  const options = [...INDICES, ...(mine || on === "stock" ? [["stock", stock.replace(/\.(NS|BO)$/, "")] as const] : [])];
  return (
    <>
      <PageHead title="F&O options" tone="blue"><p>See what a strategy can make, what it can lose and how likely each is, before you place it.</p>
        <Segs quiet label="Underlying" options={options} value={on} onChange={setOn} /></PageHead>
      {on === "stock" && <StockBand who={null} />}
      <div className="page"><Desk key={under} symbol={under} />
        <p className="tile t-gold rule">F&O is leveraged. Selling options or trading futures can lose more than the premium or margin you start with, and SEBI's studies found about 9 in 10 individual F&O traders lose money.</p></div>
    </>
  );
}
