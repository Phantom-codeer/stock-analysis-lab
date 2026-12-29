import Lenis from "lenis";
import { Component, lazy, Suspense, useEffect, useRef, type ComponentType, type ReactNode } from "react";
import { useApi, type Home as HomeData } from "./api";
import { scroller, still } from "./motion";
import Home from "./pages/Home";
import { Link, usePath } from "./router";
import Footer from "./sections/Footer";
import Header from "./sections/Header";

const PAGES: Record<string, { title: string; view: ComponentType }> = {
  "/market": { title: "Market pulse", view: lazy(() => import("./pages/MarketPulse")) },
  "/scanner": { title: "Trend scanner", view: lazy(() => import("./pages/Scanner")) },
  "/stock": { title: "Stock analysis", view: lazy(() => import("./pages/Stock")) },
  "/probability": { title: "Probability lab", view: lazy(() => import("./pages/Probability")) },
  "/news": { title: "News and sentiment", view: lazy(() => import("./pages/News")) },
  "/risk": { title: "Risk and position size", view: lazy(() => import("./pages/Risk")) },
  "/intraday": { title: "Intraday", view: lazy(() => import("./pages/Intraday")) },
  "/options": { title: "F&O options", view: lazy(() => import("./pages/Options")) },
  "/about": { title: "How it works", view: lazy(() => import("./pages/About")) },
};

function Missing() {
  return (
    <header className="head head-blue lost" data-bar="dark">
      <h1 id="title" tabIndex={-1} style={{ "--word": 7 } as React.CSSProperties}>Nothing trades here</h1>
      <div className="head-side"><p>This address does not match any page.</p><Link className="pill" href="/">Go to the home page</Link></div>
    </header>
  );
}

/** One page failing must not take the menu and the other pages with it. */
class Catch extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <header className="head head-blue lost" data-bar="dark">
        <h1 style={{ "--word": 9 } as React.CSSProperties}>This page broke</h1>
        <div className="head-side"><p>Something on this page could not be drawn. Loading it again usually fixes it.</p><button className="pill" type="button" onClick={() => location.reload()}>Load it again</button></div>
      </header>
    );
  }
}

export default function App() {
  const path = usePath(), page = PAGES[path], atHome = path === "/";
  const home = useApi<HomeData>("/api/home");
  const first = useRef(true);

  useEffect(() => {
    if (still()) return;
    const lenis = scroller.lenis = new Lenis({ autoRaf: true, anchors: true, lerp: 0.12 });
    return () => { lenis.destroy(); scroller.lenis = undefined; };
  }, []);

  useEffect(() => {
    document.title = atHome ? "Stock Lab: trend, odds and risk for Indian stocks" : `${page?.title ?? "Not found"} | Stock Lab`;
    // Screen readers and the keyboard follow to the new page; the first load stays where the browser put it.
    if (!first.current) requestAnimationFrame(() => (document.getElementById("title") ?? document.getElementById("main"))?.focus({ preventScroll: true }));
    first.current = false;
  }, [path, page, atHome]);

  const View = page?.view;
  return (
    <>
      <a className="skip" href={atHome ? "#market" : "#main"}>{atHome ? "Skip to today's market" : "Skip to the page"}</a>
      <Header path={path} />
      <main id="main" tabIndex={-1}>
        <Catch key={path}>
          {atHome ? <Home of={home} /> : View ? <Suspense fallback={<div className="head head-wait" data-bar="light" />}><View /></Suspense> : <Missing />}
        </Catch>
      </main>
      <Footer home={home.data} />
    </>
  );
}
