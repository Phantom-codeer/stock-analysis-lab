import { useState, type FormEvent } from "react";
import { useApi } from "../api";
import { day, fixed, pct, plural, price, share, signed, times } from "../format";
import { Link, useParam } from "../router";
import { Await, PageHead, Segs, Sheet } from "../ui";

type Row = {
  symbol: string; id: string; name: string; sector: string; price: number; day: number | null; week: number | null; month: number | null; quarter: number | null;
  score: number; trend: string; age: number; rsi: number; fromHigh: number; volume: number | null; above200: boolean; screens: string[];
};
type Scan = { asOf: string; rows: Row[]; skipped: string[]; ownList: string; universe: number; uptrends: number; downtrends: number; above200: number; screens: { id: string; name: string; help: string }[] };

const COLUMNS = [
  ["score", "Trend score"], ["price", "Price"], ["day", "1 day"], ["week", "1 week"], ["month", "1 month"], ["quarter", "3 months"],
  ["age", "Trend age"], ["rsi", "RSI"], ["fromHigh", "From 52-week high"], ["volume", "Volume"],
] as const;
type SortKey = (typeof COLUMNS)[number][0];

export default function Scanner() {
  const [screen, setScreen] = useParam("screen", "all");
  const [list, setList] = useParam("list", "");
  const [exchange, setExchange] = useParam("on", "NSE");
  const [own, setOwn] = useState(!!list);
  const [text, setText] = useState(list);
  const [sort, setSort] = useState<{ key: SortKey; down: boolean }>({ key: "score", down: true });
  const of = useApi<Scan>(`/api/scan${list ? `?list=${encodeURIComponent(list)}&exchange=${exchange}` : ""}`);
  const s = of.data;
  const matches = (id: string) => (s ? s.rows.filter((r) => id === "all" || r.screens.includes(id)) : []);
  const rows = [...matches(screen)].sort((a, b) => ((a[sort.key] ?? -Infinity) - (b[sort.key] ?? -Infinity)) * (sort.down ? -1 : 1));
  const help = s?.screens.find((x) => x.id === screen)?.help;
  const submit = (e: FormEvent) => { e.preventDefault(); setList(text.trim()); };
  const by = (key: SortKey) => setSort((o) => ({ key, down: o.key === key ? !o.down : true }));
  return (
    <>
      <PageHead title="Trend scanner" tone="sky">
        <p>{list ? "Your own list" : `${s?.universe ?? 54} large, liquid NSE stocks`} ranked by a trend score from −100 to +100{s ? `, on prices of ${day(s.asOf)}` : ""}.</p>
        <Segs quiet label="Stocks to scan" options={[["large", "Large caps"], ["own", "My own list"]] as const} value={own ? "own" : "large"}
          onChange={(v) => { setOwn(v === "own"); if (v === "large") setList(""); else { setText(list || s?.ownList || ""); } }} />
      </PageHead>
      <div className="page">
        {own && (
          <form className="tile own" onSubmit={submit}>
            <label htmlFor="own">Symbols, separated by commas or new lines</label>
            <textarea id="own" rows={3} value={text} onChange={(e) => setText(e.target.value)} spellCheck={false} />
            <div><Segs label="Exchange" options={[["NSE", "NSE"], ["BSE", "BSE"]] as const} value={exchange} onChange={setExchange} /><button className="pill small t-solid" type="submit">Scan this list</button></div>
          </form>
        )}
        <Await of={of} tall={560} wait="Scoring two years of daily prices for every stock.">
          {s && (
            <>
              <dl className="tile t-ink facts">
                <div><dt>Scanned</dt><dd>{s.rows.length}</dd></div><div><dt>In an uptrend</dt><dd>{s.uptrends}</dd></div>
                <div><dt>In a downtrend</dt><dd>{s.downtrends}</dd></div><div><dt>Above their 200-day average</dt><dd>{share(s.above200)}</dd></div>
              </dl>
              {s.skipped.length > 0 && <p className="hint">No data came back for {s.skipped.join(", ")}, so {s.skipped.length === 1 ? "it was" : "they were"} skipped. Check the spelling.</p>}
              <fieldset className="screens"><legend className="sr">Screen</legend>
                {[{ id: "all", name: "All stocks" }, ...s.screens].map((x) => (
                  <label key={x.id}><input type="radio" name="screen" checked={screen === x.id} onChange={() => setScreen(x.id)} /><span>{x.name} <b>{matches(x.id).length}</b></span></label>
                ))}
              </fieldset>
              <p className="hint" role="status"><b>{plural(rows.length, "match", "matches")}.</b> {help}</p>
              {rows.length > 0 ? (
                <div className="tile scan"><Sheet caption="Scan results" head={<><th>Stock</th>{COLUMNS.map(([key, label]) => (
                  <th key={key} className={key === "score" ? "" : "n"} aria-sort={sort.key === key ? (sort.down ? "descending" : "ascending") : "none"}><button type="button" onClick={() => by(key)}>{label}</button></th>
                ))}<th className="brief">Above 200-day</th></>}>
                  {rows.map((r) => (
                    <tr key={r.id}>
                      <th scope="row"><Link href={`/stock?s=${encodeURIComponent(r.id)}`}>{r.name}</Link><small>{r.sector || r.symbol}</small></th>
                      <td className="scored"><span className="bar-track"><i className={r.score >= 0 ? "up" : "down"} style={{ width: `${Math.abs(r.score) / 2}%` }} /></span><b>{signed(r.score)}</b><small>{r.trend}</small></td>
                      <td className="n">{price(r.price)}</td><td className="n">{pct(r.day, 1)}</td><td className="n">{pct(r.week, 1)}</td><td className="n">{pct(r.month, 1)}</td><td className="n">{pct(r.quarter, 1)}</td>
                      <td className="n">{r.age} d</td><td className="n">{fixed(r.rsi, 0)}</td><td className="n">{pct(r.fromHigh, 1)}</td><td className="n">{times(r.volume)}</td><td>{r.above200 ? "Yes" : "No"}</td>
                    </tr>
                  ))}
                </Sheet></div>
              ) : <p className="tile none">No stock passes this screen today.</p>}
            </>
          )}
        </Await>
      </div>
    </>
  );
}
