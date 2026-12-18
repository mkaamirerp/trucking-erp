import { useContext, useEffect, useRef } from "react";
import { UNSAFE_NavigationContext } from "react-router-dom";

const MESSAGE = "You have unsaved changes. Leave this page and lose them?";

/**
 * Warn before leaving a page with unsaved changes: tab close/refresh, any in-app link or navigate(), and the browser Back button.
 * The app uses BrowserRouter (no data router), so useBlocker is not available; this wraps the router's own navigator instead.
 * Call `allowLeave()` right before a navigation that is meant to go ahead (after a successful Save).
 */
export function useUnsavedWarning(dirty: boolean, message: string = MESSAGE) {
  const { navigator } = useContext(UNSAFE_NavigationContext);
  const guard = useRef({ dirty, allow: false });
  const trapped = useRef(false);
  guard.current.dirty = dirty;

  useEffect(() => {
    if (dirty && !trapped.current) {
      window.history.pushState(window.history.state, "", window.location.href);
      trapped.current = true;
    }
  }, [dirty]);

  useEffect(() => {
    const blocked = () => guard.current.dirty && !guard.current.allow && !window.confirm(message);

    const onUnload = (e: BeforeUnloadEvent) => {
      if (guard.current.dirty && !guard.current.allow) {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", onUnload);

    const nav = navigator as unknown as { push: (...a: unknown[]) => void; replace: (...a: unknown[]) => void };
    const { push, replace } = nav;
    nav.push = (...a: unknown[]) => { if (!blocked()) push.apply(navigator, a); };
    nav.replace = (...a: unknown[]) => { if (!blocked()) replace.apply(navigator, a); };

    // Browser Back. The router handles popstate before this code can stop it, so Back is intercepted with a "trap" entry instead:
    // once the form is dirty one extra history entry for the same page is pushed, so Back first lands on this same page.
    const onPop = () => {
      if (!trapped.current) return;
      trapped.current = false;
      if (guard.current.dirty && !guard.current.allow) {
        if (window.confirm(message)) { guard.current.allow = true; window.history.go(-1); }
        else { window.history.pushState(window.history.state, "", window.location.href); trapped.current = true; }
      } else {
        window.history.go(-1); // nothing to lose any more: carry on back
      }
    };
    window.addEventListener("popstate", onPop);

    return () => {
      window.removeEventListener("beforeunload", onUnload);
      window.removeEventListener("popstate", onPop);
      nav.push = push;
      nav.replace = replace;
    };
  }, [navigator, message]);

  return { allowLeave: () => { guard.current.allow = true; } };
}
