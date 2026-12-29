import { useSyncExternalStore, type AnchorHTMLAttributes, type MouseEvent } from "react";
import { scroller } from "./motion";

/** The few pages of this site need no more than the History API. */
const CHANGED = "stocklab:url";
const subscribe = (fn: () => void) => {
  addEventListener("popstate", fn);
  addEventListener(CHANGED, fn);
  return () => { removeEventListener("popstate", fn); removeEventListener(CHANGED, fn); };
};

export const usePath = () => useSyncExternalStore(subscribe, () => location.pathname.replace(/\/+$/, "") || "/");

export function navigate(to: string) {
  const from = location.pathname;
  history.pushState(null, "", to);
  dispatchEvent(new Event(CHANGED));
  if (location.pathname === from) return;
  if (scroller.lenis) scroller.lenis.scrollTo(0, { immediate: true, force: true });
  else scrollTo(0, 0);
}

/** A value kept in the address, so a view can be shared and survives a reload. */
export function useParam(key: string, fallback: string) {
  const value = useSyncExternalStore(subscribe, () => new URLSearchParams(location.search).get(key)) ?? fallback;
  const set = (next: string) => {
    const q = new URLSearchParams(location.search);
    if (next === fallback) q.delete(key); else q.set(key, next);
    history.replaceState(null, "", `${location.pathname}${q.size ? `?${q}` : ""}`);
    dispatchEvent(new Event(CHANGED));
  };
  return [value, set] as const;
}

const KEPT = "stocklab:symbol";

/** The stock being looked at, shared by every page: from the address, else the last one used. */
export function useSymbol() {
  const inUrl = useSyncExternalStore(subscribe, () => new URLSearchParams(location.search).get("s"));
  const set = (id: string) => {
    keepSymbol(id);
    navigate(`${location.pathname}?s=${encodeURIComponent(id)}`);
  };
  return [inUrl || localStorage.getItem(KEPT) || "RELIANCE", set] as const;
}
export const keepSymbol = (id: string) => localStorage.setItem(KEPT, id);

export function Link({ href, onClick, ...rest }: AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) {
  const go = (e: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(e);
    if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    navigate(href);
  };
  return <a href={href} onClick={go} {...rest} />;
}
