import type Lenis from "lenis";
import { useEffect, useRef, useState } from "react";

export const scroller: { lenis?: Lenis } = {};

/** Bring an element under the top bar, through the smooth scroller when it is running. */
export function bring(el: HTMLElement, immediate = false) {
  scroller.lenis?.resize(); // on a page that just appeared it still has the old page's height, and would stop there
  if (scroller.lenis) scroller.lenis.scrollTo(el, { offset: -100, immediate, force: immediate });
  else el.scrollIntoView({ block: "start" });
}

export const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** True while the element is on screen. */
export function useOnScreen<T extends Element>(margin = "0px") {
  const ref = useRef<T>(null);
  const [on, setOn] = useState(false);
  useEffect(() => {
    if (!ref.current) return;
    const io = new IntersectionObserver(([e]) => setOn(e.isIntersecting), { rootMargin: margin });
    io.observe(ref.current);
    return () => io.disconnect();
  }, [margin]);
  return [ref, on] as const;
}
