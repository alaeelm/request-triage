import Icon from "./Icon.jsx";

const TONES = {
  neutral: { bg: "var(--sunken)", fg: "var(--ink-2)" },
  good: { bg: "var(--good-soft)", fg: "var(--good-ink)" },
  warning: { bg: "var(--warning-soft)", fg: "var(--warning-ink)" },
  accent: { bg: "var(--accent-soft)", fg: "var(--accent)" },
};

export default function StatTile({ label, value, foot, icon, tone = "neutral", share }) {
  const t = TONES[tone];
  return (
    <div className="card stat" data-testid={`stat-${label}`}>
      <div className="stat-label">
        {icon && <span className="stat-icon" style={{ background: t.bg, color: t.fg }}><Icon name={icon} size={13} stroke={2.3} /></span>}
        {label}
      </div>
      <div className="stat-value">{value}</div>
      {share !== undefined && <div className="meter" aria-hidden="true"><i style={{ width: `${share}%` }} /></div>}
      {foot && <div className="stat-foot">{foot}</div>}
    </div>
  );
}
