import { useState } from "react";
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

/* ---------- triage flow: request type → outcome, as ribbons ---------- */
const TONE_COLOR = { good: "var(--good)", warning: "var(--warning)", critical: "var(--critical)", neutral: "var(--ink-3)" };
const FLOW_MIN = 22; // every node keeps room for its label
const FLOW_GAP = 10;

/** Places nodes top to bottom. Ribbon thickness is `unit * count` on both sides, so bands never taper. */
function placeNodes(nodes, unit, height) {
  const used = nodes.reduce((s, n) => s + FLOW_MIN + unit * n.count, 0) + FLOW_GAP * (nodes.length - 1);
  let y = (height - used) / 2;
  return nodes.map((n) => {
    const h = FLOW_MIN + unit * n.count;
    const placed = { ...n, y, h, cursor: y + FLOW_MIN / 2 };
    y += h + FLOW_GAP;
    return placed;
  });
}

export function flowLinks(records) {
  const typeKey = (r) => r.type || "unclassified";
  const types = [...TYPES, "unclassified"].filter((t) => records.some((r) => typeKey(r) === t));
  const extra = [...new Set(records.map((r) => r.status))].filter((s) => !STATUS_ORDER.includes(s));
  const statuses = [...STATUS_ORDER, ...extra].filter((s) => records.some((r) => r.status === s));
  const links = [];
  for (const t of types) for (const s of statuses) {
    const count = records.filter((r) => typeKey(r) === t && r.status === s).length;
    if (count) links.push({ type: t, status: s, count });
  }
  return { types, statuses, links };
}

export function TriageFlow({ records, onPick }) {
  const [hover, setHover] = useState(null); // {side: "type"|"status", key}
  const total = records.length;
  if (!total) return <div className="empty">No requests in this run.</div>;
  const { types, statuses, links } = flowLinks(records);
  const count = (side, key) => links.filter((l) => l[side] === key).reduce((s, l) => s + l.count, 0);
  const H = Math.max(280, Math.max(types.length, statuses.length) * 62);
  const worst = Math.max(types.length, statuses.length);
  const unit = (H - worst * FLOW_MIN - (worst - 1) * FLOW_GAP) / total;

  const left = placeNodes(types.map((k) => ({
    key: k, count: count("type", k),
    label: k === "unclassified" ? "Unclassified" : k,
    color: k === "unclassified" ? "var(--line-strong)" : TYPE_COLOR[k],
  })), unit, H);
  const right = placeNodes(statuses.map((k) => ({
    key: k, count: count("status", k),
    label: STATUS[k]?.label || k,
    color: TONE_COLOR[STATUS[k]?.tone || "neutral"],
  })), unit, H);

  // ribbons: walk each node's links in the order of the opposite column so bands don't cross needlessly
  const L = Object.fromEntries(left.map((n) => [n.key, { ...n }]));
  const R = Object.fromEntries(right.map((n) => [n.key, { ...n }]));
  const ordered = [...links].sort((a, b) => types.indexOf(a.type) - types.indexOf(b.type) || statuses.indexOf(a.status) - statuses.indexOf(b.status));
  const ribbons = ordered.map((l) => {
    const t = unit * l.count;
    const a0 = L[l.type].cursor; L[l.type].cursor += t;
    return { ...l, a0, a1: a0 + t };
  });
  [...ribbons].sort((a, b) => statuses.indexOf(a.status) - statuses.indexOf(b.status) || types.indexOf(a.type) - types.indexOf(b.type))
    .forEach((r) => { const t = r.a1 - r.a0; r.b0 = R[r.status].cursor; R[r.status].cursor += t; r.b1 = r.b0 + t; });

  const lit = (r) => !hover || r[hover.side] === hover.key;
  const litNode = (side, key) => !hover || (hover.side === side ? hover.key === key
    : links.some((l) => l[hover.side] === hover.key && l[side] === key));

  const node = (n, side) => {
    const pickable = !(side === "type" && n.key === "unclassified");
    return (
      <button key={n.key} type="button" className={`flow-node ${litNode(side, n.key) ? "" : "dim"}`} style={{ top: n.y, height: n.h }}
        onMouseEnter={() => setHover({ side, key: n.key })} onMouseLeave={() => setHover(null)}
        onFocus={() => setHover({ side, key: n.key })} onBlur={() => setHover(null)}
        onClick={() => pickable && onPick?.({ [side]: n.key })}
        aria-label={`${n.label}: ${n.count} of ${total}${pickable && onPick ? ". Show these requests" : ""}`}
        title={`${n.label}: ${n.count} of ${total} (${pct(n.count, total)}%)`}>
        <span className="flow-bar" style={{ background: n.color }} />
        <span className="flow-text"><span className="flow-name">{n.label}</span><span className="flow-count">{n.count}</span></span>
      </button>
    );
  };

  return (
    <div>
      <div className="flow" style={{ height: H }}>
        <div className="flow-col left">{left.map((n) => node(n, "type"))}</div>
        <svg viewBox={`0 0 100 ${H}`} preserveAspectRatio="none" height={H} aria-hidden="true">
          {ribbons.map((r) => (
            <path key={`${r.type}-${r.status}`}
              d={`M0,${r.a0} C50,${r.a0} 50,${r.b0} 100,${r.b0} L100,${r.b1} C50,${r.b1} 50,${r.a1} 0,${r.a1} Z`}
              style={{ fill: L[r.type].color, fillOpacity: hover ? (lit(r) ? 0.62 : 0.07) : 0.3 }} />
          ))}
        </svg>
        <div className="flow-col right">{right.map((n) => node(n, "status"))}</div>
      </div>
      <div className="flow-foot"><span>Type</span><span>Where it ended up</span></div>
    </div>
  );
}
