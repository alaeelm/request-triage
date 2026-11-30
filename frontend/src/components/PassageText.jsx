/** Render a KB passage: paragraphs, numbered/bulleted lists and markdown tables. */
export default function PassageText({ text, className = "muted", style }) {
  const lines = text.split("\n");
  const blocks = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i].trim();
    if (line.startsWith("|")) {
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) rows.push(lines[i++].trim());
      const cells = rows.filter((r) => !/^\|[\s:|-]+\|$/.test(r)).map((r) => r.replace(/^\||\|$/g, "").split("|").map((c) => c.trim()));
      const [head, ...body] = cells;
      blocks.push(
        <table key={i} className="compact" style={{ margin: "6px 0", fontSize: 12.5 }}>
          <thead><tr>{head.map((c, j) => <th key={j}>{c}</th>)}</tr></thead>
          <tbody>{body.map((r, k) => <tr key={k}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody>
        </table>
      );
    } else if (/^(\d+\.|-)\s/.test(line)) {
      const items = [];
      const ordered = /^\d+\./.test(line);
      while (i < lines.length && /^(\d+\.|-)\s/.test(lines[i].trim())) items.push(lines[i++].trim().replace(/^(\d+\.|-)\s/, ""));
      const L = ordered ? "ol" : "ul";
      blocks.push(<L key={i} style={{ margin: "4px 0", paddingLeft: 20 }}>{items.map((t, k) => <li key={k}>{t}</li>)}</L>);
    } else {
      if (line) blocks.push(<p key={i} style={{ margin: "2px 0" }}>{line}</p>);
      i++;
    }
  }
  return <div className={className} style={{ fontSize: 13.5, ...style }}>{blocks}</div>;
}
