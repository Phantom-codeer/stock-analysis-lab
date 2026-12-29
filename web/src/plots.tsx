import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";
import { day, fixed, long, num, pct, price as money, share } from "./format";

/* The chart kit for the tool pages. Everything is drawn in real pixels, so text stays text at any width. */

const GUTTER = 60; // room on the right for the scale
type Tick = { at: number; label: string };
type Drawn = { x: (i: number) => number; y: (v: number) => number; w: number; h: number; slot: number; at: number | null };

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const el = ref.current!;
    const ro = new ResizeObserver(() => setWidth(el.clientWidth));
    ro.observe(el);
    setWidth(el.clientWidth);
    return () => ro.disconnect();
  }, []);
  return [ref, width] as const;
}

export function ticks(lo: number, hi: number, count = 5, whole = false): number[] {
  const raw = Math.max((hi - lo) / count, whole ? 1 : 0), mag = 10 ** Math.floor(Math.log10(raw));
  // 2.5 only where the label can show it: 25, 250, 0.25, never a 2.5 printed as 3.
  const step = [1, 2, ...(mag >= 10 || Math.abs(mag - 0.1) < 1e-9 ? [2.5] : []), 5, 10].find((s) => s * mag >= raw * 0.9999)! * mag;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-6; v += step) out.push(Math.abs(v) < step * 1e-6 ? 0 : v);
  return out.length < 2 && count < 12 ? ticks(lo, hi, count * 2, whole) : out; // one label is not a scale
}

/** Month, year or hour marks, thinned until the labels have room. */
export function timeTicks(dates: string[], width: number): Tick[] {
  const intraday = dates[0]?.length > 10;
  const key = intraday ? (d: string) => d.slice(0, 13) : (d: string) => d.slice(0, 7);
  let marks: Tick[] = [];
  dates.forEach((d, i) => {
    if (!i || key(d) === key(dates[i - 1])) return;
    const newDay = intraday && d.slice(0, 10) !== dates[i - 1].slice(0, 10);
    marks.push({ at: i, label: intraday ? (newDay ? day(d.slice(0, 10), { day: "numeric", month: "short" }) : `${d.slice(11, 13)}:00`) : d });
  });
  const room = Math.max(2, Math.floor(width / 74));
  if (intraday) return thin(marks, room);
  const years = marks.filter((m) => m.label.slice(5, 7) === "01");
  if (marks.length > room * 3 && years.length > 1) marks = years;
  else marks = thin(marks, room);
  return thin(marks, room).map((m) => ({ at: m.at, label: marks.length && m.label.slice(5, 7) === "01" ? m.label.slice(0, 4) : day(m.label, { month: "short" }) }));
}
const thin = (marks: Tick[], room: number) => { const every = Math.ceil(marks.length / room); return marks.filter((_, i) => i % every === 0); };

/** One set of axes: grid, scale, crosshair, tooltip and keyboard reading. What is drawn inside is up to the caller. */
function Plot({ n, y: [lo, hi], height, format, label, tip, xTicks, cursor, yCount, whole, children, id }: {
  n: number; y: [number, number]; height: number; format: (v: number) => string; label: string; tip?: (i: number) => ReactNode;
  xTicks?: (width: number) => Tick[]; cursor?: readonly [number | null, (i: number | null) => void]; yCount?: number; whole?: boolean; children: (d: Drawn) => ReactNode; id?: string;
}) {
  const [ref, width] = useWidth();
  const own = useState<number | null>(null);
  const [at, setAt] = cursor ?? own;
  const w = Math.max(width - GUTTER, 10), foot = xTicks ? 26 : 6, h = height - foot;
  const x = (i: number) => ((i + 0.5) / n) * w;
  const y = (v: number) => 8 + (1 - (v - lo) / (hi - lo || 1)) * (h - 16);
  const near = (e: PointerEvent<SVGSVGElement>) => setAt(Math.min(n - 1, Math.max(0, Math.floor(((e.clientX - e.currentTarget.getBoundingClientRect().left) / w) * n))));
  const keys = (e: KeyboardEvent) => {
    const step = { ArrowRight: 1, ArrowLeft: -1, PageUp: Math.ceil(n / 10), PageDown: -Math.ceil(n / 10) }[e.key];
    if (e.key === "Escape") setAt(null);
    if (!step) return;
    e.preventDefault();
    setAt(Math.min(n - 1, Math.max(0, (at ?? n - 1 - step) + step)));
  };
  const shown = at !== null && at < n ? at : null, box = shown === null ? null : tip?.(shown);
  return (
    <div className="plot" ref={ref} style={{ height }} id={id}>
      {width > 0 && (
        <svg width={width} height={height} role="img" aria-label={label} tabIndex={tip ? 0 : -1} onPointerMove={near} onPointerDown={near} onPointerLeave={() => setAt(null)} onKeyDown={keys} onBlur={() => setAt(null)}>
          {ticks(lo, hi, yCount ?? Math.max(2, Math.round(h / 64)), whole).map((v) => (
            <g key={v}><line className={`grid${v === 0 ? " zero" : ""}`} x1="0" x2={w} y1={y(v)} y2={y(v)} /><text className="scale" x={w + 8} y={y(v) + 4}>{format(v)}</text></g>
          ))}
          {children({ x, y, w, h, slot: w / n, at: shown })}
          {shown !== null && <line className="cross" x1={x(shown)} x2={x(shown)} y1="0" y2={h} />}
          {xTicks?.(w).map((t) => <text key={t.at} className="scale" x={Math.min(Math.max(x(t.at), 16), w - 16)} y={height - 5} textAnchor="middle">{t.label}</text>)}
        </svg>
      )}
      {box && <div className="tip" role="status" style={x(shown!) > w * 0.55 ? { right: width - x(shown!) + 10 } : { left: x(shown!) + 10 }}>{box}</div>}
    </div>
  );
}

/** A line that lifts its pen over missing values. */
const path = (values: (number | null)[], x: (i: number) => number, y: (v: number) => number) => {
  let d = "", down = false;
  values.forEach((v, i) => { if (v === null) { down = false; return; } d += `${down ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`; down = true; });
  return d;
};
const range = (values: (number | null)[], pad = 0.04): [number, number] => {
  let lo = Infinity, hi = -Infinity;
  for (const v of values) if (v !== null) { if (v < lo) lo = v; if (v > hi) hi = v; }
  if (lo > hi) return [0, 1];
  const room = (hi - lo) * pad || Math.abs(hi) * 0.01 || 1;
  return [lo - room, hi + room];
};

export type Ink = "ink" | "blue" | "gold" | "mute";
export function Key({ items, solid }: { items: { name: string; ink: Ink | "band" | "up" | "down" }[]; solid?: boolean }) {
  return <ul className={`legend${solid ? " solid" : ""}`}>{items.map((i) => <li key={i.name}><i className={`k-${i.ink}`} aria-hidden="true" />{i.name}</li>)}</ul>;
}

/** The same numbers as a table, for anyone who cannot use the picture. */
export function AsTable({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="as-table" onToggle={(e) => setOpen(e.currentTarget.open)}><summary>See the numbers</summary>
      {open && <div className="sheet" style={{ maxHeight: 300 }} tabIndex={0} role="region" aria-label="Chart numbers" data-lenis-prevent=""><table><thead><tr>{head.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, k) => (k ? <td key={k}>{c}</td> : <th key={k} scope="row">{c}</th>))}</tr>)}</tbody></table></div>}
    </details>
  );
}

// ---------- price ----------
type Col = (number | null)[];
export type PriceData = { date: string[]; open: Col; high: Col; low: Col; close: Col; volume?: Col; rsi?: Col; macd?: Col; signal?: Col; hist?: Col };
export type Overlay = { name: string; values: Col; ink: Ink };
export type Level = { price: number; name: string };

/** Candles (a line beyond two years) with overlays, levels, and volume, RSI and MACD below on the same dates. */
export function PriceChart({ data, overlays = [], band, levels = [], show = [], index, name, height = 400 }: {
  data: PriceData; overlays?: Overlay[]; band?: { upper: Col; lower: Col }; levels?: Level[]; show?: ("volume" | "rsi" | "macd")[]; index?: boolean; name: string; height?: number;
}) {
  const cursor = useState<number | null>(null);
  const n = data.date.length, asLine = n > 520, intraday = data.date[0].length > 10;
  const stamp = (d: string) => (intraday ? `${day(d.slice(0, 10), { day: "numeric", month: "short" })}, ${d.slice(11)}` : long(d));
  const span = useMemo(() => {
    const [lo, hi] = range([...data.low, ...data.high, ...overlays.flatMap((o) => o.values), ...(band ? [...band.upper, ...band.lower] : [])]);
    // Levels far outside the candles would flatten them, so only near ones may stretch the scale.
    const near = levels.map((l) => l.price).filter((p) => p > lo - (hi - lo) * 0.25 && p < hi + (hi - lo) * 0.25);
    return [Math.min(lo, ...near), Math.max(hi, ...near)] as [number, number];
  }, [data, overlays, band, levels]);
  const last = show.filter((s) => s !== "volume" || data.volume?.some((v) => v));
  const months = (w: number) => timeTicks(data.date, w);
  const f = (v: number | null) => money(v, index);
  const tip = (i: number) => (
    <><b>{stamp(data.date[i])}</b>
      <span>Open {f(data.open[i])}, close {f(data.close[i])}</span><span>High {f(data.high[i])}, low {f(data.low[i])}</span>
      {overlays.map((o) => o.values[i] !== null && <span key={o.name}>{o.name} {f(o.values[i])}</span>)}
      {last.includes("volume") && <span>Volume {num(data.volume![i] ?? 0)}</span>}
      {last.includes("rsi") && data.rsi![i] !== null && <span>RSI {fixed(data.rsi![i], 0)}</span>}
      {last.includes("macd") && data.macd![i] !== null && <span>MACD {fixed(data.macd![i], 2)}, signal {fixed(data.signal![i], 2)}</span>}</>
  );
  const items = [...overlays.map((o) => ({ name: o.name, ink: o.ink })), ...(band ? [{ name: "Bollinger band", ink: "band" as const }] : [])];
  return (
    <figure className="figure">
      <Key items={[...(asLine ? [{ name: "Close", ink: "ink" as const }] : [{ name: "Closed higher", ink: "up" as const }, { name: "Closed lower", ink: "down" as const }]), ...items]} />
      <Plot n={n} y={span} height={height} format={(v) => (span[1] - span[0] < 6 ? fixed(v, 2) : num(v))} cursor={cursor} tip={tip} xTicks={last.length ? undefined : months}
        label={`${name}, ${stamp(data.date[0])} to ${stamp(data.date[n - 1])}: from ${f(data.close[0])} to ${f(data.close[n - 1])}`}>
        {({ x, y, w, slot }) => {
          const body = Math.max(slot * 0.62, 1);
          const candle = (i: number) => {
            const o = data.open[i]!, c = data.close[i]!, top = y(Math.max(o, c)), end = Math.max(y(Math.min(o, c)), top + 1), cx = x(i);
            return `M${cx.toFixed(1)} ${y(data.high[i]!).toFixed(1)}V${top.toFixed(1)}M${cx.toFixed(1)} ${end.toFixed(1)}V${y(data.low[i]!).toFixed(1)}M${(cx - body / 2).toFixed(1)} ${top.toFixed(1)}h${body.toFixed(1)}V${end.toFixed(1)}h${(-body).toFixed(1)}Z`;
          };
          const all = data.date.map((_, i) => i);
          return (
            <>
              {band && <path className="band" d={`${path(band.upper, x, y)}${path([...band.lower].reverse(), (i) => x(n - 1 - i), y).replace("M", "L")}Z`} />}
              {asLine ? <path className="ln ink" d={path(data.close, x, y)} /> : <>
                <path className="candle up" d={all.filter((i) => data.close[i]! >= data.open[i]!).map(candle).join("")} />
                <path className="candle down" d={all.filter((i) => data.close[i]! < data.open[i]!).map(candle).join("")} /></>}
              {overlays.map((o) => <path key={o.name} className={`ln ${o.ink}`} d={path(o.values, x, y)} />)}
              {spread(levels.filter((l) => l.price >= span[0] && l.price <= span[1]).map((l) => ({ ...l, top: y(l.price) }))).map((l) => (
                <g key={l.name}><line className="level" x1="0" x2={w} y1={y(l.price)} y2={y(l.price)} /><text className="level-name" x="4" y={l.top - 5}>{l.name}</text></g>
              ))}
            </>
          );
        }}
      </Plot>
      {last.map((s, k) => {
        const foot = k === last.length - 1 ? months : undefined, tall = 92 + (foot ? 20 : 0);
        if (s === "volume") {
          const top = Math.max(...data.volume!.map((v) => v ?? 0));
          return <div className="panel" key={s}><h4>Volume</h4><Plot n={n} y={[0, top * 1.05]} height={tall} yCount={2} format={short} cursor={cursor} xTicks={foot} label="Volume">
            {({ x, y, slot }) => <path className="col" d={data.volume!.map((v, i) => (v ? `M${(x(i) - Math.max(slot * 0.31, 0.5)).toFixed(1)} ${y(0).toFixed(1)}V${y(v).toFixed(1)}h${Math.max(slot * 0.62, 1).toFixed(1)}V${y(0).toFixed(1)}Z` : "")).join("")} />}</Plot></div>;
        }
        if (s === "rsi") {
          return <div className="panel" key={s}><h4>RSI</h4><Plot n={n} y={[10, 90]} height={tall} yCount={1} format={() => ""} cursor={cursor} xTicks={foot} label={`RSI, now ${fixed(data.rsi!.at(-1) ?? null, 0)}`}>
            {({ x, y, w }) => <>{[30, 70].map((v) => <g key={v}><line className="level" x1="0" x2={w} y1={y(v)} y2={y(v)} /><text className="scale" x={w + 8} y={y(v) + 4}>{v}</text></g>)}<path className="ln blue" d={path(data.rsi!, x, y)} /></>}</Plot></div>;
        }
        return <div className="panel" key={s}><h4>MACD</h4><Plot n={n} y={range([...data.macd!, ...data.signal!, ...data.hist!])} height={tall} yCount={2} format={(v) => fixed(v, Math.abs(v) < 10 && v ? 1 : 0)} cursor={cursor} xTicks={foot} label="MACD and its signal line">
          {({ x, y, slot }) => <>{(["up", "down"] as const).map((way) => <path key={way} className={`col ${way}`} d={data.hist!.map((v, i) => (v !== null && (v >= 0) === (way === "up") ? `M${(x(i) - Math.max(slot * 0.31, 0.5)).toFixed(1)} ${y(0).toFixed(1)}V${y(v).toFixed(1)}h${Math.max(slot * 0.62, 1).toFixed(1)}V${y(0).toFixed(1)}Z` : "")).join("")} />)}
            <path className="ln blue" d={path(data.macd!, x, y)} /><path className="ln gold" d={path(data.signal!, x, y)} /></>}</Plot></div>;
      })}
      <AsTable head={[intraday ? "Time" : "Date", "Open", "High", "Low", "Close"]} rows={data.date.map((d, i) => [stamp(d), f(data.open[i]), f(data.high[i]), f(data.low[i]), f(data.close[i])]).slice(-60).reverse()} />
    </figure>
  );
}

const short = (v: number) => (v >= 1e7 ? `${fixed(v / 1e7, 1)} cr` : v >= 1e5 ? `${fixed(v / 1e5, 0)} L` : num(v));

/** Push labels apart so none covers its neighbour. */
function spread<T extends { top: number }>(rows: T[], gap = 15) {
  const out = [...rows].sort((a, b) => a.top - b.top);
  out.forEach((r, i) => { if (i && r.top - out[i - 1].top < gap) r.top = out[i - 1].top + gap; });
  return out;
}

// ---------- lines ----------
export function Lines({ labels, series, height = 260, format, name, zero, xName = "Date", read = long, marks, area }: {
  labels: string[]; series: { name: string; values: Col; ink: Ink }[]; height?: number; format: (v: number | null) => string; name: string; zero?: boolean; xName?: string; read?: (l: string) => string;
  marks?: { at: number; name: string }[]; area?: boolean;
}) {
  const dated = labels[0]?.length >= 10 && labels[0][4] === "-";
  const y = range([...series.flatMap((s) => s.values), ...(zero ? [0] : [])]);
  const every = Math.max(1, Math.ceil(labels.length / 60));
  return (
    <figure className="figure">
      {series.length > 1 && <Key items={series} />}
      <Plot n={labels.length} y={y} height={height} format={format} label={name}
        tip={(i) => <><b>{read(labels[i])}</b>{series.map((s) => s.values[i] !== null && <span key={s.name}>{s.name} {format(s.values[i])}</span>)}</>}
        xTicks={(w) => (dated ? timeTicks(labels, w) : thin(labels.map((label, at) => ({ at, label })), Math.floor(w / 74)))}>
        {({ x, y, h }) => <>
          {marks?.map((m) => <g key={m.name}><line className="level" x1={x(m.at)} x2={x(m.at)} y1="0" y2={h} /><text className="level-name" x={x(m.at) + 6} y="14">{m.name}</text></g>)}
          {area && <path className="fall" d={`M${x(0)} ${y(0)}${path(series[0].values, x, y).replace("M", "L")}L${x(labels.length - 1)} ${y(0)}Z`} />}
          {series.map((s) => <path key={s.name} className={`ln ${s.ink}`} d={path(s.values, x, y)} />)}</>}
      </Plot>
      <AsTable head={[xName, ...series.map((s) => s.name)]} rows={labels.map((l, i) => [read(l), ...series.map((s) => format(s.values[i]))]).filter((_, i) => i % every === 0 || i === labels.length - 1).reverse()} />
    </figure>
  );
}

// ---------- columns ----------
export function Columns({ labels, values, height = 230, format, name, signed: twoWay, whole, notes }: { labels: string[]; values: Col; whole?: boolean; height?: number; format: (v: number) => string; name: string; signed?: boolean; notes?: string[] }) {
  const [lo, hi] = range(values, 0.08);
  return (
    <figure className="figure">
      <Plot n={labels.length} y={[Math.min(lo, 0), Math.max(hi, 0)]} height={height} format={format} label={name} yCount={3} whole={whole}
        tip={(i) => <><b>{labels[i]}</b><span>{values[i] === null ? "No data" : format(values[i]!)}</span>{notes && <span>{notes[i]}</span>}</>}
        xTicks={(w) => thin(labels.map((label, at) => ({ at, label })), Math.floor(w / 46))}>
        {({ x, y, slot, at }) => values.map((v, i) => {
          if (v === null) return null;
          const wide = Math.min(slot * 0.66, 44), top = Math.min(y(v), y(0)), tall = Math.max(Math.abs(y(v) - y(0)), 1.5);
          return <rect key={i} className={`col${twoWay ? (v >= 0 ? " up" : " down") : ""}`} x={x(i) - wide / 2} width={wide} y={top} height={tall} rx={Math.min(4, tall / 2)} opacity={at === null || at === i ? 1 : 0.5} />;
        })}
      </Plot>
    </figure>
  );
}

export type Bin = { from: number; to: number; count: number };
export function Histogram({ bins, name, marks = [], height = 260, unit = "days" }: { bins: Bin[]; name: string; marks?: { value: number; name: string }[]; height?: number; unit?: string }) {
  const lo = bins[0].from, hi = bins.at(-1)!.to, n = bins.length;
  const top = Math.max(...bins.map((b) => b.count));
  const place = (v: number) => ((v - lo) / (hi - lo)) * n - 0.5;
  const total = bins.reduce((s, b) => s + b.count, 0);
  return (
    <figure className="figure">
      <Plot n={n} y={[0, top * 1.16]} height={height} format={(v) => num(v)} yCount={3} whole label={name}
        tip={(i) => <><b>{pct(bins[i].from, 1)} to {pct(bins[i].to, 1)}</b><span>{num(bins[i].count)} {unit}, {share((bins[i].count / total) * 100, 1)}</span></>}
        xTicks={(w) => ticks(lo, hi, Math.max(3, Math.floor(w / 80))).map((v) => ({ at: place(v), label: pct(v, 0) }))}>
        {({ x, y, h, slot, at }) => <>
          {bins.map((b, i) => <rect key={i} className={`col ${(b.from + b.to) / 2 >= 0 ? "up" : "down"}`} x={x(i) - slot / 2 + 1} width={Math.max(slot - 2, 1)} y={y(b.count)} height={Math.max(y(0) - y(b.count), 0)} rx="2" opacity={at === null || at === i ? 1 : 0.5} />)}
          {marks.map((m, i) => <g key={m.name}><line className="mark" x1={x(place(m.value))} x2={x(place(m.value))} y1="0" y2={h} /><text className="mark-name" x={x(place(m.value)) + (m.value >= marks[1 - i]?.value ? 6 : -6)} textAnchor={m.value >= marks[1 - i]?.value ? "start" : "end"} y="14">{m.name}</text></g>)}</>}
      </Plot>
      <AsTable head={["Return", unit[0].toUpperCase() + unit.slice(1)]} rows={bins.map((b) => [`${pct(b.from, 1)} to ${pct(b.to, 1)}`, num(b.count)])} />
    </figure>
  );
}

/** When the model said X%, how often did it happen? On the diagonal, its percentages can be trusted. */
export function Calibration({ points }: { points: { predicted: number; actual: number; days: number }[] }) {
  const N = 200, all = points.flatMap((p) => [p.predicted, p.actual]);
  const lo = Math.max(0, Math.min(...all) - 0.04), hi = Math.min(1, Math.max(...all) + 0.04);
  const place = (v: number) => ((v - lo) / (hi - lo)) * N - 0.5;
  const close = (i: number) => points.reduce((a, b) => (Math.abs(place(b.predicted) - i) < Math.abs(place(a.predicted) - i) ? b : a));
  return (
    <figure className="figure">
      <Plot n={N} y={[lo, hi]} height={330} format={(v) => `${Math.round(v * 100)}%`} yCount={4} label="Calibration: predicted chance against what happened"
        tip={(i) => { const p = close(i); return <><b>Model said {share(p.predicted * 100, 0)}</b><span>It happened {share(p.actual * 100, 0)} of the time</span><span>{num(p.days)} test days</span></>; }}
        xTicks={(w) => ticks(lo, hi, Math.floor(w / 80)).map((v) => ({ at: place(v), label: `${Math.round(v * 100)}%` }))}>
        {({ x, y }) => <><line className="level" x1={x(place(lo))} y1={y(lo)} x2={x(place(hi))} y2={y(hi)} />
          <path className="ln blue" d={path(points.map((p) => p.actual), (i) => x(place(points[i].predicted)), y)} />
          {points.map((p) => <circle key={p.predicted} className="dot" cx={x(place(p.predicted))} cy={y(p.actual)} r="6" />)}</>}
      </Plot>
    </figure>
  );
}

// ---------- simulated future ----------
export type FanPoint = { day: number; date: string; p5: number; p25: number; p50: number; p75: number; p95: number };
export function FanChart({ past, fan, levels, index, name, height = 420 }: { past: { date: string[]; close: number[] }; fan: FanPoint[]; levels: Level[]; index: boolean; name: string; height?: number }) {
  const ahead = fan.at(-1)!.day, before = past.close.length, n = before + ahead, f = (v: number) => money(v, index);
  const y = range([...past.close, ...fan.flatMap((r) => [r.p5, r.p95])]);
  const at = (r: FanPoint) => before - 1 + r.day;
  const near = (i: number) => fan.reduce((a, b) => (Math.abs(at(b) - i) < Math.abs(at(a) - i) ? b : a));
  const stamps = [...past.date, ...Array<string>(ahead).fill("")];
  fan.forEach((r) => { stamps[at(r)] = r.date; });
  for (let i = before; i < n; i++) stamps[i] ||= stamps[i - 1];
  return (
    <figure className="figure">
      <Key items={[{ name: "Past year", ink: "ink" }, { name: "Middle path", ink: "blue" }, { name: "5 in 10 and 9 in 10 paths", ink: "band" }]} />
      <Plot n={n} y={y} height={height} format={(v) => num(v)} xTicks={(w) => timeTicks(stamps, w)} label={`${name}: nine in ten paths end between ${f(fan.at(-1)!.p5)} and ${f(fan.at(-1)!.p95)}`}
        tip={(i) => { if (i < before) return <><b>{long(past.date[i])}</b><span>{f(past.close[i])}</span></>; const r = near(i); return <><b>{long(r.date)}</b><span>Middle {f(r.p50)}</span><span>5 in 10: {f(r.p25)} to {f(r.p75)}</span><span>9 in 10: {f(r.p5)} to {f(r.p95)}</span></>; }}>
        {({ x, y: Y, w }) => {
          const area = (a: "p5" | "p25", b: "p95" | "p75") => `M${fan.map((r) => `${x(at(r)).toFixed(1)} ${Y(r[b]).toFixed(1)}`).join("L")}L${[...fan].reverse().map((r) => `${x(at(r)).toFixed(1)} ${Y(r[a]).toFixed(1)}`).join("L")}Z`;
          return <><path className="band wide" d={area("p5", "p95")} /><path className="band" d={area("p25", "p75")} />
            {spread(levels.filter((l) => l.price > y[0] && l.price < y[1]).map((l) => ({ ...l, top: Y(l.price) }))).map((l) => <g key={l.name}><line className="level" x1="0" x2={w} y1={Y(l.price)} y2={Y(l.price)} /><text className="level-name" x="4" y={l.top - 5}>{l.name}</text></g>)}
            <path className="ln blue dash" d={path(fan.map((r) => r.p50), (i) => x(at(fan[i])), Y)} /><path className="ln ink" d={path(past.close, x, Y)} /></>;
        }}
      </Plot>
    </figure>
  );
}

// ---------- options ----------
export function Payoff({ price, atExpiry, today, spot, low, high, breakevens }: { price: number[]; atExpiry: number[]; today: number[]; spot: number; low: number; high: number; breakevens: number[] }) {
  const n = price.length, y = range([...atExpiry, ...today, 0], 0.08), clip = useId();
  const place = (v: number) => ((v - price[0]) / (price[n - 1] - price[0])) * (n - 1);
  const rupees = (v: number) => `${v < 0 ? "−" : ""}₹${num(Math.abs(v))}`;
  return (
    <figure className="figure">
      <Key items={[{ name: "At expiry", ink: "ink" }, { name: "If it moved there today", ink: "blue" }, { name: "Expected range (about 2 in 3)", ink: "band" }]} />
      <Plot n={n} y={y} height={380} format={rupees} label={`Profit and loss at expiry between ${num(price[0])} and ${num(price[n - 1])}`}
        tip={(i) => <><b>{num(price[i])}, {pct((price[i] / spot - 1) * 100, 1)}</b><span>At expiry {rupees(atExpiry[i])}</span><span>Today {rupees(today[i])}</span></>}
        xTicks={(w) => ticks(price[0], price[n - 1], Math.max(3, Math.floor(w / 90))).map((v) => ({ at: place(v), label: num(v) }))}>
        {({ x, y: Y, w, h }) => {
          const area = `M${x(0)} ${Y(0)}${path(atExpiry, x, Y).replace("M", "L")}L${x(n - 1)} ${Y(0)}Z`;
          return <><rect className="band wide" x={x(place(low))} width={x(place(high)) - x(place(low))} y="0" height={h} />
            <clipPath id={`${clip}a`}><rect x="0" y="0" width={w} height={Math.max(Y(0), 0)} /></clipPath><clipPath id={`${clip}b`}><rect x="0" y={Y(0)} width={w} height={Math.max(h - Y(0), 0)} /></clipPath>
            <path className="gain-area" d={area} clipPath={`url(#${clip}a)`} /><path className="loss-area" d={area} clipPath={`url(#${clip}b)`} />
            <line className="mark" x1={x(place(spot))} x2={x(place(spot))} y1="0" y2={h} /><text className="mark-name" x={x(place(spot)) + 6} y="14">Now {num(spot)}</text>
            <path className="ln blue" d={path(today, x, Y)} /><path className="ln ink" d={path(atExpiry, x, Y)} />
            {breakevens.map((b) => <circle key={b} className="dot gold" cx={x(place(b))} cy={Y(0)} r="6" />)}</>;
        }}
      </Plot>
    </figure>
  );
}

/** Calls and puts side by side at each strike. */
export function ByStrike({ rows, call, put, spot, name }: { rows: Record<string, number | null>[]; call: string; put: string; spot: number; name: string }) {
  const y = range(rows.flatMap((r) => [r[call], r[put], 0]), 0.06);
  const strikes = rows.map((r) => r.strike!);
  const over = strikes.findIndex((s) => s >= spot), at = over < 1 ? over : over - 1 + (spot - strikes[over - 1]) / (strikes[over] - strikes[over - 1]);
  return (
    <figure className="figure">
      <Key solid items={[{ name: "Calls", ink: "gold" }, { name: "Puts", ink: "blue" }]} />
      <Plot n={rows.length} y={[Math.min(y[0], 0), y[1]]} height={280} format={short} label={name} yCount={4}
        tip={(i) => <><b>Strike {num(strikes[i])}</b><span>Calls {num(rows[i][call] ?? 0)}</span><span>Puts {num(rows[i][put] ?? 0)}</span></>}
        xTicks={(w) => thin(strikes.map((s, i) => ({ at: i, label: num(s) })), Math.floor(w / 74))}>
        {({ x, y: Y, slot, h }) => {
          const wide = Math.max(Math.min(slot * 0.36, 22), 1.5);
          return <>{at >= 0 && <><line className="mark" x1={x(at)} x2={x(at)} y1="0" y2={h} /><text className="mark-name" x={x(at) + 6} y="14">Spot</text></>}
            {rows.map((r, i) => [call, put].map((k, side) => { const v = r[k] ?? 0; return <rect key={`${i}${k}`} className={`col ${side ? "" : "gold"}`} x={x(i) + (side ? 1 : -wide - 1)} width={wide} y={Math.min(Y(v), Y(0))} height={Math.max(Math.abs(Y(v) - Y(0)), 0.5)} rx="2" />; }))}</>;
        }}
      </Plot>
    </figure>
  );
}
