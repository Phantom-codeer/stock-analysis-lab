import { useRef, useState, type FormEvent } from "react";
import { get, type Odds } from "../api";
import { Fan, Move } from "../charts";
import { day, inr, inr2, num, num2, signed, ticker } from "../format";
import { bring } from "../motion";
import { keepSymbol, Link } from "../router";
import { toId, useNames } from "../ui";

const PICKS = [["TCS", "TCS"], ["HDFC Bank", "HDFCBANK"], ["Tata Steel", "TATASTEEL"], ["Nifty 50", "NIFTY"]] as const;

export default function Lookup() {
  const [text, setText] = useState("");
  const names = useNames();
  const [state, setState] = useState<{ busy?: string; error?: string; odds?: Odds }>({});
  const request = useRef<AbortController>(null);
  const result = useRef<HTMLDivElement>(null);

  const check = (raw: string) => {
    const typed = raw.trim();
    if (!typed) { setState({ error: "Type a company or an NSE symbol first." }); return; }
    const symbol = toId(typed, names);
    request.current?.abort();
    const mine = request.current = new AbortController();
    setState({ busy: names.find((n) => n.symbol === symbol)?.name ?? symbol });
    get<Odds>(`/api/odds?symbol=${encodeURIComponent(symbol)}`, mine.signal).then(
      (odds) => { keepSymbol(odds.id); setState({ odds }); requestAnimationFrame(() => result.current && bring(result.current)); },
      (e: Error) => { if (e.name !== "AbortError") setState({ error: e.message }); },
    );
  };
  const submit = (e: FormEvent) => { e.preventDefault(); check(text); };
  const o = state.odds;

  return (
    <section className="lookup" id="check" data-bar="light">
      <h2>Which stock are you looking at?</h2>
      <form className="band" onSubmit={submit} role="search">
        <label className="sr" htmlFor="symbol">Company or NSE symbol</label>
        <input id="symbol" list="stocks" value={text} onChange={(e) => setText(e.target.value)} placeholder="Reliance" autoComplete="off"
          spellCheck={false} maxLength={40} aria-describedby="lookup-status" />
        <datalist id="stocks">{names.map((n) => <option key={n.symbol} value={n.name}>{n.symbol}</option>)}</datalist>
        <button type="submit"><span>Check the odds</span>
          <svg viewBox="0 0 48 40" aria-hidden="true"><path d="M2 14h22V3l22 17-22 17V26H2z" fill="currentColor" stroke="currentColor" strokeWidth="3" strokeLinejoin="round" /></svg>
        </button>
      </form>
      <div className="picks">{PICKS.map(([label, s]) => <button key={s} type="button" onClick={() => { setText(label); check(s); }}>{label}</button>)}</div>
      <p id="lookup-status" className="status" role="status">
        {state.busy ? `Testing the model on ten years of ${state.busy}. The first check takes a few seconds.` : state.error ?? ""}
      </p>
      {o && (
        <div className="result" ref={result}>
          <div className="r-main">
            <h3>{ticker(o.symbol, o.name) === o.symbol ? o.name : ticker(o.symbol, o.name)}</h3>
            <p className="r-price">{o.symbol.startsWith("^") ? num2(o.price) : inr2(o.price)} <Move value={o.day} /> <span>{day(o.asOf)}</span></p>
            {o.chanceUp !== null && <><p className="r-chance">{Math.round(o.chanceUp * 100)}%</p>
              <p>chance it is higher in 20 trading days. Its own ten-year rate is {Math.round(o.baseRate! * 100)}%, and the model scored {o.auc!.toFixed(2)} in testing, where 0.50 is a coin flip.</p></>}
            <p className="r-trend">{o.trend.label}, score {signed(o.trend.score)}</p>
          </div>
          <div className="r-fan">
            <h4>Next six months</h4>
            <Fan history={o.history} fan={o.fan} name={o.name} index={o.symbol.startsWith("^")} />
            <table><caption className="sr">Chance of touching each price within six months</caption>
              <tbody>{o.targets.map((t) => (
                <tr key={t.move}><th scope="row">{signed(t.move)}%</th><td>{o.symbol.startsWith("^") ? num(t.price) : inr(t.price)}</td>
                  <td className="track"><i style={{ width: `${t.chance}%` }} /></td><td><b>{t.chance < 1 ? "<1" : Math.round(t.chance)}%</b></td></tr>
              ))}</tbody></table>
          </div>
        </div>
      )}
      {o && <p className="onward"><Link className="rule-link" href={`/stock?s=${encodeURIComponent(o.id)}`}>Full analysis of {ticker(o.symbol, o.name)}</Link></p>}
    </section>
  );
}
