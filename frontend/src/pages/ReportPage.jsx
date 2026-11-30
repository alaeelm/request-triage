import { useEffect } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../lib/api.js";
import { useFetch } from "../lib/useFetch.js";
import { PATH_LABEL, STATUS, TYPES, pct } from "../lib/format.js";
import Icon from "../components/Icon.jsx";
import ChartCard from "../components/ChartCard.jsx";
import { FlagChips, GroupChip, StatusChip, TypeChip } from "../components/Chips.jsx";
import { ContributionChart, OutcomeBars, TypeMix } from "../components/Charts.jsx";
import ReplyText from "../components/ReplyText.jsx";
import PassageText from "../components/PassageText.jsx";
import { useRunNav } from "../components/Layout.jsx";

function Weights({ title, w }) {
  return (
    <section className="card card-pad">
      <h3>{title}</h3>
      <table className="compact"><tbody>
        {Object.entries(w).map(([k, v]) => <tr key={k}><td className="mono">{k}</td><td className="right num">{v}</td></tr>)}
      </tbody></table>
    </section>
  );
}

export default function ReportPage() {
  const { id } = useParams();
  const { data: r, error, loading } = useFetch(() => api.report(id), [id]);
  const { setRun } = useRunNav();
  useEffect(() => {
    if (r) setRun({ id: r.run_id, held: r.requests.filter((x) => x.held).length, batch: r.batch.name });
  }, [r, setRun]);
  if (error) return <div className="err">{error.message}</div>;
  if (loading && !r) return <div className="empty">Loading…</div>;
  const total = r.requests.length;

  return (
    <>
      <div className="page-head">
        <div>
          <div className="crumbs"><Link to="/">Runs</Link> / <Link to={`/runs/${r.run_id}`}>Run #{r.run_id}</Link> / Report</div>
          <h1>Run report #{r.run_id}</h1>
          <div className="sub muted">Started {r.started_at} · finished {r.finished_at || "—"} · built from the live records, reviews included</div>
        </div>
        <button className="btn secondary no-print" onClick={() => window.print()}><Icon name="print" size={14} />Print</button>
      </div>

      <h3>Run configuration</h3>
      <div className="grid kpis">
        <section className="card stat"><div className="stat-label">Batch</div><div className="mono" style={{ fontWeight: 600, fontSize: 14 }}>{r.batch.name}</div>
          <div className="stat-foot mono">{r.batch.rows} rows · sha256 {r.batch.sha256.slice(0, 12)}…</div></section>
        <section className="card stat"><div className="stat-label">Classification threshold</div><div className="stat-value">{r.thresholds.classification}</div></section>
        <section className="card stat"><div className="stat-label">Reply threshold</div><div className="stat-value">{r.thresholds.reply}</div></section>
        <section className="card stat"><div className="stat-label">Model</div><div className="mono" style={{ fontWeight: 600, fontSize: 14 }}>{r.model}</div>
          <div className="stat-foot">Proposes types, reasons and reply statements. It never scores.</div></section>
      </div>

      <div className="grid charts">
        <section className="card span-6">
          <div className="card-head"><h2>Approved content used</h2></div>
          <div className="card-body table-wrap">
            <table className="compact"><thead><tr><th>File</th><th>Audience</th><th>SHA-256</th></tr></thead><tbody>
              {r.knowledge_base.map((f) => <tr key={f.name}><td><div className="mono">{f.name}</div><div className="faint" style={{ fontSize: 12 }}>{f.title}</div></td>
                <td>{f.audience}</td><td className="mono faint">{f.sha256.slice(0, 12)}…</td></tr>)}
            </tbody></table>
          </div>
        </section>
        <div className="span-6 grid" style={{ gridTemplateColumns: "1fr 1fr", alignContent: "start" }}>
          <Weights title="Classification weights" w={r.classification_weights} />
          <Weights title="Reply weights" w={r.reply_weights} />
        </div>
        <ChartCard className="span-6" title="Type mix"
          table={{ columns: ["Type", "Requests", "Share"], rows: Object.entries(r.summary.by_type).map(([t, v]) => [t, v, `${pct(v, total)}%`]) }}>
          <TypeMix byType={r.summary.by_type} total={total} />
          <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(110px, 1fr))", marginTop: 18, gap: 10 }}>
            {Object.entries(PATH_LABEL).map(([k, label]) => (
              <div key={k} style={{ background: "var(--surface-2)", borderRadius: 10, padding: "10px 12px" }}>
                <div className="faint" style={{ fontSize: 12 }}>{label}</div>
                <div style={{ fontSize: 20, fontWeight: 640 }}>{r.summary.by_path[k] || 0}</div>
              </div>
            ))}
          </div>
        </ChartCard>
        <ChartCard className="span-6" title="Outcomes"
          table={{ columns: ["Status", "Requests"], rows: Object.entries(r.summary.by_status).map(([s, v]) => [STATUS[s]?.label || s, v]) }}>
          <OutcomeBars byStatus={r.summary.by_status} />
        </ChartCard>
      </div>

      <h3 style={{ marginTop: 8 }}>Requests</h3>
      <section className="card">
        {r.requests.map((q) => (
          <details key={q.record_id} className="report-req" id={q.request_id} open={q.held || undefined}>
            <summary>
              <Icon name="chevron" className="chev" />
              <span className="mono" style={{ fontWeight: 650 }}>{q.request_id}</span>
              <span style={{ fontWeight: 560 }}>{q.subject}</span>
              <GroupChip group={q.group} /><TypeChip type={q.type} /><StatusChip status={q.status} /><FlagChips flags={q.flags} />
              <span className="faint num" style={{ marginLeft: "auto", fontSize: 12.5 }}>
                class. {q.cls_score ?? "—"}{q.reply_score !== null && q.reply_score !== undefined ? ` · reply ${q.reply_score}` : ""}
              </span>
            </summary>
            <div className="body">
              <div className="stack" style={{ gap: 12 }}>
                <div className="quote" style={{ fontSize: 14 }}>{q.description}</div>
                <dl className="kv">
                  <dt>Type</dt><dd>{q.type || "—"} · <i>{q.type_source_label}</i></dd>
                  <dt>Reason</dt><dd>{q.reason || "—"}</dd>
                  <dt>Path</dt><dd>{PATH_LABEL[q.path] || q.path}</dd>
                  <dt>Status</dt><dd>{STATUS[q.status]?.label || q.status}{q.held ? " (held)" : ""}</dd>
                  {q.hold_reason && <><dt>Held because</dt><dd>{q.hold_reason}</dd></>}
                  {q.closed_reason && <><dt>Rejected because</dt><dd>{q.closed_reason}</dd></>}
                  {q.flagged_segments?.length > 0 && <><dt>Ignored text</dt><dd className="mono" style={{ color: "var(--critical-ink)" }}>{q.flagged_segments.join(" · ")}</dd></>}
                  {q.handoff && <><dt>Hand-off</dt><dd>{q.handoff.team}: {q.handoff.summary}</dd></>}
                </dl>
                {q.type === "Inquiry" && q.path === "reply_drafting" && (
                  q.not_covered ? (
                    <div className="banner warning" style={{ margin: 0 }}><Icon name="alert" size={16} /><div><b>Not covered by approved content.</b> No reply, no passage.</div></div>
                  ) : q.reply_text ? (
                    <>
                      <ReplyText text={q.reply_text} />
                      <div className="stack" style={{ gap: 6 }}>
                        {q.passages.map((p) => <div key={p.id} className="passage" style={{ padding: "8px 12px" }}>
                          <div className="passage-head" style={{ marginBottom: 2 }}><span className="passage-n">{p.n}</span><b style={{ fontSize: 13 }}>{p.heading}</b><span className="mono faint">{p.id}</span></div>
                          <PassageText text={p.text} style={{ fontSize: 12.5 }} /></div>)}
                      </div>
                    </>
                  ) : null
                )}
              </div>
              <div className="stack" style={{ gap: 16 }}>
                {q.cls_breakdown && <div><h3>Classification score</h3><ContributionChart breakdown={q.cls_breakdown} total={q.cls_score} threshold={r.thresholds.classification} /></div>}
                {q.reply_breakdown && <div><h3>Reply score</h3><ContributionChart breakdown={q.reply_breakdown} total={q.reply_score} threshold={r.thresholds.reply} /></div>}
              </div>
            </div>
          </details>
        ))}
      </section>
    </>
  );
}
