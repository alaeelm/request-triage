import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../lib/api.js";
import { useFetch } from "../lib/useFetch.js";
import { isHeld, pct, PATH_LABEL, STATUS, TYPES } from "../lib/format.js";
import Icon from "../components/Icon.jsx";
import StatTile from "../components/StatTile.jsx";
import ChartCard from "../components/ChartCard.jsx";
import ScoreCell from "../components/ScoreCell.jsx";
import { FlagChips, GroupChip, StatusChip, TypeChip } from "../components/Chips.jsx";
import { flowLinks, OutcomeBars, ScoreHistogram, TriageFlow, TypeMix } from "../components/Charts.jsx";
import { useRunNav } from "../components/Layout.jsx";

export default function Dashboard() {
  const { id } = useParams();
  const nav = useNavigate();
  const [params, setParams] = useSearchParams();
  const { setRun } = useRunNav();
  const { data, error, loading } = useFetch(() => api.run(id), [id]);
  const [q, setQ] = useState("");
  const [type, setType] = useState("all");
  const [status, setStatus] = useState("all");
  const heldOnly = params.get("held") === "1";
  const tableRef = useRef(null);
  const pick = ({ type: t, status: st }) => {
    setType(t || "all"); setStatus(st || "all"); setQ("");
    if (heldOnly) setParams({});
    const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    tableRef.current?.scrollIntoView?.({ behavior: still ? "auto" : "smooth", block: "start" });
  };

  useEffect(() => {
    if (data) setRun({ id: data.run.run_id, held: data.held, batch: data.run.batch_name });
  }, [data, setRun]);

  const rows = useMemo(() => {
    if (!data) return [];
    const needle = q.trim().toLowerCase();
    return data.records.filter((r) =>
      (!heldOnly || isHeld(r.status)) &&
      (type === "all" || r.type === type) &&
      (status === "all" || r.status === status) &&
      (!needle || `${r.request_id} ${r.subject} ${r.description}`.toLowerCase().includes(needle)));
  }, [data, q, type, status, heldOnly]);

  if (error) return <div className="err">{error.message}</div>;
  if (loading && !data) return <div className="empty">Loading…</div>;
  const { run, records, summary } = data;
  const th = run.thresholds;
  const total = records.length;
  const n = (s) => summary.by_status[s] || 0;
  const ready = n("ready_to_send");
  const routedAuto = records.filter((r) => r.type_source === "model").length;
  const inquiries = records.filter((r) => r.path === "reply_drafting");
  const clsScores = records.map((r) => r.cls_score);
  const replyScores = records.map((r) => r.reply_score).filter((v) => v !== null && v !== undefined);
  const flagged = records.filter((r) => r.flags && r.flags.length).length;
  const statuses = Object.keys(summary.by_status);
  const flow = flowLinks(records);

  return (
    <>
      <div className="page-head">
        <div>
          <div className="crumbs"><Link to="/">Runs</Link> / Run #{run.run_id}</div>
          <h1>{heldOnly ? "Review queue" : "Dashboard"}</h1>
          <div className="sub">
            <span className="chip outline mono">{run.batch_name}</span>
            <span className="chip outline">{run.model}</span>
            <span className="chip outline">Classification ≥ {th.classification}</span>
            <span className="chip outline">Reply ≥ {th.reply}</span>
          </div>
        </div>
        <Link className="btn secondary" to={`/runs/${run.run_id}/report`}><Icon name="doc" size={14} />Run report</Link>
      </div>

      {!heldOnly && (
        <>
          <ChartCard title="Triage flow" hint="Each request's type, and where it ended up. Select a type or an outcome to list those requests."
            table={{ columns: ["Type", ...flow.statuses.map((s) => STATUS[s]?.label || s)],
              rows: flow.types.map((t) => [t === "unclassified" ? "Unclassified" : t,
                ...flow.statuses.map((s) => flow.links.find((l) => l.type === t && l.status === s)?.count || 0)]) }}
            className="flow-card">
            <TriageFlow records={records} onPick={pick} />
          </ChartCard>

          <section className="card tally" aria-label="Run totals">
            <StatTile label="Requests" value={total} foot={`${summary.by_group.affiliated || 0} affiliated, ${summary.by_group["non-affiliated"] || 0} non-affiliated`} />
            <StatTile label="Auto-confirmed" value={`${pct(routedAuto, total)}%`} share={pct(routedAuto, total)}
              foot={`${routedAuto} of ${total} passed the classification threshold`} />
            <StatTile label="Held for review" value={data.held} tone={data.held ? "warning" : "neutral"}
              foot={`${n("held_classification")} type, ${n("held_reply")} reply, ${n("held_not_covered")} not covered`} />
            <StatTile label="Replies ready" value={ready} share={pct(ready, inquiries.length)}
              foot={`${ready} of ${inquiries.length} Inquiries on the reply path`} />
            <StatTile label="Handed off / queued" value={`${n("handed_off")} / ${n("queued_for_staff")}`}
              foot="Cases to Case Handling, Suggestions to staff" />
            <StatTile label="Flagged" value={flagged} tone={flagged ? "warning" : "neutral"}
              foot="Text instructing the system, ignored and held" />
          </section>

          <div className="grid charts">
            <ChartCard className="span-7" title="Type mix" hint="Proposed by the model, confirmed by score or by a person"
              table={{ columns: ["Type", "Requests", "Share"], rows: [...TYPES, "unclassified"].filter((t) => summary.by_type[t]).map((t) => [t, summary.by_type[t], `${pct(summary.by_type[t], total)}%`]) }}>
              <TypeMix byType={summary.by_type} total={total} />
              <div className="paths">
                {Object.entries(PATH_LABEL).filter(([k]) => k !== "none").map(([k, label]) => (
                  <div key={k}><div className="label">{label}</div><div className="value">{summary.by_path[k] || 0}</div></div>
                ))}
              </div>
              <div style={{ marginTop: 16 }}>
                <div className="faint" style={{ fontSize: 12.5, marginBottom: 6 }}>How each type was confirmed</div>
                <div className="legend">
                  {[["model", "Auto-confirmed by score"], ["human_confirmed", "Confirmed by a person"], ["human_corrected", "Corrected by a person"], [null, "Waiting for a person"]].map(([k, label]) => (
                    <span key={label}>{label}<b>{records.filter((r) => (r.type_source || null) === k && (k !== null || r.status !== "closed_rejected")).length}</b></span>
                  ))}
                </div>
              </div>
            </ChartCard>
            <ChartCard className="span-5" title="Outcomes" hint="Where every request ended up"
              table={{ columns: ["Status", "Requests"], rows: statuses.map((s) => [STATUS[s]?.label || s, summary.by_status[s]]) }}>
              <OutcomeBars byStatus={summary.by_status} />
            </ChartCard>
            <ChartCard className="span-6" title="Classification scores" hint={`Computed in code from the request text · ${total} requests`}
              table={{ columns: ["Request", "Type", "Score"], rows: records.map((r) => [r.request_id, r.type || "—", r.cls_score ?? "—"]) }}>
              <ScoreHistogram values={clsScores} threshold={th.classification} label="Score" />
            </ChartCard>
            <ChartCard className="span-6" title="Reply scores" hint={`Computed in code from the reply and its passages · ${replyScores.length} replies`}
              table={{ columns: ["Request", "Reply score", "Status"], rows: records.filter((r) => r.reply_score !== null && r.reply_score !== undefined).map((r) => [r.request_id, r.reply_score, STATUS[r.status]?.label]) }}>
              <ScoreHistogram values={replyScores} threshold={th.reply} label="Score" />
            </ChartCard>
          </div>
        </>
      )}

      <section className="card" ref={tableRef} style={{ scrollMarginTop: 16 }}>
        <div className="toolbar">
          <input className="input grow" placeholder="Search by ID, subject or text" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search" />
          <select className="select" value={type} onChange={(e) => setType(e.target.value)} aria-label="Type filter">
            <option value="all">All types</option>{TYPES.map((t) => <option key={t}>{t}</option>)}
          </select>
          <select className="select" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status filter">
            <option value="all">All statuses</option>
            {statuses.map((s) => <option key={s} value={s}>{STATUS[s]?.label || s}</option>)}
          </select>
          <label className="switch">
            <input type="checkbox" checked={heldOnly} onChange={(e) => setParams(e.target.checked ? { held: "1" } : {})} />
            Held only
          </label>
          <span className="faint" style={{ marginLeft: "auto", fontSize: 12.5 }}>{rows.length} of {total}</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Request</th><th>Subject</th><th>Type</th><th>Classification</th><th>Path</th><th>Reply</th><th>Status</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.record_id} className="clickable" tabIndex={0} onClick={() => nav(`/records/${r.record_id}`)}
                  onKeyDown={(e) => { if (e.key === "Enter") nav(`/records/${r.record_id}`); }}>
                  <td><div className="mono" style={{ fontWeight: 600 }}>{r.request_id}</div><GroupChip group={r.group} /></td>
                  <td style={{ maxWidth: 300 }}>
                    <div style={{ fontWeight: 560 }}>{r.subject}</div>
                    <div className="faint" style={{ fontSize: 12.5, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{r.description}</div>
                  </td>
                  <td><div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}><TypeChip type={r.type} /><FlagChips flags={r.flags} /></div></td>
                  <td><ScoreCell value={r.cls_score} threshold={th.classification} /></td>
                  <td className="muted" style={{ fontSize: 13, whiteSpace: "nowrap" }}>{PATH_LABEL[r.path] || r.path}</td>
                  <td><ScoreCell value={r.reply_score} threshold={th.reply} /></td>
                  <td><StatusChip status={r.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
          {!rows.length && <div className="empty">{heldOnly ? "Nothing waiting for review." : "No request matches these filters."}</div>}
        </div>
      </section>
    </>
  );
}
