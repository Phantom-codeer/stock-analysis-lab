import { useEffect, useRef, useState } from "react";
import type { Home } from "../api";
import { still } from "../motion";

const WORDS = ["buy.", "sell.", "hold."];

export default function Hero({ home }: { home: Home | null }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [word, setWord] = useState(0);
  const candles = home?.nifty.candles;

  useEffect(() => {
    if (still()) return;
    const id = setInterval(() => setWord((w) => (w + 1) % WORDS.length), 2600);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (!candles || !canvas.current) return;
    let stop: (() => void) | undefined, gone = false;
    import("../candle-scene").then(({ mountCandles }) => {
      if (!gone && canvas.current) stop = mountCandles(canvas.current, candles, still());
    }).catch(() => { /* no WebGL: the lit ground stays as the picture */ });
    return () => { gone = true; stop?.(); };
  }, [candles]);

  return (
    <section className="hero" id="top" data-bar="dark">
      <canvas ref={canvas} className="hero-canvas" aria-hidden="true" />
      <div className="hero-copy">
        <h1>
          <span className="sr">Know the odds before you buy, sell or hold</span>
          <span aria-hidden="true">Know the odds<br />before you{" "}
            <span className="swap">
              {WORDS.map((w, i) => <span key={w} data-state={i === word ? "in" : i === (word + 2) % 3 ? "out" : "wait"}>{w}</span>)}
            </span>
          </span>
        </h1>
        <p>Analysis for NSE and BSE stocks: trend, tested probabilities, position size, intraday and F&amp;O.</p>
        <a className="pill" href="#check">Check a stock</a>
      </div>
    </section>
  );
}
