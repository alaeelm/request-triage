export const TYPES = ["Inquiry", "Suggestion", "Case"];
export const TYPE_COLOR = { Inquiry: "var(--series-1)", Suggestion: "var(--series-2)", Case: "var(--series-3)" };

export const STATUS = {
  held_classification: { label: "Held · type", tone: "warning", icon: "alert" },
  held_reply: { label: "Held · reply", tone: "warning", icon: "alert" },
  held_not_covered: { label: "Held · not covered", tone: "warning", icon: "alert" },
  ready_to_send: { label: "Ready to send", tone: "good", icon: "check" },
  handed_off: { label: "Handed off", tone: "neutral", icon: "arrow" },
  queued_for_staff: { label: "Queued for staff", tone: "neutral", icon: "inbox" },
  closed_rejected: { label: "Rejected", tone: "critical", icon: "x" },
  drafting: { label: "Drafting", tone: "neutral", icon: "dots" },
  received: { label: "Received", tone: "neutral", icon: "dots" },
};
export const STATUS_ORDER = ["ready_to_send", "handed_off", "queued_for_staff", "held_classification",
  "held_reply", "held_not_covered", "closed_rejected"];

export const PATH_LABEL = { reply_drafting: "Reply drafting", suggestion_queue: "Suggestion queue",
  case_handoff: "Case hand-off", none: "No path yet" };

export const TYPE_SOURCE = { model: "Model, auto-confirmed", human_confirmed: "Confirmed by a person",
  human_corrected: "Corrected by a person" };

export const isHeld = (s) => typeof s === "string" && s.startsWith("held");

export const pct = (n, d) => (d ? Math.round((100 * n) / d) : 0);

/** Bin scores (0-100) into 10-point buckets; 100 joins the last bucket. */
export function histogram(values, width = 10) {
  const bins = [];
  for (let lo = 0; lo < 100; lo += width) bins.push({ lo, hi: lo + width - 1, x: lo + width / 2, count: 0, ids: [] });
  for (const v of values) {
    if (v === null || v === undefined) continue;
    const i = Math.min(Math.floor(v / width), bins.length - 1);
    bins[i].count += 1;
  }
  bins[bins.length - 1].hi = 100;
  return bins;
}

/** Turn an observed-value object into a short human string. */
export function describe(value) {
  if (value === null || value === undefined) return "";
  if (Array.isArray(value)) return value.length ? value.join(", ") : "none";
  if (typeof value === "object") {
    return Object.entries(value)
      .filter(([, v]) => !(Array.isArray(v) && v.length === 0 && false))
      .map(([k, v]) => `${k.replace(/_/g, " ")}: ${Array.isArray(v) ? (v.length ? v.join(", ") : "none") : String(v)}`)
      .join(" · ");
  }
  return String(value);
}

export const EVENT_LABEL = {
  received: "Received", flagged: "Flagged: instructions in text", classified: "Classified", held: "Held for review",
  routed: "Routed", retrieved: "Passages retrieved", reply_drafted: "Reply drafted", ready_to_send: "Ready to send",
  statement_dropped: "Statement dropped (untraceable)", citation_dropped: "Citation dropped",
  type_confirmed: "Type confirmed", type_corrected: "Type corrected", reply_accepted: "Reply accepted",
  reply_edited: "Reply edited", rejected: "Rejected", reopened: "Reopened",
};
