import { useEffect, useState } from "react";

/** Resolve CSS custom properties to concrete colors (Recharts writes SVG attributes). Re-reads on theme change. */
export function useTokens(names) {
  const read = () => {
    const cs = getComputedStyle(document.documentElement);
    return Object.fromEntries(names.map((n) => [n, cs.getPropertyValue(`--${n}`).trim() || "#888"]));
  };
  const [tokens, setTokens] = useState(read);
  useEffect(() => {
    const update = () => setTokens(read());
    const mo = new MutationObserver(update);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    const mq = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
    mq?.addEventListener?.("change", update);
    return () => { mo.disconnect(); mq?.removeEventListener?.("change", update); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return tokens;
}
