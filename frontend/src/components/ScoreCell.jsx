export default function ScoreCell({ value, threshold }) {
  if (value === null || value === undefined) return <span className="faint">—</span>;
  const low = threshold !== undefined && value < threshold;
  return (
    <span className="score" title={threshold !== undefined ? `Score ${value} · threshold ${threshold}` : `Score ${value}`}>
      <span className="track">
        <span className={`fill ${low ? "low" : ""}`} style={{ width: `${value}%` }} />
        {threshold !== undefined && <span className="tick" style={{ left: `${threshold}%` }} />}
      </span>
      <b>{value}</b>
    </span>
  );
}
