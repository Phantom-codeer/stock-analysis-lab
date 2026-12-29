import type { Home } from "../api";
import { Link } from "../router";
import { Logo } from "./Header";

const COLS = [
  [["Market pulse", "market"], ["Trend scanner", "scanner"], ["Stock analysis", "stock"], ["Probability lab", "probability"], ["News & sentiment", "news"]],
  [["Risk & position size", "risk"], ["Intraday", "intraday"], ["F&O options", "options"], ["How it works", "about"]],
] as const;

export default function Footer({ home }: { home: Home | null }) {
  const closes = home?.indices.find((i) => i.symbol === "^NSEI")?.spark ?? [];
  const lo = Math.min(...closes), hi = Math.max(...closes);
  return (
    <footer className="foot" data-bar="light">
      <div className="foot-card" data-bar="dark">
        <div className="foot-top">
          <Logo />
          <nav aria-label="Tools">{COLS.map((c, i) => <ul key={i}>{c.map(([label, page]) => <li key={label}><Link href={`/${page}`}>{label}</Link></li>)}</ul>)}</nav>
        </div>
        <svg className="foot-bars" viewBox={`0 0 ${closes.length * 10 || 10} 100`} preserveAspectRatio="none" aria-hidden="true">
          {closes.map((c, i) => <rect key={i} x={i * 10 + 1} width="8" y={88 - ((c - lo) / (hi - lo || 1)) * 80} height="110" rx="1.5" />)}
        </svg>
        <div className="foot-note">
          <h2>Not investment advice</h2>
          <p>Stock Lab is for learning. It is not registered with SEBI as an investment adviser or research analyst. Probabilities come from past prices and can be wrong, and quotes may be delayed.</p>
        </div>
        <p className="foot-line">© 2026 Stock Lab. Prices from Yahoo Finance.</p>
      </div>
    </footer>
  );
}
