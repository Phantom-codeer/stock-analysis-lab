import { useId, useState, type PointerEvent, type ReactNode } from "react";
import type { Candle, FanRow, Session } from "./api";
import { day, inr, inr2, num, pct } from "./format";

/** Index of the point nearest the pointer, for a chart whose points are evenly spaced. */
function useNearest(count: number) {
  const [at, setAt] = useState<number | null>(null);
  return {
    at,
    handlers: {
      onPointerMove: (e: PointerEvent<SVGSVGElement>) => {
        const r = e.currentTarget.getBoundingClientRect();
        setAt(Math.min(count - 1, Math.max(0, Math.round(((e.clientX - r.left) / r.width) * (count - 1)))));
      },
      onPointerLeave: () => setAt(null),
    },
  };
}

function Tip({ x, children }: { x: number; children: ReactNode }) {
  return <div className="tip" style={{ left: `${x * 100}%`, translate: x > 0.6 ? "-100% 0" : "0 0" }}>{children}</div>;
}

const line = (ys: number[], x: (i: number) => number, y: (v: number) => number) =>
  ys.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join("");

export function Spark({ values }: { values: number[] }) {
  const lo = Math.min(...values), hi = Math.max(...values);
  const d = line(values, (i) => (i / (values.length - 1)) * 100, (v) => 28 - ((v - lo) / (hi - lo || 1)) * 26);
  return <svg className="spark" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true"><path d={d} /></svg>;
}

export function Candles({ candles }: { candles: Candle[] }) {
  const W = 400, H = 300, step = W / candles.length;
  const lo = Math.min(...candles.map((c) => c[3])), hi = Math.max(...candles.map((c) => c[2]));
  const y = (p: number) => 6 + (1 - (p - lo) / (hi - lo)) * (H - 12);
  const { at, handlers } = useNearest(candles.length);
  const c = at === null ? null : candles[at];
  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" {...handlers}
        aria-label={`Nifty 50 daily candles from ${day(candles[0][0])} to ${day(candles.at(-1)![0])}, between ${num(lo)} and ${num(hi)}`}>
        {candles.map(([d, o, h, l, cl], i) => (
          <g key={d} className={cl >= o ? "c-up" : "c-down"} opacity={at === null || at === i ? 1 : 0.45}>
            <line x1={(i + 0.5) * step} x2={(i + 0.5) * step} y1={y(h)} y2={y(l)} vectorEffect="non-scaling-stroke" />
            <rect x={(i + 0.18) * step} width={step * 0.64} y={y(Math.max(o, cl))} height={Math.max(Math.abs(y(o) - y(cl)), 1.5)} rx="1" />
          </g>
        ))}
      </svg>
      {c && <Tip x={(at! + 0.5) / candles.length}><b>{day(c[0])}</b><span>{num(c[4])}</span><span>{pct((c[4] / c[1] - 1) * 100)} on the day</span></Tip>}
    </div>
  );
}

/** Past closes, then the range where 90% and 50% of the simulated paths fall. */
export function Fan({ history, fan, name, index = false }: { history: number[]; fan: FanRow[]; name: string; index?: boolean }) {
  const show = index ? num : inr;
  const W = 600, H = 300, past = history.length, future = fan.at(-1)!.day;
  const all = [...history, ...fan.flatMap((f) => [f.p5, f.p95])];
  const lo = Math.min(...all), hi = Math.max(...all);
  const x = (d: number) => ((past - 1 + d) / (past - 1 + future)) * W;
  const y = (v: number) => 6 + (1 - (v - lo) / (hi - lo)) * (H - 12);
  const band = (a: "p5" | "p25", b: "p95" | "p75") =>
    `M${fan.map((f) => `${x(f.day)} ${y(f[b])}`).join("L")}L${[...fan].reverse().map((f) => `${x(f.day)} ${y(f[a])}`).join("L")}Z`;
  const { at, handlers } = useNearest(past + future);
  const f = at !== null && at >= past ? fan.reduce((a, b) => (Math.abs(b.day - (at - past + 1)) < Math.abs(a.day - (at - past + 1)) ? b : a)) : null;
  const end = fan.at(-1)!;
  return (
    <div className="chart fan">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" {...handlers}
        aria-label={`${name}: 90% of simulated paths end between ${show(end.p5)} and ${show(end.p95)} in six months`}>
        <path className="band-90" d={band("p5", "p95")} />
        <path className="band-50" d={band("p25", "p75")} />
        <path className="mid" d={line(fan.map((r) => r.p50), (i) => x(fan[i].day), y)} vectorEffect="non-scaling-stroke" />
        <path className="past" d={line(history, (i) => (i / (past - 1 + future)) * W, y)} vectorEffect="non-scaling-stroke" />
        {f && <line className="cross" x1={x(f.day)} x2={x(f.day)} y1="0" y2={H} vectorEffect="non-scaling-stroke" />}
      </svg>
      {!f && <><span className="end" style={{ top: `${(y(end.p95) / H) * 100}%` }}>{show(end.p95)}</span>
        <span className="end low" style={{ top: `${(y(end.p5) / H) * 100}%` }}>{show(end.p5)}</span></>}
      {f && <Tip x={x(f.day) / W}><b>{f.day === 0 ? "Today" : `In ${f.day} trading days`}</b><span>Half the paths: {show(f.p25)} to {show(f.p75)}</span><span>9 in 10: {show(f.p5)} to {show(f.p95)}</span></Tip>}
    </div>
  );
}

export function DayLine({ session }: { session: Session }) {
  const W = 600, H = 300, id = useId();
  const closes = session.bars.map((b) => b[1]);
  const vwap = session.bars.map((b) => b[2] ?? b[1]);
  const all = [...closes, ...vwap, session.rangeHigh, session.rangeLow];
  const lo = Math.min(...all), hi = Math.max(...all);
  const x = (i: number) => (i / (closes.length - 1)) * W;
  const y = (v: number) => 14 + (1 - (v - lo) / (hi - lo)) * (H - 28);
  const { at, handlers } = useNearest(closes.length);
  return (
    <div className="chart dayline">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-labelledby={id} {...handlers}>
        <title id={id}>{`${session.name} on ${day(session.date)}, 5-minute prices against VWAP`}</title>
        <rect className="range" x="0" width={W} y={y(session.rangeHigh)} height={y(session.rangeLow) - y(session.rangeHigh)} />
        <path className="vwap" d={line(vwap, x, y)} vectorEffect="non-scaling-stroke" />
        <path className="past" d={line(closes, x, y)} vectorEffect="non-scaling-stroke" />
        {at !== null && <line className="cross" x1={x(at)} x2={x(at)} y1="0" y2={H} vectorEffect="non-scaling-stroke" />}
      </svg>
      {at !== null && <Tip x={x(at) / W}><b>{session.bars[at][0]}</b><span>Price {inr2(closes[at])}</span><span>VWAP {inr2(vwap[at])}</span></Tip>}
    </div>
  );
}

export function Move({ value, digits }: { value: number | null; digits?: number }) {
  const dir = value === null || value === 0 ? "flat" : value > 0 ? "up" : "down";
  return <span className={`move ${dir}`}><i aria-hidden="true" />{pct(value, digits)}</span>;
}
