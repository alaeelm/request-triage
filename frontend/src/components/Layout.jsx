import { createContext, useContext, useState } from "react";
import { NavLink, Link, Outlet, useLocation } from "react-router-dom";
import Icon from "./Icon.jsx";
import { useTheme } from "../lib/useTheme.js";

const RunCtx = createContext({ run: null, setRun: () => {} });
export const useRunNav = () => useContext(RunCtx);

export default function Layout() {
  const [run, setRun] = useState(null); // {id, held, batch}
  const [theme, setTheme] = useTheme();
  const loc = useLocation();
  const heldView = loc.search.includes("held=1");
  return (
    <RunCtx.Provider value={{ run, setRun }}>
      <div className="shell">
        <aside className="sidebar">
          <Link to="/" className="brand">
            <span className="brand-mark"><Icon name="list" size={15} stroke={2.6} /></span>
            Request Triage
          </Link>
          <NavLink to="/" end className="nav-link"><Icon name="play" />Runs</NavLink>
          {run && (
            <>
              <div className="nav-label">Run #{run.id}</div>
              {run.batch && <div className="mono faint" style={{ padding: "0 10px 6px", fontSize: 11.5, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{run.batch}</div>}
              <NavLink to={`/runs/${run.id}`} end className={({ isActive }) => `nav-link ${isActive && !heldView ? "active" : ""}`}>
                <Icon name="grid" />Dashboard
              </NavLink>
              <NavLink to={`/runs/${run.id}?held=1`} className={() => `nav-link ${heldView ? "active" : ""}`}>
                <Icon name="alert" />Review queue{run.held > 0 && <span className="count">{run.held}</span>}
              </NavLink>
              <NavLink to={`/runs/${run.id}/report`} className="nav-link"><Icon name="doc" />Run report</NavLink>
            </>
          )}
          <div className="sidebar-foot">
            <div className="seg" role="radiogroup" aria-label="Theme">
              {[["light", "sun"], ["system", "monitor"], ["dark", "moon"]].map(([t, ic]) => (
                <button key={t} className={theme === t ? "on" : ""} onClick={() => setTheme(t)} title={`${t} theme`} aria-label={`${t} theme`}>
                  <Icon name={ic} size={14} />
                </button>
              ))}
            </div>
          </div>
        </aside>
        <main className="main"><Outlet /></main>
      </div>
    </RunCtx.Provider>
  );
}
