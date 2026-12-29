import { useEffect, useRef, type ReactNode } from "react";
import type { Home } from "../api";
import { DayLine, Fan, Spark } from "../charts";
import { day, inr, inr2, num, signed } from "../format";
import { still } from "../motion";
import { Link } from "../router";

type Item = { id: string; title: string; text: string; tags: string[]; page: string; action: string; card: ReactNode };

function items(h: Home): Item[] {
  const t = h.trade, reach = h.odds.targets.filter((x) => [10, 20, 30, -10].includes(x.move));
  return [
    {
      id: "trend", title: "Is it trending?", page: "scanner", action: "Open the scanner",
      text: `Every stock gets a trend score from −100 to +100. ${h.uptrends} of ${h.scanned} large caps are in an uptrend now.`,
      tags: ["Strong uptrends", "Fresh uptrends", "Pullbacks", "Oversold", "Your own list"],
      card: (
        <table className="scan">
          <thead><tr><th>Stock</th><th className="wide">3 months</th><th className="n">Price</th><th className="n">Score</th></tr></thead>
          <tbody>{h.strongest.map((r) => (
            <tr key={r.symbol}><th scope="row">{r.name}<small>{r.sector}</small></th><td className="wide"><Spark values={r.spark} /></td>
              <td className="n">{inr(r.price)}</td><td className="n"><b className="score">{signed(r.score)}</b></td></tr>
          ))}</tbody>
        </table>
      ),
    },
    {
      id: "odds", title: "What are the odds?", page: "probability", action: "Open the probability lab",
      text: "10,000 simulated paths built from the stock's own past moves show how likely each target is.",
      tags: ["Price targets", "Similar setups", "Back-test", "Calibration"],
      card: (
        <div className="odds-card">
          <h4>{h.odds.name}, next six months</h4>
          <Fan history={h.odds.history} fan={h.odds.fan} name={h.odds.name} />
          <ul className="reach">{reach.map((x) => <li key={x.move}><span>Touches {signed(x.move)}%</span><b>{Math.round(x.chance)}%</b></li>)}</ul>
        </div>
      ),
    },
    {
      id: "size", title: "How much to buy?", page: "risk", action: "Plan a trade",
      text: "Set the most you can lose on one trade. The gap between your entry and your stop decides the quantity.",
      tags: ["Stop-loss", "Charges and taxes", "Break-even rate", "Worst day"],
      card: (
        <div className="size-card">
          <h4>{t.name}, risking {t.riskPct}% of {inr(t.capital)}</h4>
          <p className="qty">{num(t.qty)} shares</p>
          <dl>
            <div><dt>Buy at</dt><dd>{inr2(t.entry)}</dd></div><div><dt>Stop at</dt><dd>{inr2(t.stop)}</dd></div>
            <div><dt>Target</dt><dd>{inr2(t.target)}</dd></div><div><dt>Most you lose</dt><dd>{inr(t.maxLoss)}</dd></div>
          </dl>
          <div className="race" role="img" aria-label={`Within a month: target first ${Math.round(t.targetFirst)}%, stop first ${Math.round(t.stopFirst)}%, neither ${Math.round(t.neither)}%`}>
            <span className="r-target" style={{ flexGrow: t.targetFirst }}>{Math.round(t.targetFirst)}%</span>
            <span className="r-none" style={{ flexGrow: t.neither }}>{Math.round(t.neither)}%</span>
            <span className="r-stop" style={{ flexGrow: t.stopFirst }}>{Math.round(t.stopFirst)}%</span>
          </div>
          <ul className="race-key"><li className="r-target">Target first</li><li className="r-none">Neither in a month</li><li className="r-stop">Stop first</li></ul>
        </div>
      ),
    },
    {
      id: "day", title: "What about today?", page: "intraday", action: "Open intraday",
      text: "Five-minute prices against VWAP and the first 15 minutes, with the chance of touching each level before the close.",
      tags: ["VWAP", "Opening range", "Pivots", "F&O payoffs", "Option Greeks"],
      card: h.session.bars ? (
        <div className="day-card">
          <h4>{h.session.name}, {day(h.session.date)}</h4>
          <DayLine session={h.session} />
          <ul className="key"><li className="k-price">Price</li><li className="k-vwap">VWAP</li><li className="k-range">First 15 minutes</li></ul>
        </div>
      ) : <p className="none">No five-minute prices for this session yet.</p>,
    },
  ];
}

const ease = (t: number) => t * t * (3 - 2 * t);

export default function Questions({ home }: { home: Home | null }) {
  const track = useRef<HTMLDivElement>(null);
  const list = home ? items(home) : [];
  const count = list.length;

  // On wide screens the section holds still while the cards change; elsewhere the cards simply follow each other.
  useEffect(() => {
    const el = track.current;
    if (!el || !count) return;
    const wide = matchMedia("(min-width: 960px) and (min-height: 620px)");
    let frame = 0;
    const place = () => {
      frame = 0;
      const pinned = wide.matches && !still();
      el.dataset.pinned = String(pinned);
      const cards = el.querySelectorAll<HTMLElement>(".q");
      if (!pinned) { cards.forEach((c) => { c.style.removeProperty("--at"); c.dataset.on = "true"; }); return; }
      const r = el.getBoundingClientRect();
      const raw = Math.min(Math.max(-r.top / (r.height - innerHeight), 0), 1) * (count - 1);
      const base = Math.min(Math.floor(raw), count - 2);
      const p = base + ease(Math.min(Math.max((raw - base - 0.28) / 0.44, 0), 1));
      cards.forEach((c, i) => { c.style.setProperty("--at", (i - p).toFixed(4)); c.dataset.on = String(Math.round(p) === i); });
      el.querySelectorAll(".q-dots i").forEach((d, i) => d.toggleAttribute("data-on", Math.round(p) === i));
    };
    const ask = () => { frame ||= requestAnimationFrame(place); };
    place();
    addEventListener("scroll", ask, { passive: true });
    addEventListener("resize", ask);
    return () => { removeEventListener("scroll", ask); removeEventListener("resize", ask); cancelAnimationFrame(frame); };
  }, [count]);

  const reveal = (i: number) => {
    const el = track.current;
    if (el?.dataset.pinned !== "true") return;
    const top = el.getBoundingClientRect().top + scrollY;
    scrollTo({ top: top + (i / (count - 1)) * (el.offsetHeight - innerHeight) });
  };

  return (
    <section className="questions" data-bar="dark">
      <svg className="hill" data-bar="mixed" viewBox="0 0 1440 330" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0 210C150 90 330 40 520 74s300 214 470 206C1130 273 1230 120 1440 0v332H0Z" />
      </svg>
      <div className="q-intro">
        <h2>Four questions<br />before you buy</h2>
        <p>Each tool answers one of them for any NSE or BSE stock, with the numbers and the method in view.</p>
      </div>
      <div className="q-track" ref={track} style={{ "--count": count || 4 } as React.CSSProperties}>
        <div className="q-stage">
          {list.map((q, i) => (
            <article className="q" key={q.id} data-on={i === 0} style={{ "--at": i } as React.CSSProperties}>
              <div className="q-text">
                <h3>{q.title}</h3>
                <p>{q.text}</p>
                <ul className="tags">{q.tags.map((t) => <li key={t}>{t}</li>)}</ul>
                <Link className="pill small" href={`/${q.page}`} onFocus={() => reveal(i)}>{q.action}</Link>
              </div>
              <div className={`q-card q-${q.id}`}>{q.card}</div>
            </article>
          ))}
          <div className="q-dots" aria-hidden="true">{list.map((q, i) => <i key={q.id} data-on={i === 0 ? "" : undefined} />)}</div>
        </div>
      </div>
    </section>
  );
}
