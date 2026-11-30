/** Render a reply, turning [n] markers into citation buttons linked to passages. */
export default function ReplyText({ text, active, onCite }) {
  const parts = text.split(/(\[\d+\])/g);
  return (
    <div className="reply" data-testid="reply">
      {parts.map((p, i) => {
        const m = p.match(/^\[(\d+)\]$/);
        if (!m) return <span key={i}>{p}</span>;
        const n = Number(m[1]);
        return (
          <button key={i} type="button" className={`cite ${active === n ? "on" : ""}`}
            onMouseEnter={() => onCite?.(n)} onMouseLeave={() => onCite?.(null)} onFocus={() => onCite?.(n)}
            onClick={() => document.getElementById(`passage-${n}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" })}
            aria-label={`Source passage ${n}`}>{n}</button>
        );
      })}
    </div>
  );
}

export function Highlighted({ text, segments }) {
  if (!segments || !segments.length) return text;
  let parts = [text];
  for (const seg of segments) {
    parts = parts.flatMap((p) => {
      if (typeof p !== "string" || !p.includes(seg)) return [p];
      const [a, ...rest] = p.split(seg);
      return [a, { seg }, rest.join(seg)];
    });
  }
  return parts.map((p, i) => (typeof p === "string" ? <span key={i}>{p}</span> :
    <mark key={i} className="flagged" title="Flagged and ignored: never shown to the model, never scored">{p.seg}</mark>));
}
