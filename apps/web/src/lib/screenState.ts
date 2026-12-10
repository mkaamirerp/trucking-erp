import { useCallback, useLayoutEffect, useRef, useState } from "react";

const store = new Map<string, unknown>();

/** View state that survives screen switches, not a browser refresh. Never put server data in here. */
export function useScreenState<T>(key: string, initial: T): [T, (v: T | ((p: T) => T)) => void] {
  const [value, setValue] = useState<T>(() => (store.has(key) ? (store.get(key) as T) : initial));
  const set = useCallback(
    (v: T | ((p: T) => T)) => {
      setValue((prev) => {
        const next = typeof v === "function" ? (v as (p: T) => T)(prev) : v;
        store.set(key, next);
        return next;
      });
    },
    [key],
  );
  return [value, set];
}

/** Personal setting kept across refreshes (zoom). */
export function useUserSetting<T>(key: string, initial: T): [T, (v: T) => void] {
  const [value, setValue] = useState<T>(() => {
    try {
      const raw = localStorage.getItem(`truckerp.${key}`);
      return raw ? (JSON.parse(raw) as T) : initial;
    } catch {
      return initial;
    }
  });
  const set = useCallback(
    (v: T) => {
      setValue(v);
      try {
        localStorage.setItem(`truckerp.${key}`, JSON.stringify(v));
      } catch {
        /* ignore */
      }
    },
    [key],
  );
  return [value, set];
}

/** The element that actually scrolls `el`: itself or an ancestor with its own scrollbar, else the page. */
function scrollerOf(el: HTMLElement): Element {
  for (let node: HTMLElement | null = el; node && node !== document.body; node = node.parentElement) {
    const overflowY = window.getComputedStyle(node).overflowY;
    if ((overflowY === "auto" || overflowY === "scroll") && node.scrollHeight > node.clientHeight) return node;
  }
  return document.scrollingElement ?? document.documentElement;
}

/** Keeps a scroll container's position while moving between screens; restores once data is shown. */
export function useScrollMemory(key: string, ref: { current: HTMLElement | null }, ready: boolean): void {
  const restored = useRef(false);
  // Layout effect: the listener is gone before a leaving screen's shorter page can overwrite the position.
  useLayoutEffect(() => {
    const el = ref.current;
    if (!ready || !el) return;
    const storeKey = `${key}.scroll`;
    if (!restored.current) {
      restored.current = true;
      const saved = store.get(storeKey);
      if (typeof saved === "number") scrollerOf(el).scrollTop = saved;
    }
    const save = (event: Event) => {
      const scroller = scrollerOf(el);
      const target = event.target === document ? document.scrollingElement : event.target;
      if (target === scroller) store.set(storeKey, scroller.scrollTop);
    };
    document.addEventListener("scroll", save, true);
    return () => document.removeEventListener("scroll", save, true);
  }, [key, ref, ready]);
}

export function clearScreenState(): void {
  store.clear();
}
