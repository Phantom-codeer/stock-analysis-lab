const whole = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const two = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const num = (x: number) => whole.format(x);
export const num2 = (x: number) => two.format(x);
export const inr = (x: number) => `₹${whole.format(x)}`;
export const inr2 = (x: number) => `₹${two.format(x)}`;
export const pct = (x: number | null, digits = 2) => {
  if (x === null) return "–";
  const size = Math.abs(x).toFixed(digits);
  return `${Number(size) === 0 ? "" : x > 0 ? "+" : "−"}${size}%`; // never "−0.0%"
};
export const signed = (x: number) => `${x > 0 ? "+" : x < 0 ? "−" : ""}${Math.abs(Math.round(x))}`;
export const day = (iso: string, opts: Intl.DateTimeFormatOptions = { weekday: "short", day: "numeric", month: "short" }) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", opts);
/** Symbols as people say them: ^NSEI is shown by its name instead. */
export const ticker = (symbol: string, name: string) => (symbol.startsWith("^") ? name : symbol);

const DASH = "–";
/** Prices as the page shows them: rupees for stocks, plain points for indices, and no paise on large numbers. */
export const price = (x: number | null, index = false) => (x === null ? DASH : `${index ? "" : "₹"}${(Math.abs(x) >= 1000 ? whole : two).format(x)}`);
export const exact = (x: number | null, index = false) => (x === null ? DASH : `${index ? "" : "₹"}${two.format(x)}`);
export const fixed = (x: number | null, digits = 1) => {
  if (x === null) return DASH;
  const text = Math.abs(x).toLocaleString("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  return `${x < 0 && /[1-9]/.test(text) ? "−" : ""}${text}`; // never "−0.00"
};
/** The same with a plus sign on gains. */
export const plus = (x: number | null, digits = 2) => `${x !== null && x > 0 && Number(x.toFixed(digits)) !== 0 ? "+" : ""}${fixed(x, digits)}`;
export const share = (x: number | null, digits = 0) => (x === null ? DASH : `${fixed(x, digits)}%`);
/** 0.62 -> 62% */
export const chance = (x: number | null) => (x === null ? DASH : `${Math.round(x * 100)}%`);
export const money = (x: number | null) => (x === null ? DASH : `${x < 0 && Math.round(x) !== 0 ? "−" : ""}₹${whole.format(Math.abs(Math.round(x)))}`);
export const crore = (x: number | null) => (x === null ? DASH : Math.abs(x) >= 1e7 ? `₹${whole.format(x / 1e7)} crore` : Math.abs(x) >= 1e5 ? `₹${two.format(x / 1e5)} lakh` : money(x));
export const times = (x: number | null) => (x === null ? DASH : x > 0 && x < 0.05 ? "<0.1×" : `${x.toFixed(1)}×`);
export const long = (iso: string | null) => (iso ? day(iso, { day: "numeric", month: "short", year: "numeric" }) : DASH);
export const plural = (n: number, one: string, many = `${one}s`) => `${num(n)} ${n === 1 ? one : many}`;
/** Headline times arrive in UTC and are read in India. */
export const when = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }) : "";
