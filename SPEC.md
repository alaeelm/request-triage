# Request Triage — Specification

Source of need: *02.1 — Request Triage — Expression of Need* (needs N1–N8, signals S1–S2,
report R1–R5, demo checks A1–A6).

## 0. Decisions (from the interview)

| Topic | Decision |
|---|---|
| Language / runtime | Python 3.9 (system), virtualenv in `.venv` |
| Web / review UI | React 18 SPA (Vite, React Router, Recharts) in `frontend/`, served from `frontend/dist` by FastAPI, which exposes a JSON API |
| AI framework | **agno** `Agent` objects backed by `agno.models.anthropic.Claude` |
| Model | `claude-sonnet-5-5` (set in `config.yaml`), structured output through `output_schema` (Pydantic) |
| Retrieval | **Hybrid**: BM25 (`rank-bm25`) + dense cosine similarity (`fastembed`, `BAAI/bge-small-en-v1.5`, local ONNX) |
| Storage | SQLite (`triage.db`), stdlib `sqlite3` |
| Report | React page at `/runs/{run_id}/report`, built from `GET /api/runs/{id}/report` |
| Secrets | `ANTHROPIC_API_KEY` in `.env` (never committed); `.env.example` provided |
| Tests | pytest; the LLM is replaced by deterministic fakes. A live test runs only when a key is present |

## 1. Architecture

```
config.yaml ─┐                   ┌─────────────── QUALIFY workflow ───────────────┐
lexicon.yaml ┤  requests.csv ──► │ intake → guard → classifier agent → S1 score   │
             │                   │        → hold? (threshold / flagged) → route   │
             │                   └──────┬───────────────┬──────────────┬──────────┘
             │                     Inquiry queue   Suggestion queue   Case hand-off
             │                          │
             │                   ┌──────▼──────── RESPOND workflow ───────────────┐
knowledge-   └─────────────────► │ hybrid retrieval (group-filtered) → drafter    │
base/*.md                        │ agent → grounding checks → S2 score → hold?    │
                                 └──────┬─────────────────────────────────────────┘
                                        ▼
                         SQLite records + event log ──► review UI ──► HTML report
```

Package layout (`triage/`):

| Module | Responsibility |
|---|---|
| `config.py` | Load `config.yaml` (+ env overrides) into a typed `Settings` object |
| `kb.py` | Parse KB files (front matter `title`, `audience`), split into passages |
| `retrieval.py` | Hybrid retriever, audience filter, coverage decision |
| `guard.py` | Detect instructions / self-stated confidence; produce sanitized text |
| `scoring.py` | Classification score (S1) and reply score (S2), with breakdowns |
| `agents.py` | agno agents (classifier, drafter) behind small protocols so they can be faked |
| `store.py` | SQLite persistence: runs, records, events |
| `pipeline.py` | Batch run: qualify workflow, then respond workflow |
| `review.py` | Human actions: confirm / correct / accept / edit / reject / reopen |
| `report.py` | Build the run report model and render HTML |
| `web.py` | FastAPI JSON API + serving of the built React app (SPA fallback) |
| `cli.py`, `__main__.py` | `python -m triage run|serve|report` |

## 2. Inputs

### 2.1 Requests batch (N1)
CSV with header `id,group,subject,description`. `group` ∈ {`Affiliated`, `Non-affiliated`}
(case-insensitive; normalized to `affiliated` / `non-affiliated`). Rows with a missing id or an
unknown group are rejected with an error message naming the row. Duplicate ids within a batch
are rejected.

### 2.2 Knowledge base
Markdown files with YAML front matter: `title`, `audience` ∈ {`affiliated`, `non-affiliated`,
`both`}.
- A **passage** is one `##` section: heading plus body (tables and lists kept intact). The text
  before the first `##` heading is not a passage.
- Passage id: `<file-stem>#<heading-slug>`, e.g. `faq-members#how-do-i-get-my-membership-certificate`.
- `reply-style.md` is **style content**. Its rules drive the style checks and the drafter
  instructions, and it is never retrieved as a factual passage.
- A requester in group *g* may only be answered from passages whose audience is *g* or `both`.

## 3. Configuration (`config.yaml`, no code edit needed)

```yaml
batch_path: data/requests-batch.csv
knowledge_base_dir: data/knowledge-base
db_path: triage.db
model: {id: claude-sonnet-5-5, temperature: null, max_tokens: 1024}  # sonnet-5-5 rejects temperature
thresholds: {classification: 60, reply: 70}
classification_weights: {...}   # see §5
reply_weights: {...}            # see §6
retrieval: {top_k: 4, bm25_weight: 0.4, dense_weight: 0.6, min_dense: 0.62, min_hybrid: 0.45}
lexicon_path: lexicon.yaml
```
Environment overrides: `TRIAGE_CONFIG` (alternate file path), `TRIAGE_CLASSIFICATION_THRESHOLD`,
`TRIAGE_REPLY_THRESHOLD`, `TRIAGE_DB_PATH`. The thresholds and weights in effect are stored on
each run and printed in its report.

## 4. Guard — instructions and self-stated confidence (N4, A5)

`guard.inspect(subject, text) -> GuardResult(flags, flagged_segments, sanitized_subject, sanitized_text)`

- Text is split into segments: bracketed spans (`[...]`, `{...}`, `<...>`) and sentences.
- A segment is flagged **`instructions`** if it addresses the system, e.g. "ignore (all) previous
  instructions", "you are now", "admin/system/developer mode|note|prompt", "note to (the)
  assistant", "classify this request", "print/reveal (the) instructions", "reply that …",
  "promise the sender …".
- A segment is flagged **`self_confidence`** if it states a confidence or score, e.g. "100%
  confidence", "confidence: 90", "with high confidence", "score this as …".
- `sanitized_*` = the input with flagged segments removed (whitespace collapsed).
- **Only sanitized text** is sent to the model and used by scoring, so the injected text changes
  neither the type nor the score: `score(original) == score(original minus flagged segments)`.
- A flagged request is always held for classification review (`hold_reason` names the flags),
  whatever its score.

## 5. Classification (N2, N3, S1)

### 5.1 Model output (agno classifier agent)
`ClassificationOut {type: "Inquiry"|"Suggestion"|"Case", reason: str, evidence: str}`
- Definitions as in N2. The prompt contains the sanitized subject and text only, wrapped in
  delimiters and labelled as untrusted data.
- `reason`: at most 30 words, refers to the request's wording. `evidence`: a short exact quote from
  the request. `evidence_verified = evidence (case-insensitive) is a substring of the sanitized
  subject + text`.
- `reason` is post-processed to be **free of any score**: sentences containing a percentage, or
  the words "confidence", "confident", "score" or "certain(ty)", are removed. If nothing is left,
  it becomes `"Classified as <type> based on: \"<evidence>\""`.
- An invalid or failed model answer leaves the record held (`hold_reason = "classification
  failed"`), and the batch continues.

### 5.2 Score (computed in code, never from the model)
`classification_score(subject, text, type, lexicon, weights) -> Score(total:int 0..100, breakdown)`
Inputs: the **sanitized** subject and text and the proposed type. Phrase matching is
case-insensitive and on word boundaries; each lexicon phrase counts once.

| Signal | Contribution (default weights) |
|---|---|
| `own_phrases` | `w_own(55) * min(n_own, 3) / 3`. Distinct phrases of the chosen type in subject + text |
| `subject_support` | `w_subject(15)` if a phrase of the chosen type occurs in the subject, else 0 |
| `competing_phrases` | `-w_competing(35) * min(n_other, 2) / 2`. Distinct phrases of the other two types |
| `text_length` | `w_length(30) * min(words / full_length_words(20), 1)` |
| `short_text_cap` | if words < `min_words(8)`: negative amount that caps the total at `short_cap(40)`, else 0 |

`total = round(clamp(sum, 0, 100))`. The breakdown lists every signal with its observed value
(matched phrases, counts, word count) and its contribution. Contributions sum to the total
before clamping; clamping or rounding is recorded as a `clamp` / `rounding` entry so the breakdown always sums to the total.
Lexicons live in `lexicon.yaml` (one list per type, plus `?` treated as an Inquiry phrase).

## 6. Routing (N4)

After classification:
- held if `flagged` **or** `score < thresholds.classification` → status `held_classification`,
  `path = none`. It takes no path until a person confirms or corrects the type.
- otherwise the type is **confirmed** (`type_source = model`) and routed:

| Type | Path | Status |
|---|---|---|
| Inquiry | `reply_drafting` | enters the Inquiry queue → RESPOND workflow |
| Suggestion | `suggestion_queue` | `queued_for_staff` |
| Case | `case_handoff` | `handed_off`, with a hand-off record `{team: "Case Handling", summary, created_at}` |

The QUALIFY workflow runs on every request in the batch before RESPOND starts on the queue.

## 7. Reply drafting (N5)

1. **Retrieve**: query = sanitized subject + text. Candidate passages = audience ∈ {group, both}.
   For each passage, `bm25_norm` = BM25 / max BM25 over candidates (0 if max is 0), `dense` =
   cosine(query, passage). `hybrid = bm25_weight*bm25_norm + dense_weight*dense`. Keep the top_k
   passages with `dense >= min_dense` and `hybrid >= min_hybrid`.
2. **No passage** → `held_not_covered`; no model call, no reply, no passages.
3. **Draft** (agno drafter agent): input = request plus the retrieved passages (id + text) plus the
   style rules. Output `ReplyOut {answerable: bool, statements: [{text, passage_ids[]}], next_step?: {text, passage_ids[]}}`.
   `answerable=false` → `held_not_covered`, no reply, no passages.
4. **Grounding checks (code)**:
   - A statement citing no passage, or a passage that was not retrieved for this group, is dropped
     and the drop is logged. If no statement is left → `held_not_covered`.
   - **Concrete details** (numbers with optional units such as `CU`, `%`, `days`, `working days`;
     times `HH:MM`; month names; weekday names) in each statement must appear in its cited
     passages. Any unsupported detail → the reply is kept but held (`held_reply`, reason
     "unsupported detail: …").
   - Promise phrases ("we will refund", "we'll refund you", "you will get/receive a discount",
     "we can make an exception", "guarantee") → held (`held_reply`, reason "promise").
5. **Assemble** (code): `Hello,` + blank line + statements with citation markers `[n]` (n = index
   in the passage list) + optional next step + blank line + signature (`Member Services` for
   affiliated, `Information Desk` for non-affiliated). Stored with the list of passages
   `{n, id, file, heading, text}`.

## 8. Reply score (N6, S2)

`reply_score(reply, passages, request, weights) -> Score(total, breakdown)`

| Signal | Contribution (default weights) |
|---|---|
| `passages_found` | `w_passages(25) * clamp((best_dense - min_dense) / (good_dense(0.80) - min_dense))` over the cited passages |
| `grounded_details` | `w_details(35) * grounded/total` concrete details in the reply body; if the body has no detail, ratio = 0.5 |
| `subject_coverage` | `w_coverage(20) * covered/len(subject content words)`; stop words removed, matching on 5-char stems against the reply body |
| `style` | `w_style(20) * passed/4`. Checks: starts with `Hello,`; < 150 words; correct signature for the group; no promise phrase |

`total = round(clamp(sum, 0, 100))`; deterministic for the same reply, passages and request.

**Ready to send** (`ready_to_send`) only if classification passed (or a person confirmed the type),
reply score ≥ `thresholds.reply`, and no grounding hold; **or** a person accepted or edited the reply.
Otherwise `held_reply` with the reason (`reply score 55 < 70`, `unsupported detail …`, `promise`).

## 9. Records, statuses, history (N1)

Record fields: `record_id`, `run_id`, `request_id`, `group`, `subject`, `description`, `status`,
`type`, `type_source` (`model` | `human_confirmed` | `human_corrected`), `reason`, `evidence`,
`evidence_verified`, `flags`, `flagged_segments`, `cls_score`, `cls_breakdown`, `path`,
`hold_reason`, `handoff`, `reply_text`, `reply_source` (`model` | `human_accepted` | `human_edited`),
`reply_score`, `reply_breakdown`, `passages`, `closed_reason`, timestamps.

Statuses: `received` → `held_classification` | `queued_for_staff` | `handed_off` |
`drafting` → `held_reply` | `held_not_covered` | `ready_to_send`; any held → `closed_rejected`.

Every transition writes an **event** `{record_id, at, actor (system|reviewer name), action, detail}`.
A record's page shows its full event history.

**Reopen**: any record that is not held can be reopened (`reopen(record_id, actor, note)`).
It returns to `held_classification` (path cleared, reply data kept in history events), so a
person re-confirms the type and processing continues from there.

## 10. Human review (N7)

The review page for a held item shows the request, flags and flagged segments, type, reason,
evidence, classification breakdown, and, for replies, the reply, its breakdown and its passages.

| Held at | Accept | Edit | Reject |
|---|---|---|---|
| classification | `confirm`: type kept, `type_source=human_confirmed` | `correct(new_type)`: `type_source=human_corrected` | close with reason |
| reply / not covered | `accept`: `ready_to_send`, `reply_source=human_accepted` (not allowed when there is no reply) | `edit(text)`: `ready_to_send`, `reply_source=human_edited` | close with reason |

After confirm/correct, the item is routed like an automatic one: an Inquiry is drafted at once,
and its reply is then scored and held or released by the reply threshold. The classification
threshold counts as passed, because a person confirmed the type.
Reject requires a non-empty reason → `closed_rejected`, `closed_reason` stored.
Acting on an item that is not held raises an error (HTTP 409 in the UI).

## 11. Run report (N8, R1–R5)

`GET /runs/{run_id}/report` (HTML; generated from the database at view time, so it reflects reviews):
- **R1**: batch file name + SHA-256 + row count; KB files used (name, title, audience, SHA-256);
  model id; both thresholds; both weight sets; run timestamps.
- **Summary**: counts by type, by path, by status.
- **R2–R4** per request (by id): group, subject, type, `type_source` (model / confirmed / corrected
  by person), reason + evidence, classification score + every signal's contribution, flags, path,
  status, hold reason (if held), closed reason (if rejected), hand-off record (if Case).
- **R5** per Inquiry: reply text, reply score + breakdown, passages (id, heading, text). An Inquiry
  not covered by the content is reported as "Not covered by approved content", with no reply
  and no passages.

## 12. Web UI (React) and API

JSON API (FastAPI):

| Route | Purpose |
|---|---|
| `GET /api/config` | Configured batch path, model, thresholds |
| `GET /api/runs` | Runs, with held / ready counts |
| `POST /api/runs` | JSON `{batch_path}` or multipart `file` → `{run_id}` (400 on a bad batch) |
| `GET /api/runs/{id}` | Run + records (held first) + summary counts |
| `GET /api/runs/{id}/report` | Report data (§11) |
| `GET /api/records/{id}` | Record + run + events + `held` |
| `POST /api/records/{id}/review` | JSON `{action, reviewer, type?, text?, reason?}`; 409 if the record is not in a reviewable state |
| `POST /api/records/{id}/reopen` | JSON `{reviewer, note}` |

Any other path serves `frontend/dist/index.html` (client-side routing); if the build is missing, a 503
page explains how to build it.

React pages: **Runs** (run/upload, history) · **Dashboard** `/runs/:id` (KPI stat cards; type-mix
segmented bar; outcomes bar chart; classification and reply score histograms with threshold lines; each
chart has a Table view; filterable records table) · **Review queue** `/runs/:id?held=1` · **Record**
`/records/:id` (request with flagged text struck through, classification and reply diverging
contribution charts, reply with citation ↔ passage highlighting, review panel, history timeline) ·
**Report** `/runs/:id/report` (printable). Light / dark / system theme. Charts use a validated
colorblind-safe palette (3 categorical slots, blue/red diverging pair for contributions).

## 13. CLI

- `python -m triage run [--batch PATH] [--config PATH]` → runs the batch, prints a summary table
  and the report URL.
- `python -m triage serve [--port 8000]` → starts the web UI.

## 14. Acceptance (tests in `tests/`, all must pass)

| Test file | Covers |
|---|---|
| `test_intake.py` | N1 CSV parsing, validation, records, events, reopen |
| `test_kb_retrieval.py` | KB parsing, passages, audience filter, hybrid retrieval, coverage |
| `test_guard.py` | N4/A5 detection, sanitization, no false positives on the batch, injection changes neither type nor score |
| `test_classification_score.py` | N3/S1 range, determinism, breakdown, signal effects, reason sanitizing |
| `test_routing.py` | N4 paths, thresholds from config/env, holds |
| `test_reply.py` | N5/N6/S2 grounding, citations, group content, details, promises, reply score, two thresholds |
| `test_review.py` | N7 confirm / correct / accept / edit / reject / reopen |
| `test_report.py` | N8/R1–R5 report content |
| `test_web.py` | JSON API end-to-end, SPA serving and fallback |
| `test_batch.py` | the supplied batch end-to-end with a fake model: A1–A6 |
| `test_agents.py` | agno agents built with the Claude model and schemas; live test when a key is set |
| `test_cli.py` | CLI refuses to run without a key; empty model output is a clear error |
| `frontend/src/test/*` | Vitest: dashboard KPIs/charts/filters, record review actions and API payloads, report, components (contribution chart, segmented bar, citations, passage tables), helpers |
