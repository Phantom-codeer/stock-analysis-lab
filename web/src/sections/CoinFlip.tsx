import { Link } from "../router";
import { useOnScreen } from "../motion";

/** The letter I drawn as a candlestick. */
export function CandleI() {
  return (
    <svg className="glyph" viewBox="0 0 34 72" aria-hidden="true">
      <path d="M17 1v70" stroke="currentColor" strokeWidth="6" strokeLinecap="round" />
      <rect x="1" y="14" width="32" height="42" rx="7" fill="currentColor" />
    </svg>
  );
}

export default function CoinFlip() {
  const [ref, on] = useOnScreen<HTMLElement>();
  return (
    <section className="coinflip" ref={ref} data-run={on} data-bar="light">
      <h2>
        <span className="sr">Up or down is a coin flip</span>
        <span aria-hidden="true" className="line-a">Up or down is</span>
        <span aria-hidden="true" className="line-b">a c<span className="coin"><i>₹</i><i>▲</i></span><CandleI />n fl<CandleI />p</span>
      </h2>
      <p>
        We tested our up-or-down model 15 times on data it had never seen. It averaged 0.505, and a coin scores 0.5.
        So when the model has nothing to add, Stock Lab shows how often that stock really rose, instead of a confident guess.
      </p>
      <Link className="rule-link" href="/about#direction">See how we tested it</Link>
    </section>
  );
}
