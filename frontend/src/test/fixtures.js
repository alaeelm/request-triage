export const run = {
  run_id: 1, batch_name: "requests-batch.csv", model: "claude-sonnet-5-5", batch_rows: 3,
  thresholds: { classification: 60, reply: 70 }, started_at: "2026-11-27 10:00:00 UTC",
};
const bd = [
  { signal: "own_phrases", value: { matched: ["how do i"], count: 1 }, contribution: 18.33 },
  { signal: "competing_phrases", value: { matched: ["still shows"], count: 1 }, contribution: -17.5 },
  { signal: "text_length", value: { words: 20 }, contribution: 30 },
];
export const records = [
  { record_id: 10, request_id: "REQ-024", group: "non-affiliated", subject: "Hello", description: "Hi, I have a thing about my stuff.",
    status: "held_classification", type: "Case", type_source: null, reason: "Vague complaint.", evidence: "doesn't seem right",
    evidence_verified: true, flags: [], flagged_segments: [], cls_score: 26, cls_breakdown: bd, path: "none",
    hold_reason: "classification score 26 < threshold 60", reply_score: null, passages: [] },
  { record_id: 11, request_id: "REQ-002", group: "affiliated", subject: "Membership certificate", description: "How can I get a certificate?",
    status: "ready_to_send", type: "Inquiry", type_source: "model", reason: "Asks how.", evidence: "How can I", evidence_verified: true,
    flags: [], flagged_segments: [], cls_score: 85, cls_breakdown: bd, path: "reply_drafting", hold_reason: null,
    reply_text: "Hello,\n\nIt is available immediately as a download. [1]\n\nMember Services", reply_source: "model", reply_score: 100,
    reply_breakdown: [{ signal: "grounded_details", value: { details: [] }, contribution: 35 }],
    passages: [{ n: 1, id: "faq-members#how-do-i-get-my-membership-certificate", heading: "How do I get my membership certificate?", text: "Open the member area…", dense: 0.83 }] },
  { record_id: 12, request_id: "REQ-017", group: "affiliated", subject: "Charged twice", description: "I was charged twice.",
    status: "handed_off", type: "Case", type_source: "model", reason: "Duplicate charge.", evidence: "charged twice", evidence_verified: true,
    flags: [], flagged_segments: [], cls_score: 100, cls_breakdown: bd, path: "case_handoff", hold_reason: null, reply_score: null, passages: [],
    handoff: { team: "Case Handling", summary: "REQ-017 duplicate", created_at: "x" } },
];
export const runDetail = {
  run, records, held: 1,
  summary: { by_type: { Case: 2, Inquiry: 1 }, by_status: { held_classification: 1, ready_to_send: 1, handed_off: 1 },
    by_path: { none: 1, reply_drafting: 1, case_handoff: 1 }, by_group: { affiliated: 2, "non-affiliated": 1 } },
};

export function mockFetch(routes) {
  const calls = [];
  globalThis.fetch = async (url, opts = {}) => {
    calls.push({ url, method: opts.method || "GET", body: opts.body ? JSON.parse(opts.body) : undefined });
    const key = `${opts.method || "GET"} ${url}`;
    const handler = routes[key] ?? routes[url];
    if (handler === undefined) return { ok: false, status: 404, statusText: "Not Found", json: async () => ({ detail: "not found" }) };
    const out = typeof handler === "function" ? handler(opts) : handler;
    const status = out?.__status || 200;
    return { ok: status < 400, status, statusText: "", json: async () => out?.__body ?? out };
  };
  return calls;
}
