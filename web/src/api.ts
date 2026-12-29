import { useCallback, useEffect, useRef, useState } from "react";

export type Quote = { symbol: string; name: string; price: number; day: number | null };
export type Trend = { score: number; label: string; age: number };
export type Index = { name: string; symbol: string; last: number; day: number; spark: number[] };
export type Scored = Quote & { sector: string; month: number; score: number; trend: string; spark: number[] };
export type Candle = [date: string, open: number, high: number, low: number, close: number];
export type FanRow = { day: number; p5: number; p25: number; p50: number; p75: number; p95: number };
export type Odds = Who & {
  chanceUp: number | null; baseRate: number | null; auc: number | null; testDays: number | null;
  trend: Trend; targets: { move: number; price: number; chance: number }[]; history: number[]; fan: FanRow[];
};
export type Trade = {
  symbol: string; name: string; capital: number; riskPct: number; entry: number; stop: number; target: number;
  qty: number; maxLoss: number; deployed: number; targetFirst: number; stopFirst: number; neither: number;
};
export type Session = {
  symbol: string; name: string; date: string; bars: [time: string, close: number, vwap: number | null][];
  rangeHigh: number; rangeLow: number;
};
export type Home = {
  asOf: string; marketOpen: boolean; indices: Index[]; nifty: { candles: Candle[]; trend: Trend };
  breadth: { up: number; down: number; total: number; above200: number };
  vix: { last: number; regime: string; dailyMove: number }; sectors: { name: string; day: number }[];
  gainers: Quote[]; losers: Quote[]; tape: Quote[]; strongest: Scored[]; uptrends: number; scanned: number;
  trade: Trade; session: Session; odds: Odds;
};

/** fetch, with a message a person can act on when nothing answers. */
const reach = (path: string, init: RequestInit) => fetch(path, init).catch((e: Error) => {
  throw e.name === "AbortError" ? e : new Error("Stock Lab could not be reached. Check your connection and try again.");
});

export async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await reach(path, { signal });
  const body = await res.json().catch(() => null);
  if (!res.ok || !body) throw new Error(body?.error ?? "Market data is not available right now.");
  return body as T;
}

export async function post<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const text = typeof body === "string";
  const res = await reach(path, { method: "POST", signal, body: text ? body : JSON.stringify(body), headers: { "Content-Type": text ? "text/csv" : "application/json" } });
  const answer = await res.json().catch(() => null);
  if (!res.ok || !answer) throw new Error(answer?.error ?? "Market data is not available right now.");
  return answer as T;
}

/** What every stock page knows about its stock. */
export type Who = { symbol: string; id: string; name: string; index: boolean; exchange: "NSE" | "BSE"; sector: string; price: number; day: number | null; asOf: string; open: boolean; bseFrom?: string | null };

type Loaded<T> = { data: T | null; error: string; busy: boolean; retry: () => void };
const seen = new Map<string, { at: number; data: unknown }>();
const FRESH = 120_000;

/** Load a path and keep the previous answer on screen, marked busy, while the next one arrives. */
export function useApi<T>(path: string | null): Loaded<T> {
  const [state, setState] = useState<{ path: string | null; data: T | null; error: string }>(() => ({ path, data: (path && (seen.get(path)?.data as T)) || null, error: "" }));
  const [turn, setTurn] = useState(0);
  const loaded = useRef(false); // after the first answer, wait for typing to stop before asking again
  useEffect(() => {
    if (!path) return;
    const kept = seen.get(path);
    if (kept) setState({ path, data: kept.data as T, error: "" });
    if (kept && !turn && Date.now() - kept.at < FRESH) return;
    const stop = new AbortController();
    const timer = setTimeout(() => get<T>(path, stop.signal).then(
      (data) => { seen.set(path, { at: Date.now(), data }); if (seen.size > 60) seen.delete(seen.keys().next().value!); setState({ path, data, error: "" }); },
      (e: Error) => { if (e.name !== "AbortError") setState((s) => ({ path, data: kept ? s.data : null, error: kept ? "" : e.message })); },
    ), loaded.current ? 200 : 0);
    loaded.current = true;
    return () => { clearTimeout(timer); stop.abort(); };
  }, [path, turn]);
  const retry = useCallback(() => { setState((s) => ({ ...s, path: null, error: "" })); setTurn((n) => n + 1); }, []);
  return { data: state.data, error: state.path === path ? state.error : "", busy: !!path && state.path !== path, retry };
}

/** The same for a form: send it a moment after the last change. */
export function usePost<T>(path: string, body: unknown | null, wait = 250): Loaded<T> {
  const key = body === null ? null : JSON.stringify(body);
  const [state, setState] = useState<{ key: string | null; data: T | null; error: string }>({ key: null, data: null, error: "" });
  const [turn, setTurn] = useState(0);
  useEffect(() => {
    if (key === null) return;
    const stop = new AbortController();
    const timer = setTimeout(() => post<T>(path, JSON.parse(key), stop.signal).then(
      (data) => setState({ key, data, error: "" }),
      (e: Error) => { if (e.name !== "AbortError") setState((s) => ({ ...s, key, error: e.message })); },
    ), wait);
    return () => { clearTimeout(timer); stop.abort(); };
  }, [path, key, turn, wait]);
  const retry = useCallback(() => { setState((s) => ({ ...s, key: null, error: "" })); setTurn((n) => n + 1); }, []);
  return { data: state.data, error: state.key === key ? state.error : "", busy: key !== null && state.key !== key, retry };
}
