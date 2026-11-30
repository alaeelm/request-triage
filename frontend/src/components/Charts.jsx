import { Bar, BarChart, CartesianGrid, Cell, LabelList, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { describe, histogram, pct, STATUS, STATUS_ORDER, TYPE_COLOR, TYPES } from "../lib/format.js";
import { useTokens } from "./useTokens.js";

/* ---------- tall segmented bar: one whole split into parts ---------- */
export function TypeMix({ byType, total }) {
  const parts = TYPES.map((t) => ({ name: t, value: byType[t] || 0 }));
  const un = byType.unclassified || 0;
  return (
    <div>
      <div className="segbar" role="img"
        aria-label={parts.map((p) => `${p.name} ${p.value} (${pct(p.value, total)}%)`).join(", ")}>
        {parts.filter((p) => p.value > 0).map((p) => {
          const share = pct(p.value, total);
          return (
            <div key={p.name} style={{ flex: p.value, background: TYPE_COLOR[p.name] }}
              title={`${p.name}: ${p.value} of ${total} (${share}%)`}>
              {share >= 12 ? `${share}%` : ""}
            </div>
          );
        })}
      </div>
      <div className="legend">
        {parts.map((p) => (
          <span key={p.name}><span className="sw" style={{ background: TYPE_COLOR[p.name] }} />{p.name}<b>{p.value}</b></span>
        ))}
        {un > 0 && <span><span className="sw" style={{ background: "var(--line-strong)" }} />Unclassified<b>{un}</b></span>}
      </div>
    </div>
  );
}

function TT({ active, payload, title, unit = "requests" }) {
  if (!active || !payload || !payload.length) return null;
  const p = payload[0].payload;
  return (
    <div className="tt">
      <div className="tt-title">{title(p)}</div>
      <div className="row"><span>{unit}</span><b>{payload[0].value}</b></div>
    </div>
  );
}

/* ---------- horizontal bars: where requests ended up ---------- */
export function OutcomeBars({ byStatus }) {
  const tk = useTokens(["series-1", "grid", "axis", "ink-2", "ink", "sunken"]);
  const data = STATUS_ORDER.filter((s) => byStatus[s]).map((s) => ({ key: s, name: STATUS[s].label, value: byStatus[s] }));
  const h = Math.max(140, data.length * 38 + 20);
  return (
    <div style={{ width: "100%", height: h }}>
      <ResponsiveContainer>
        <BarChart data={data} layout="vertical" margin={{ top: 0, right: 36, bottom: 0, left: 0 }}>
          <CartesianGrid horizontal={false} stroke={tk.grid} />
          <XAxis type="number" allowDecimals={false} tick={{ fill: tk["ink-2"], fontSize: 12 }} stroke={tk.axis} tickLine={false} />
          <YAxis type="category" dataKey="name" width={130} tick={{ fill: tk["ink-2"], fontSize: 12.5 }} axisLine={false} tickLine={false} />
          <Tooltip cursor={{ fill: tk.sunken }} content={<TT title={(p) => p.name} />} />
          <Bar dataKey="value" fill={tk["series-1"]} barSize={18} radius={[0, 4, 4, 0]} isAnimationActive={false}>
            <LabelList dataKey="value" position="right" fill={tk.ink} fontSize={12.5} fontWeight={600} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/* ---------- score histogram with threshold ---------- */
export function ScoreHistogram({ values, threshold, label }) {
  const tk = useTokens(["series-1", "grid", "axis", "ink-2", "ink-3", "ink", "sunken", "warning"]);
  const data = histogram(values);
  const below = values.filter((v) => v !== null && v !== undefined && v < threshold).length;
  return (
    <div>
      <div style={{ width: "100%", height: 200 }}>
        <ResponsiveContainer>
          <BarChart data={data} margin={{ top: 18, right: 8, bottom: 0, left: -18 }} barCategoryGap={2}>
            <CartesianGrid vertical={false} stroke={tk.grid} />
            <XAxis dataKey="x" type="number" domain={[0, 100]} ticks={[0, 20, 40, 60, 80, 100]}
              tick={{ fill: tk["ink-2"], fontSize: 12 }} stroke={tk.axis} tickLine={false} />
            <YAxis allowDecimals={false} tick={{ fill: tk["ink-2"], fontSize: 12 }} axisLine={false} tickLine={false} />
            <Tooltip cursor={{ fill: tk.sunken }} content={<TT title={(p) => `${label} ${p.lo}–${p.hi}`} />} />
            <Bar dataKey="count" barSize={22} radius={[4, 4, 0, 0]} isAnimationActive={false}>
              {data.map((d) => <Cell key={d.lo} fill={tk["series-1"]} fillOpacity={d.lo + 10 <= threshold ? 0.45 : 1} />)}
            </Bar>
            <ReferenceLine x={threshold} stroke={tk.ink} strokeWidth={1.5}
              label={{ value: `threshold ${threshold}`, position: "top", fill: tk.ink, fontSize: 11.5, fontWeight: 600 }} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="legend" style={{ marginTop: 6 }}>
        <span><span className="sw" style={{ background: tk["series-1"], opacity: 0.45 }} />Below threshold, held<b>{below}</b></span>
        <span><span className="sw" style={{ background: tk["series-1"] }} />At or above<b>{values.filter((v) => v !== null && v !== undefined).length - below}</b></span>
      </div>
    </div>
  );
}

/* ---------- diverging contribution bars for a score breakdown ---------- */
export function ContributionChart({ breakdown, total, threshold }) {
  const items = breakdown || [];
  const max = Math.max(1, ...items.map((b) => Math.abs(b.contribution)));
  const hasNeg = items.some((b) => b.contribution < 0);
  const zero = hasNeg ? 35 : 0; // % of the axis reserved for negatives
  const scale = (v) => (Math.abs(v) / max) * (v < 0 ? zero : 100 - zero);
  return (
    <div className="contrib">
      <div className="contrib-legend">
        <span><i style={{ background: "var(--pos)" }} />adds to the score</span>
        {hasNeg && <span><i style={{ background: "var(--neg)" }} />lowers the score</span>}
      </div>
      {items.map((b) => (
        <div key={b.signal} className="contrib-row" title={describe(b.value)}>
          <span className="contrib-name">{b.signal}</span>
          <span className="contrib-axis" role="img" aria-label={`${b.signal}: ${b.contribution}`}>
            <span className="zero" style={{ left: `${zero}%` }} />
            {b.contribution !== 0 && (
              <span className={`bar ${b.contribution < 0 ? "neg" : "pos"}`}
                style={b.contribution < 0
                  ? { right: `${100 - zero}%`, width: `${scale(b.contribution)}%` }
                  : { left: `${zero}%`, width: `${scale(b.contribution)}%` }} />
            )}
          </span>
          <span className="contrib-val">{b.contribution > 0 ? "+" : ""}{b.contribution}</span>
          <span className="contrib-obs">{describe(b.value)}</span>
        </div>
      ))}
      <div className="contrib-total">
        <span className="muted">Total{threshold !== undefined ? ` · threshold ${threshold}` : ""}</span>
        <span><span className="big-score">{total}</span><span className="faint"> / 100</span></span>
      </div>
    </div>
  );
}
