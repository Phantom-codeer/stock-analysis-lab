import { useState } from "react";
import type { Home, Quote } from "../api";
import { Candles, Move } from "../charts";
import { day, inr, num, num2, pct } from "../format";
import { Link } from "../router";

function Movers({ title, rows }: { title: string; rows: Quote[] }) {
  return (
    <div>
      <h4>{title}</h4>
      <ul>{rows.slice(0, 4).map((r) => <li key={r.symbol} title={r.name}><span>{r.symbol}</span><Move value={r.day} digits={1} /></li>)}</ul>
    </div>
  );
}

function Breadth({ home }: { home: Home }) {
  const sorted = [...home.tape].sort((a, b) => (b.day ?? 0) - (a.day ?? 0));
  const [at, setAt] = useState<Quote | null>(null);
  return (
    <article className="tile t-breadth">
      <h3>{home.breadth.up} up, {home.breadth.down} down</h3>
      <div className="dots" onPointerLeave={() => setAt(null)}>
        {sorted.map((q) => (
          <i key={q.symbol} className={(q.day ?? 0) > 0 ? "up" : (q.day ?? 0) < 0 ? "down" : "flat"} onPointerEnter={() => setAt(q)} />
        ))}
      </div>
      <p>{at ? <><b>{at.name}</b> {inr(at.price)}, {pct(at.day)}</> : <>{Math.round(home.breadth.above200)}% trade above their 200-day average</>}</p>
    </article>
  );
}

function Sectors({ home }: { home: Home }) {
  const rows = home.sectors;
  const most = Math.max(...rows.map((r) => Math.abs(r.day)), 0.01);
  return (
    <article className="tile t-sectors">
      <h3>Sectors</h3>
      <ul>
        {rows.map((r) => (
          <li key={r.name}>
            <span>{r.name}</span>
            <span className="bar-track"><i className={r.day >= 0 ? "up" : "down"} style={{ width: `${(Math.abs(r.day) / most) * 50}%` }} /></span>
            <b>{pct(r.day)}</b>
          </li>
        ))}
      </ul>
    </article>
  );
}

export default function Market({ home, error, retry }: { home: Home | null; error: string; retry: () => void }) {
  const nifty = home?.indices.find((i) => i.symbol === "^NSEI");
  const others = home?.indices.filter((i) => i.symbol === "^BSESN" || i.symbol === "^NSEBANK") ?? [];
  return (
    <section className="market" id="market" data-bar="light" aria-busy={!home && !error}>
      <div className="market-grid">
        <h2>Today's market</h2>
        {error ? (
          <div className="tile t-error" role="alert">
            <p>{error}</p>
            <button className="pill" type="button" onClick={retry}>Try again</button>
          </div>
        ) : !home || !nifty ? (
          ["t-sectors side", "t-nifty", "t-breadth", "t-movers"].map((c) => <div key={c} className={`tile ${c} loading`} />)
        ) : (
          <>
            <div className="side">
              <Sectors home={home} />
              <article className="tile t-vix">
                <h3>VIX {num2(home.vix.last)}</h3>
                <p>Markets are {home.vix.regime}. Nifty usually moves about {home.vix.dailyMove.toFixed(1)}% a day.</p>
              </article>
            </div>
            <article className="tile t-nifty">
              <header>
                <h3>Nifty 50</h3>
                <p className="big">{num(nifty.last)}</p>
                <p><Move value={nifty.day} /> <span>{home.marketOpen ? "Market open, prices may be delayed" : `Close of ${day(home.asOf)}`}</span></p>
              </header>
              <Candles candles={home.nifty.candles} />
              <dl>
                {others.map((i) => <div key={i.symbol}><dt>{i.name === "NIFTY BANK" ? "Bank Nifty" : "Sensex"}</dt><dd>{num(i.last)} <Move value={i.day} /></dd></div>)}
              </dl>
            </article>
            <Breadth home={home} />
            <article className="tile t-movers">
              <h3 className="sr">Biggest moves</h3>
              <Movers title="Up most" rows={home.gainers} />
              <Movers title="Down most" rows={home.losers} />
            </article>
          </>
        )}
      </div>
      <Link className="corner" href="/scanner">
        <svg viewBox="0 0 150 60" aria-hidden="true">
          {[[8, 22, 60], [34, 8, 60], [60, 28, 60], [86, 0, 60], [112, 16, 60]].map(([x, y, b], i) => <rect key={x} x={x} y={y} width="18" height={b - y} rx="5" style={{ "--i": i } as React.CSSProperties} />)}
        </svg>
        <span>Scan all {home?.scanned ?? 54} stocks</span>
      </Link>
    </section>
  );
}
