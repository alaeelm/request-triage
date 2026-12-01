/** One cell of a tally strip. Tone colours the figure only when it needs attention. */
export default function StatTile({ label, value, foot, tone = "neutral", share }) {
  return (
    <div className={`stat tone-${tone}`} data-testid={`stat-${label}`}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      {share !== undefined && <div className="meter" aria-hidden="true"><i style={{ width: `${share}%` }} /></div>}
      {foot && <div className="stat-foot">{foot}</div>}
    </div>
  );
}
