import { useEffect, useId, useRef, useState, type CSSProperties, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { get, type Who } from "./api";
import { Move } from "./charts";
import { day, long, price, signed } from "./format";
import { useSymbol } from "./router";

/** The coloured block every page opens with. */
export function PageHead({ title, tone, children, word = 0 }: { title: string; tone: "cream" | "sky" | "blue" | "gold" | "ink"; children?: ReactNode; word?: number }) {
  const longest = word || Math.max(...title.split(/\s+/).map((w) => w.length));
  return (
    <header className={`head head-${tone}`} data-bar={tone === "blue" || tone === "ink" ? "dark" : tone === "gold" ? "gold" : "light"}>
      <h1 id="title" tabIndex={-1} style={{ "--word": longest } as React.CSSProperties}>{title}</h1>
      <div className="head-side">{children}</div>
    </header>
  );
}

type Named = { symbol: string; name: string };
let known: Promise<Named[]> | undefined;
export const useNames = () => {
  const [names, setNames] = useState<Named[]>([]);
  useEffect(() => { (known ??= get<Named[]>("/api/symbols").catch(() => { known = undefined; return []; })).then(setNames); }, []);
  return names;
};

const INDEX_NAMES: Record<string, string> = { NIFTY: "^NSEI", NIFTY50: "^NSEI", BANKNIFTY: "^NSEBANK", NIFTYBANK: "^NSEBANK", SENSEX: "^BSESN" };

/** "Tata Steel", "tatasteel" or "TATASTEEL.BO" -> the id the pages use. */
export function toId(typed: string, names: Named[], bse = false) {
  const text = typed.trim();
  const plain = text.toUpperCase().replace(/\.NS$/, "");
  const symbol = names.find((n) => n.name.toLowerCase() === text.toLowerCase())?.symbol ?? INDEX_NAMES[plain.replace(/ /g, "")] ?? plain;
  return bse && !/^\^|\./.test(symbol) ? `${symbol}.BO` : symbol;
}

/** Which stock the page is about, and the way to change it. */
export function StockBand({ who, action = "Change stock" }: { who: Who | null; action?: string }) {
  const [id, setId] = useSymbol();
  const names = useNames();
  const plain = id.replace(/\.(NS|BO)$/, "");
  const label = (who?.id === id && who.name) || names.find((n) => n.symbol === plain)?.name || plain;
  const [text, setText] = useState(label);
  const [bse, setBse] = useState(id.endsWith(".BO"));
  useEffect(() => setText(label), [label]);
  useEffect(() => setBse(id.endsWith(".BO")), [id]);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (text.trim()) setId(toId(text, names, bse)); else setText(label);
  };
  return (<>
    <form className="stockband" onSubmit={submit} role="search" style={{ "--chars": Math.max(label.length, 12) } as CSSProperties}>
      <label className="sr" htmlFor="stock">Company or NSE symbol</label>
      <input id="stock" list="known" value={text} onChange={(e) => setText(e.target.value)} onFocus={(e) => e.target.select()} autoComplete="off" spellCheck={false} maxLength={40} />
      <datalist id="known">{names.map((n) => <option key={n.symbol} value={n.name}>{n.symbol}</option>)}</datalist>
      <fieldset className="swap-exchange"><legend className="sr">Exchange</legend>
        {(["NSE", "BSE"] as const).map((x) => (
          <label key={x}><input type="radio" name="exchange" checked={(x === "BSE") === bse}
            onChange={() => { setBse(x === "BSE"); if (text === label && !id.startsWith("^")) setId(x === "BSE" ? `${plain}.BO` : plain); }} /><span>{x}</span></label>
        ))}
      </fieldset>
      <button type="submit">{action}</button>
    </form>
    {who?.id === id && who.bseFrom && <p className="borrowed">Yahoo's BSE prices for this stock start on {long(who.bseFrom)}. Earlier prices are from NSE, with volume scaled to BSE's level.</p>}
  </>);
}

export function WhoLine({ who }: { who: Who }) {
  return (
    <p className="who"><b>{who.name}</b> <span>{price(who.price, who.index)}</span> <Move value={who.day} />
      <span>{who.open ? "market open, prices may be delayed" : `close of ${day(who.asOf)}`}</span></p>
  );
}

/** Loading, failure and success for one block of data. */
export function Await({ of, children, tall = 260, wait }: { of: { data: unknown; error: string; busy: boolean; retry: () => void }; children: ReactNode; tall?: number; wait?: string }) {
  if (of.error) {
    return <div className="tile oops" role="alert"><p>{of.error}</p><button className="pill small" type="button" onClick={of.retry}>Try again</button></div>;
  }
  if (!of.data) return <div className="tile waiting" style={{ minHeight: tall }} role="status">{wait ? <p>{wait}</p> : <span className="sr">Loading</span>}</div>;
  return <div className="ready" aria-busy={of.busy}>{children}</div>;
}

type Options<T> = readonly (readonly [value: T, label: string])[];

export function Segs<T extends string | number>({ label, options, value, onChange, quiet }: { label: string; options: Options<T>; value: T; onChange: (v: T) => void; quiet?: boolean }) {
  const name = useId();
  return (
    <fieldset className="segs">
      <legend className={quiet ? "sr" : ""}>{label}</legend>
      <div>{options.map(([v, text]) => (
        <label key={v}><input type="radio" name={name} checked={v === value} onChange={() => onChange(v)} /><span>{text}</span></label>
      ))}</div>
    </fieldset>
  );
}

export function Toggles<T extends string | number>({ label, options, value, onChange, quiet }: { label: string; options: Options<T>; value: T[]; onChange: (v: T[]) => void; quiet?: boolean }) {
  return (
    <fieldset className="segs toggles">
      <legend className={quiet ? "sr" : ""}>{label}</legend>
      <div>{options.map(([v, text]) => (
        <label key={v}><input type="checkbox" checked={value.includes(v)} onChange={() => onChange(value.includes(v) ? value.filter((x) => x !== v) : [...value, v])} /><span>{text}</span></label>
      ))}</div>
    </fieldset>
  );
}

export function NumberField({ label, value, onChange, min, max, unit, hint, step = "any" }: { label: string; value: number; onChange: (v: number) => void; min: number; max: number; unit?: string; hint?: ReactNode; step?: number | "any" }) {
  const [text, setText] = useState(String(value));
  const id = useId();
  useEffect(() => setText((t) => (Number(t) === value && t !== "" ? t : String(value))), [value]);
  const ok = (t: string) => t.trim() !== "" && Number.isFinite(Number(t)) && Number(t) >= min && Number(t) <= max;
  const bad = !ok(text);
  return (
    <div className="field" data-bad={bad || undefined}>
      <label htmlFor={id}>{label}</label>
      <div className="entry">{unit === "₹" && <span aria-hidden="true">₹</span>}
        <input id={id} type="number" inputMode="decimal" step={step} value={text} aria-invalid={bad} aria-describedby={`${id}-hint`}
          onChange={(e) => { setText(e.target.value); if (ok(e.target.value)) onChange(Number(e.target.value)); }} onWheel={(e) => e.currentTarget.blur()} />
        {unit && unit !== "₹" && <span aria-hidden="true">{unit}</span>}</div>
      <p id={`${id}-hint`}>{bad ? `Enter a number from ${min.toLocaleString("en-IN")} to ${max.toLocaleString("en-IN")}` : hint}</p>
    </div>
  );
}

export function Pick({ label, value, options, onChange, hint }: { label: string; value: string; options: Options<string>; onChange: (v: string) => void; hint?: ReactNode }) {
  const id = useId();
  return (
    <div className="field"><label htmlFor={id}>{label}</label>
      <div className="entry"><select id={id} value={value} onChange={(e) => onChange(e.target.value)}>{options.map(([v, text]) => <option key={v} value={v}>{text}</option>)}</select></div>
      <p>{hint}</p></div>
  );
}

export function Tabs<T extends string>({ label, tabs, value, onChange }: { label: string; tabs: Options<T>; value: T; onChange: (v: T) => void }) {
  const list = useRef<HTMLDivElement>(null);
  const move = (e: KeyboardEvent) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const at = (tabs.findIndex(([v]) => v === value) + step + tabs.length) % tabs.length;
    onChange(tabs[at][0]);
    list.current?.querySelectorAll<HTMLElement>("[role=tab]")[at].focus();
  };
  return (
    <div className="tabs" role="tablist" aria-label={label} ref={list} onKeyDown={move}>
      {tabs.map(([v, text]) => <button key={v} type="button" role="tab" id={`tab-${v}`} aria-controls="panel" aria-selected={v === value} tabIndex={v === value ? 0 : -1} onClick={() => onChange(v)}>{text}</button>)}
    </div>
  );
}

export function Stat({ label, value, note, big }: { label: string; value: ReactNode; note?: ReactNode; big?: boolean }) {
  return <div className={`stat${big ? " stat-big" : ""}`}><dt>{label}</dt><dd>{value}</dd>{note && <dd className="note">{note}</dd>}</div>;
}

/** Trend and tone words, with a mark so they never rest on colour alone. */
export function Mood({ text, score }: { text: string; score?: number | null }) {
  const way = /up|bullish|positive/i.test(text) ? "up" : /down|bearish|negative/i.test(text) ? "down" : "flat";
  return <span className={`mood ${way}`}><i aria-hidden="true" />{text}{score != null && <b>{signed(score)}</b>}</span>;
}

/** Bars to the left and right of zero, with the value written at the end of each row. */
export function Bars({ rows, format, most }: { rows: { name: ReactNode; value: number | null; note?: ReactNode; key?: string }[]; format: (v: number) => string; most?: number }) {
  const top = most ?? Math.max(...rows.map((r) => Math.abs(r.value ?? 0)), 1e-9);
  return (
    <ul className="bars">{rows.map((r, i) => (
      <li key={r.key ?? i}><span>{r.name}</span>
        <span className="bar-track"><i className={(r.value ?? 0) >= 0 ? "up" : "down"} style={{ width: `${(Math.min(Math.abs(r.value ?? 0), top) / top) * 50}%` }} /></span>
        <b>{r.value === null ? "–" : format(r.value)}</b>{r.note && <small>{r.note}</small>}</li>
    ))}</ul>
  );
}

/** A wide table scrolls inside its own box, never the page. */
export function Sheet({ caption, head, children, tall }: { caption: string; head: ReactNode; children: ReactNode; tall?: number }) {
  return (
    <div className="sheet" style={tall ? { maxHeight: tall } : undefined} tabIndex={0} role="region" aria-label={caption} data-lenis-prevent={tall ? "" : undefined}>
      <table><caption className="sr">{caption}</caption><thead><tr>{head}</tr></thead><tbody>{children}</tbody></table>
    </div>
  );
}

export const Meter = ({ value }: { value: number | null }) => <span className="meter"><i style={{ width: `${Math.max(0, Math.min(100, value ?? 0))}%` }} /></span>;
