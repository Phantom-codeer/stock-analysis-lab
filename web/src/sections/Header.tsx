import { useEffect, useRef, useState } from "react";
import { Link } from "../router";

export function Logo() {
  return (
    <svg className="logo" viewBox="0 0 222 34" role="img" aria-label="Stock Lab">
      <text x="0" y="29">ST</text>
      <g transform="translate(48 0)">
        <path d="M13 1v32" stroke="currentColor" strokeWidth="4" strokeLinecap="round" />
        <rect x="2" y="7" width="22" height="20" rx="5" fill="currentColor" />
      </g>
      <text x="76" y="29">CK LAB</text>
    </svg>
  );
}

const LINKS = [
  ["Market pulse", "/market"], ["Trend scanner", "/scanner"], ["Stock analysis", "/stock"], ["Probability lab", "/probability"],
  ["Risk & size", "/risk"], ["Intraday", "/intraday"], ["F&O options", "/options"],
] as const;
const MORE = [["Home", "/"], ["News & sentiment", "/news"], ["How it works", "/about"]] as const;

export default function Header({ path }: { path: string }) {
  const menu = useRef<HTMLDialogElement>(null);
  const bar = useRef<HTMLElement>(null);
  const [open, setOpen] = useState(false);

  // The bar sits over grounds of different colours, so it takes its ink from the section behind it.
  useEffect(() => {
    let frame = 0, last = scrollY;
    const update = () => {
      frame = 0;
      const y = 50;
      const under = [...document.querySelectorAll<HTMLElement>("[data-bar]")].findLast((s) => {
        const r = s.getBoundingClientRect();
        return r.top <= y && r.bottom > y;
      });
      if (!bar.current) return;
      bar.current.dataset.on = under?.dataset.bar ?? "light";
      // The logo steps aside on the way down so it never sits on the content, and comes back on the way up.
      if (Math.abs(scrollY - last) > 6 || scrollY < 80) {
        bar.current.dataset.away = String(scrollY > last && scrollY > 80);
        last = scrollY;
      }
    };
    const ask = () => { frame ||= requestAnimationFrame(update); };
    update();
    addEventListener("scroll", ask, { passive: true });
    addEventListener("resize", ask);
    // A page that is still loading has no section to read yet, so look again when its content arrives.
    const grown = new ResizeObserver(ask);
    grown.observe(document.getElementById("main")!);
    return () => { grown.disconnect(); removeEventListener("scroll", ask); removeEventListener("resize", ask); cancelAnimationFrame(frame); };
  }, [path]);

  const show = () => { menu.current?.showModal(); setOpen(true); };
  const hide = () => menu.current?.close();

  return (
    <header className="bar" ref={bar} data-on="dark">
      {path === "/" ? <a href="#top" aria-label="Stock Lab, back to the top"><Logo /></a> : <Link href="/" aria-label="Stock Lab, home"><Logo /></Link>}
      <button className="menu-button" type="button" aria-haspopup="dialog" aria-expanded={open} onClick={show}>Menu</button>
      <dialog className="menu" ref={menu} aria-label="Menu" onClose={() => setOpen(false)} data-lenis-prevent>
        <div className="menu-top">
          <Logo />
          <button className="menu-button" type="button" onClick={hide}>Close</button>
        </div>
        <nav aria-label="Main">
          <ul className="menu-main">
            {LINKS.map(([label, href], i) => (
              <li key={label} style={{ "--i": i } as React.CSSProperties}><Link href={href} onClick={hide} aria-current={path === href ? "page" : undefined}>{label}</Link></li>
            ))}
          </ul>
          <ul className="menu-more">
            {MORE.map(([label, href]) => <li key={href}><Link href={href} onClick={hide} aria-current={path === href ? "page" : undefined}>{label}</Link></li>)}
          </ul>
        </nav>
      </dialog>
    </header>
  );
}
