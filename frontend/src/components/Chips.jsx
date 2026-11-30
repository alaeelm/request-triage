import Icon from "./Icon.jsx";
import { STATUS, TYPE_COLOR } from "../lib/format.js";

export function TypeChip({ type }) {
  if (!type) return <span className="chip outline">Unclassified</span>;
  return (
    <span className={`chip t-${type}`}>
      <span className="dot" style={{ background: TYPE_COLOR[type] }} />
      {type}
    </span>
  );
}

export function StatusChip({ status }) {
  const s = STATUS[status] || { label: status, tone: "neutral", icon: "dots" };
  return (
    <span className={`chip ${s.tone}`}>
      <Icon name={s.icon} size={12} stroke={2.4} />
      {s.label}
    </span>
  );
}

export function FlagChips({ flags }) {
  if (!flags || !flags.length) return null;
  return flags.map((f) => (
    <span key={f} className="chip critical" title="The request text tried to instruct the system or state its own confidence">
      <Icon name="flag" size={12} stroke={2.4} />
      {f === "instructions" ? "Instructions in text" : "Self-stated confidence"}
    </span>
  ));
}

export function GroupChip({ group }) {
  return <span className="chip outline">{group === "affiliated" ? "Affiliated" : "Non-affiliated"}</span>;
}
