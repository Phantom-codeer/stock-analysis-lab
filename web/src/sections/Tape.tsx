import { useEffect, useRef } from "react";
import type { Home, Quote } from "../api";
import { pct } from "../format";
import { still, useOnScreen } from "../motion";

const wave = (dy: number) => `M-60 ${128 + dy}C160 ${196 + dy} 380 ${186 + dy} 640 ${134 + dy}S1160 ${44 + dy} 1500 ${128 + dy}`;

function Row({ id, quotes, y, speed, run }: { id: string; quotes: Quote[]; y: number; speed: number; run: boolean }) {
  const path = useRef<SVGTextPathElement>(null);
  const pos = useRef(0);
  useEffect(() => {
    const el = path.current;
    if (!el) return;
    const half = el.getComputedTextLength() / 2;
    if (!run || still() || !half) return;
    let frame = 0, last = performance.now();
    const step = (now: number) => {
      pos.current = (pos.current + ((now - last) / 1000) * speed) % half;
      last = now;
      el.setAttribute("startOffset", String(-pos.current));
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [run, speed, quotes]);
  return (
    <>
      <path id={id} d={wave(y)} fill="none" />
      <text dy="17"><textPath ref={path} href={`#${id}`} startOffset="0">
        {[...quotes, ...quotes].map((q, i) => <tspan key={i}>{q.symbol}<tspan className="t-move" dx="12">{pct(q.day, 1)}</tspan><tspan className="t-dot" dx="22">·</tspan><tspan dx="22">{"\u200b"}</tspan></tspan>)}
      </textPath></text>
    </>
  );
}

export default function Tape({ home }: { home: Home | null }) {
  const [ref, on] = useOnScreen<HTMLElement>();
  const tape = home?.tape ?? [], cut = Math.ceil(tape.length / 2);
  return (
    <section className="tape" ref={ref} data-bar="light">
      <h2>{home?.scanned ?? 54} stocks</h2>
      <p>{home ? "scored on the latest prices" : "scored every time prices load"}</p>
      <div className="ribbon" aria-hidden="true">
        <svg viewBox="0 0 1440 330" preserveAspectRatio="xMidYMid slice">
          <path className="under" d={`${wave(70)}V340H-60Z`} />
          <path className="cloth" d={wave(35)} />
          {tape.length > 0 && <><Row id="tape-a" quotes={tape.slice(0, cut)} y={0} speed={46} run={on} /><Row id="tape-b" quotes={tape.slice(cut)} y={72} speed={34} run={on} /></>}
        </svg>
      </div>
    </section>
  );
}
