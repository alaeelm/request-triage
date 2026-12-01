import { useRef, useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../lib/api.js";
import { useFetch } from "../lib/useFetch.js";
import Icon from "../components/Icon.jsx";
import { useRunNav } from "../components/Layout.jsx";

export default function RunsPage() {
  const nav = useNavigate();
  const { setRun } = useRunNav();
  const runs = useFetch(() => api.runs(), []);
  const cfg = useFetch(() => api.config(), []);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const fileRef = useRef();
  useEffect(() => { setRun(null); }, [setRun]);

  const go = async (fn, label) => {
    setBusy(label); setError(null);
    try {
      const { run_id } = await fn();
      nav(`/runs/${run_id}`);
    } catch (e) { setError(e.message); } finally { setBusy(null); }
  };

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Runs</h1>
          <div className="sub muted" style={{ maxWidth: "62ch" }}>Sort a batch of member requests, answer what the approved content covers, and hold the rest for a person.</div>
        </div>
      </div>

      <section className="card card-pad" style={{ marginBottom: 16 }}>
        <div className="hero-run">
          <div>
            <h2 style={{ fontSize: 20, marginBottom: 6 }}>Run a batch</h2>
            <p className="muted" style={{ margin: "0 0 14px" }}>
              Each request is classified by <b>{cfg.data?.model || "Claude"}</b>, scored in code, routed,
              and, for Inquiries, answered from the approved content.
            </p>
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
              <button className="btn" disabled={!!busy || !cfg.data} onClick={() => go(() => api.runBatch(cfg.data.batch_path), "batch")}>
                <Icon name="play" size={14} />Run configured batch
              </button>
              <span className="mono faint">{cfg.data?.batch_path?.split("/").slice(-2).join("/")}</span>
            </div>
            {cfg.data && (
              <div style={{ display: "flex", gap: 8, marginTop: 14, flexWrap: "wrap" }}>
                <span className="chip outline">Classification threshold {cfg.data.thresholds.classification}</span>
                <span className="chip outline">Reply threshold {cfg.data.thresholds.reply}</span>
              </div>
            )}
          </div>
          <div>
            <div className="dropzone" onClick={() => fileRef.current?.click()} role="button" tabIndex={0}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileRef.current?.click(); } }}>
              <Icon name="upload" size={20} />
              <div>
                <div style={{ fontWeight: 600, color: "var(--ink)" }}>Upload a CSV</div>
                <div className="faint" style={{ fontSize: 12.5 }}>Columns: id, group, subject, description</div>
              </div>
            </div>
            <input ref={fileRef} type="file" accept=".csv" hidden onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) go(() => api.uploadBatch(f), "upload");
              e.target.value = "";
            }} />
          </div>
        </div>
        {error && <div className="err" style={{ marginTop: 14 }}>{error}</div>}
      </section>

      <section className="card">
        <div className="card-head" style={{ paddingBottom: 14 }}><h2>History</h2></div>
        {runs.loading && !runs.data ? <div className="empty">Loading…</div> :
          runs.data?.length ? (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Run</th><th>Batch</th><th className="right">Requests</th><th className="right">Held</th>
                  <th className="right">Ready</th><th>Thresholds</th><th>Started</th><th /></tr></thead>
                <tbody>
                  {runs.data.map((r) => (
                    <tr key={r.run_id} className="clickable" tabIndex={0} onClick={() => nav(`/runs/${r.run_id}`)}
                      onKeyDown={(e) => { if (e.key === "Enter" && e.target === e.currentTarget) nav(`/runs/${r.run_id}`); }}>
                      <td><b>#{r.run_id}</b></td>
                      <td className="mono">{r.batch_name}</td>
                      <td className="right num">{r.batch_rows}</td>
                      <td className="right num">{r.held > 0 ? <span className="chip warning">{r.held}</span> : 0}</td>
                      <td className="right num">{r.ready}</td>
                      <td className="num">{r.thresholds.classification} / {r.thresholds.reply}</td>
                      <td className="faint">{r.started_at}</td>
                      <td className="right" onClick={(e) => e.stopPropagation()}>
                        <Link className="btn ghost sm" to={`/runs/${r.run_id}/report`}><Icon name="doc" size={13} />Report</Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <div className="empty">No runs yet. Run the configured batch to see the first one here.</div>}
      </section>

      {busy && (
        <div className="overlay" role="alertdialog" aria-live="polite">
          <div className="card">
            <div className="spinner" />
            <h2 style={{ marginBottom: 6 }}>Processing the batch…</h2>
            <p className="muted" style={{ margin: 0 }}>Claude classifies every request, then drafts replies for the
              confirmed Inquiries. This takes a minute or two.</p>
          </div>
        </div>
      )}
    </>
  );
}
