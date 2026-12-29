import { Link } from "../router";

export default function ReadOnly() {
  return (
    <section className="readonly" data-bar="light">
      <h2>
        <span className="sr">It can't touch your money</span>
        <span aria-hidden="true">It can't touch<br />your m<span className="coin still"><i>₹</i></span>ney.</span>
      </h2>
      <div className="readonly-row">
        <p>
          Stock Lab only reads public data: prices from Yahoo Finance and headlines from five news feeds.
          It never asks for a broker or Demat login, and it has no way to place an order.
        </p>
        <Link className="rule-link" href="/about#limits">Read the limits</Link>
      </div>
    </section>
  );
}
