import { useEffect, useState } from "react";

const KEY = "triage-theme";
function read() {
  try { return localStorage.getItem(KEY) || "system"; } catch { return "system"; }
}

export function useTheme() {
  const [theme, setTheme] = useState(read);
  useEffect(() => {
    const root = document.documentElement;
    if (theme === "system") root.removeAttribute("data-theme");
    else root.setAttribute("data-theme", theme);
    try { localStorage.setItem(KEY, theme); } catch { /* storage unavailable */ }
  }, [theme]);
  return [theme, setTheme];
}

export function useReviewer() {
  const [name, setName] = useState(() => {
    try { return localStorage.getItem("triage-reviewer") || ""; } catch { return ""; }
  });
  const update = (v) => {
    setName(v);
    try { localStorage.setItem("triage-reviewer", v); } catch { /* storage unavailable */ }
  };
  return [name, update];
}
