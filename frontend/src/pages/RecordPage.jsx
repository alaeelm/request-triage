import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../lib/api.js";
import { useFetch } from "../lib/useFetch.js";
import { useReviewer } from "../lib/useTheme.js";
import { describe, EVENT_LABEL, PATH_LABEL, TYPE_SOURCE, TYPES } from "../lib/format.js";
import Icon from "../components/Icon.jsx";
import { FlagChips, GroupChip, StatusChip, TypeChip } from "../components/Chips.jsx";
import { ContributionChart } from "../components/Charts.jsx";
import ReplyText, { Highlighted } from "../components/ReplyText.jsx";
import PassageText from "../components/PassageText.jsx";
import { useRunNav } from "../components/Layout.jsx";

const HUMAN = new Set(["type_confirmed", "type_corrected", "reply_accepted", "reply_edited", "rejected", "reopened"]);

export default function RecordPage() {
  const { id } = useParams();
  const { data, error, loading, setData } = useFetch(() => api.record(id), [id]);
  const { run: navRun, setRun } = useRunNav();
  const [active, setActive] = useState(null);

  useEffect(() => {
    if (data && (!navRun || navRun.id !== data.run.run_id)) {
      api.run(data.run.run_id).then((r) => setRun({ id: r.run.run_id, held: r.held, batch: r.run.batch_name })).catch(() => {});
    }
  }, [data, navRun, setRun]);

  if (error) return <div className="err">{error.message}</div>;
  if (loading && !data) return <div className="empty">Loading…</div>;
  const { record: q, run, events, held } = data;
  const th = run.thresholds;
  const onChange = (payload) => {
    setData(payload);
    api.run(run.run_id).then((r) => setRun({ id: r.run.run_id, held: r.held, batch: r.run.batch_name })).catch(() => {});
  };

  return (
    <>
      <div className="page-head">
        <div>
          <div className="crumbs"><Link to="/">Runs</Link> / <Link to={`/runs/${run.run_id}`}>Run #{run.run_id}</Link> / {q.request_id}</div>
          <h1><span className="mono" style={{ fontSize: 20 }}>{q.request_id}</span> · {q.subject}</h1>
          <div className="sub"><GroupChip group={q.group} /><TypeChip type={q.type} /><StatusChip status={q.status} /><FlagChips flags={q.flags} />
            <span className="chip outline">{PATH_LABEL[q.path] || q.path}</span></div>
        </div>
      </div>

      {q.hold_reason && (
        <div className="banner warning"><Icon name="alert" size={18} /><div><b>Held for a person.</b> {q.hold_reason}</div></div>
      )}
      {q.closed_reason && (
        <div className="banner critical"><Icon name="x" size={18} /><div><b>Rejected.</b> {q.closed_reason}</div></div>
      )}
      {q.status === "ready_to_send" && (
        <div className="banner good"><Icon name="check" size={18} /><div><b>Ready to send.</b> {q.reply_source === "model" ? "Both scores passed their thresholds." : q.reply_source === "human_edited" ? "Edited by a person." : "Accepted by a person."}</div></div>
      )}

      <div className="record-grid">
        <div className="stack">
          <section className="card card-pad">
            <h3>Request</h3>
            <div className="quote"><Highlighted text={q.description} segments={q.flagged_segments} /></div>
            {q.flagged_segments?.length > 0 && (
              <p className="faint" style={{ fontSize: 12.5, margin: "10px 0 0" }}>
                Struck-through text tried to instruct the system. It was removed before classification and scoring.
              </p>
            )}
          </section>

          <section className="card">
            <div className="card-head"><div><h2>Classification</h2><div className="hint">The model proposes the type and reason · code computes the score</div></div></div>
            <div className="card-body">
              <dl className="kv" style={{ marginTop: 0 }}>
                <dt>Type</dt><dd><TypeChip type={q.type} /> <span className="muted" style={{ marginLeft: 6 }}>{TYPE_SOURCE[q.type_source] || "Not confirmed yet"}</span></dd>
                <dt>Reason</dt><dd>{q.reason || "—"}</dd>
                {q.evidence && <><dt>Evidence</dt><dd>“{q.evidence}” <span className={q.evidence_verified ? "chip good" : "chip warning"} style={{ marginLeft: 4 }}>
                  <Icon name={q.evidence_verified ? "check" : "alert"} size={11} stroke={2.5} />{q.evidence_verified ? "found in text" : "not verbatim"}</span></dd></>}
              </dl>
              {q.cls_breakdown && <div style={{ marginTop: 18 }}><ContributionChart breakdown={q.cls_breakdown} total={q.cls_score} threshold={th.classification} /></div>}
            </div>
          </section>

          {q.handoff && (
            <section className="card card-pad">
              <h3>Hand-off record</h3>
              <dl className="kv"><dt>Team</dt><dd>{q.handoff.team}</dd><dt>Created</dt><dd className="faint">{q.handoff.created_at}</dd><dt>Summary</dt><dd>{q.handoff.summary}</dd></dl>
            </section>
          )}

          {q.path === "reply_drafting" && (
            <section className="card">
              <div className="card-head"><div><h2>Reply</h2><div className="hint">Drafted from approved passages only · every sentence cites its source</div></div>
                {q.reply_source && <span className="chip outline">{q.reply_source.replace("_", " ")}</span>}</div>
              <div className="card-body">
                {q.reply_text ? (
                  <>
                    <ReplyText text={q.reply_text} active={active} onCite={setActive} />
                    {q.passages?.length > 0 && (
                      <>
                        <h3 style={{ marginTop: 20 }}>Passages</h3>
                        <div className="stack" style={{ gap: 8 }}>
                          {q.passages.map((p) => (
                            <div key={p.id} id={`passage-${p.n}`} className={`passage ${active === p.n ? "on" : ""}`}
                              onMouseEnter={() => setActive(p.n)} onMouseLeave={() => setActive(null)}>
                              <div className="passage-head"><span className="passage-n">{p.n}</span><b>{p.heading}</b>
                                <span className="mono faint">{p.id}</span>
                                {p.dense !== undefined && <span className="faint" style={{ marginLeft: "auto", fontSize: 12 }}>similarity {p.dense.toFixed(2)}</span>}</div>
                              <PassageText text={p.text} />
                            </div>
                          ))}
                        </div>
                      </>
                    )}
                    {q.reply_breakdown && (
                      <>
                        <h3 style={{ marginTop: 20 }}>Reply score</h3>
                        <ContributionChart breakdown={q.reply_breakdown} total={q.reply_score} threshold={th.reply} />
                      </>
                    )}
                  </>
                ) : q.status === "held_not_covered" ? (
                  <div className="banner warning" style={{ margin: 0 }}><Icon name="alert" size={18} />
                    <div><b>Not covered by approved content.</b> No reply was generated, and no passage was used.</div></div>
                ) : <div className="faint">No reply yet.</div>}
              </div>
            </section>
          )}

          <section className="card card-pad">
            <h3>History</h3>
            <ol className="timeline">
              {events.map((e) => (
                <li key={e.event_id}>
                  <span className={`node ${HUMAN.has(e.action) ? "human" : e.action === "held" || e.action === "flagged" ? "hold" : ""}`} />
                  <div>
                    <div><span className="what">{EVENT_LABEL[e.action] || e.action}</span> <span className="faint">· {e.actor}</span></div>
                    <div className="when">{e.at}</div>
                    {e.detail !== null && e.detail !== undefined && <div className="detail">{describe(e.detail)}</div>}
                  </div>
                </li>
              ))}
            </ol>
          </section>
        </div>

        <div className="sticky"><ReviewPanel q={q} held={held} onChange={onChange} /></div>
      </div>
    </>
  );
}

function ReviewPanel({ q, held, onChange }) {
  const [reviewer, setReviewer] = useReviewer();
  const [newType, setNewType] = useState(q.type || "Inquiry");
  const [text, setText] = useState("");
  const [reason, setReason] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const sig = q.group === "affiliated" ? "Member Services" : "Information Desk";

  useEffect(() => {
    setNewType(q.type || "Inquiry");
    setText(q.reply_text || `Hello,\n\n\n\n${sig}`);
    setReason(""); setErr(null);
  }, [q.record_id, q.status, q.type, q.reply_text, sig]);

  const act = async (fn) => {
    if (!reviewer.trim()) { setErr("Enter your name first: every decision is logged."); return; }
    setBusy(true); setErr(null);
    try { onChange(await fn()); } catch (e) { setErr(e.message); } finally { setBusy(false); }
  };
  const review = (payload) => act(() => api.review(q.record_id, { reviewer, ...payload }));

  return (
    <section className="card" aria-label="Review">
      <div className="card-head" style={{ paddingBottom: 4 }}><h2>{held ? "Review" : "Actions"}</h2>
        {held && <span className="chip warning"><Icon name="alert" size={11} stroke={2.5} />Needs a person</span>}</div>
      <div className="review-section">
        <div className="field">
          <label htmlFor="reviewer">Your name</label>
          <input id="reviewer" className="input" value={reviewer} onChange={(e) => setReviewer(e.target.value)} placeholder="e.g. Alex" />
        </div>
      </div>

      {q.status === "held_classification" && (
        <div className="review-section">
          <h3 style={{ margin: 0 }}>Confirm the type</h3>
          <p className="muted" style={{ margin: 0, fontSize: 13 }}>Nothing moves until a person confirms or corrects it.</p>
          <div className="seg" role="radiogroup" aria-label="Type">
            {TYPES.map((t) => <button key={t} className={newType === t ? "on" : ""} onClick={() => setNewType(t)}>{t}</button>)}
          </div>
          {newType === q.type
            ? <button className="btn block" disabled={busy} onClick={() => review({ action: "confirm" })}><Icon name="check" size={14} />Confirm {q.type}</button>
            : <button className="btn block" disabled={busy} onClick={() => review({ action: "correct", type: newType })}><Icon name="check" size={14} />Correct to {newType}</button>}
        </div>
      )}

      {(q.status === "held_reply" || q.status === "held_not_covered") && (
        <div className="review-section">
          <h3 style={{ margin: 0 }}>Reply</h3>
          {q.reply_text && <button className="btn block" disabled={busy} onClick={() => review({ action: "accept" })}><Icon name="check" size={14} />Accept reply as drafted</button>}
          <div className="field">
            <label htmlFor="edit">{q.reply_text ? "Or edit it" : "Write a reply"}</label>
            <textarea id="edit" className="textarea" value={text} onChange={(e) => setText(e.target.value)} />
          </div>
          <button className="btn secondary block" disabled={busy || !text.trim()} onClick={() => review({ action: "edit", text })}>Save edited reply</button>
        </div>
      )}

      {held && (
        <div className="review-section">
          <h3 style={{ margin: 0 }}>Reject</h3>
          <input className="input" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Reason (required)" aria-label="Reject reason" />
          <button className="btn danger block" disabled={busy || !reason.trim()} onClick={() => review({ action: "reject", reason })}><Icon name="x" size={14} />Reject and close</button>
        </div>
      )}

      {!held && (
        <div className="review-section">
          <h3 style={{ margin: 0 }}>Reopen</h3>
          <p className="muted" style={{ margin: 0, fontSize: 13 }}>Send it back for review. Its history is kept.</p>
          <input className="input" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note (optional)" aria-label="Reopen note" />
          <button className="btn secondary block" disabled={busy} onClick={() => act(() => api.reopen(q.record_id, { reviewer, note }))}><Icon name="refresh" size={14} />Reopen for review</button>
        </div>
      )}
      {err && <div className="review-section"><div className="err">{err}</div></div>}
    </section>
  );
}
