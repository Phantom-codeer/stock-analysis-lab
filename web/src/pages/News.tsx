import { useState } from "react";
import { useApi, usePost } from "../api";
import { day, plus } from "../format";
import { Columns } from "../plots";
import { useSymbol } from "../router";
import { Await, PageHead, Segs, StockBand, Tabs } from "../ui";
import { Headlines, ToneMark, type Scope, type Tone } from "./headlines";

type News = { symbol: string; name: string; stock: Scope; sector: Scope | null; market: Scope };
const two = (v: number) => plus(v);
const TONES = [["All", "All"], ["Positive", "Positive"], ["Negative", "Negative"], ["Neutral", "Neutral"]] as const;

function ScoreMine() {
  const [text, setText] = useState("Brokerages upgrade the stock after strong quarterly results; shares surge 6%");
  const of = usePost<{ score: number; tone: Tone }>("/api/headlines/score", text.trim() ? { text } : null, 350);
  return (
    <section className="block" aria-labelledby="mine">
      <div className="block-head"><h2 id="mine">Score your own headline</h2></div>
      <div className="mine"><label className="sr" htmlFor="headline">Headline or short paragraph</label>
        <textarea id="headline" rows={3} maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} />
        <p role="status">{!text.trim() ? "Paste a headline to score it." : of.error ? of.error : of.data && <><b>{two(of.data.score)}</b><ToneMark tone={of.data.tone} /></>}</p></div>
    </section>
  );
}

export default function News() {
  const [symbol] = useSymbol();
  const [scope, setScope] = useState<"stock" | "sector" | "market">("stock"), [tone, setTone] = useState<(typeof TONES)[number][0]>("All"), [all, setAll] = useState(false);
  const of = useApi<News>(`/api/headlines?symbol=${encodeURIComponent(symbol)}`), n = of.data;
  const view = n?.[scope] ?? n?.stock, rows = view?.rows.filter((r) => tone === "All" || r.tone === tone) ?? [];
  const tabs = n ? ([["stock", n.stock.title], ...(n.sector ? [["sector", n.sector.title] as const] : []), ["market", "Whole market"]] as const) : [];
  return (
    <>
      <PageHead title="News and sentiment" tone="sky"><p>Every headline is scored from −1, very negative, to +1, very positive. Recent ones count more: the weight halves every three days.</p></PageHead>
      <StockBand who={null} />
      <div className="page">
        <Await of={of} tall={480} wait="Reading Google News, Economic Times, Moneycontrol, Mint and Business Standard.">
          {n && view && (
            <>
              <section className="thirds" aria-label="Tone at a glance">{[n.stock, ...(n.sector ? [n.sector] : []), n.market].map((s, i) => (
                <article key={s.title} className={`tile ${["t-blue", "", "t-gold"][i]}`}><h3>{s.title}</h3><p className="figure-xl">{two(s.score)}</p><p><ToneMark tone={s.label} /></p>
                  <div className="tones" role="img" aria-label={`${s.positive} positive, ${s.neutral} neutral, ${s.negative} negative`}><i className="up" style={{ flexGrow: s.positive }} /><i className="flat" style={{ flexGrow: s.neutral }} /><i className="down" style={{ flexGrow: s.negative }} /></div>
                  <p>{s.n} headlines: {s.positive} positive, {s.neutral} neutral, {s.negative} negative.</p></article>
              ))}</section>
              <section className="block" aria-label="Headlines">
                <Tabs label="Headlines about" tabs={tabs} value={scope === "sector" && !n.sector ? "stock" : scope} onChange={(v) => { setScope(v); setAll(false); }} />
                <div role="tabpanel" id="panel" aria-labelledby={`tab-${scope}`} className="stack">
                  {view.daily.length > 1 && <div className="wide-left"><article className="tile"><h3>Average tone each day</h3><Columns signed name="Average headline tone each day" labels={view.daily.map((d) => day(d.date, { day: "numeric", month: "short" }))} values={view.daily.map((d) => d.tone)} format={two} notes={view.daily.map((d) => `${d.count} headlines`)} /></article>
                    <article className="tile"><h3>Headlines each day</h3><Columns name="Headlines each day" labels={view.daily.map((d) => day(d.date, { day: "numeric", month: "short" }))} values={view.daily.map((d) => d.count)} whole format={(v) => String(v)} /></article></div>}
                  <Segs label="Show" options={TONES} value={tone} onChange={(v) => { setTone(v); setAll(false); }} />
                  <Headlines rows={all ? rows : rows.slice(0, 20)} />
                  {!all && rows.length > 20 && <button className="pill small t-solid more" type="button" onClick={() => setAll(true)}>Show all {rows.length}</button>}
                </div>
              </section>
            </>
          )}
        </Await>
        <ScoreMine />
        <p className="hint">Tone is a rough signal: it misses sarcasm, context and numbers. Links open the original article.</p>
      </div>
    </>
  );
}
