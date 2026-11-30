import { useState } from "react";

/** A card holding a chart, with a Chart/Table switch (the table view is the accessible fallback). */
export default function ChartCard({ title, hint, table, children, className = "" }) {
  const [view, setView] = useState("chart");
  return (
    <section className={`card ${className}`}>
      <div className="card-head">
        <div>
          <h2>{title}</h2>
          {hint && <div className="hint">{hint}</div>}
        </div>
        {table && (
          <div className="seg no-print" role="tablist" aria-label={`${title} view`}>
            <button className={view === "chart" ? "on" : ""} onClick={() => setView("chart")}>Chart</button>
            <button className={view === "table" ? "on" : ""} onClick={() => setView("table")}>Table</button>
          </div>
        )}
      </div>
      <div className="card-body">
        {view === "chart" || !table ? children : (
          <div className="table-wrap">
            <table className="compact">
              <thead><tr>{table.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
              <tbody>{table.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className="num">{v}</td>)}</tr>)}</tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
