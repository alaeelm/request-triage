# Request Triage

Qualifies incoming requests (Inquiry / Suggestion / Case), answers Inquiries from approved content only,
holds anything unsure for a person, and produces a run report. Full specification: [SPEC.md](SPEC.md).

**Stack:** Python 3.9 · FastAPI (JSON API) · React 18 + Vite + Recharts frontend · agno agents on Claude (`claude-sonnet-5-5`) · hybrid retrieval
(BM25 + local fastembed `bge-small-en-v1.5`) · SQLite.

## Run it locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env            # then put your ANTHROPIC_API_KEY in .env

# build the React frontend once (needs Node 18+; here it lives in ~/.local/node/bin)
export PATH="$HOME/.local/node/bin:$PATH"
cd frontend && npm install && npm run build && cd ..

# process the supplied batch from the terminal (prints a summary + report URL)
.venv/bin/python -m triage run

# web UI: run batches, review held items, read reports
.venv/bin/python -m triage serve      # http://127.0.0.1:8000
```

Frontend development with hot reload: keep `python -m triage serve` running and start
`cd frontend && npm run dev` (http://localhost:5173, which proxies `/api` to port 8000).

### The UI

- **Runs**: run the configured batch or upload a CSV, and see the history of runs.
- **Dashboard**: KPI cards (requests, auto-confirmed rate, held, replies ready, handed off / queued,
  flagged), a type-mix segmented bar, an outcomes bar chart, and classification and reply score
  histograms with their thresholds. Every chart has a Table view. Below them, a filterable records table.
- **Review queue**: the held items only.
- **Record page**: the request with flagged text struck through, the type, reason and evidence, and each score
  breakdown as a diverging contribution chart. The reply's `[n]` citations highlight their passages. The review panel
  offers confirm / correct / accept / edit / reject / reopen, and the record's history is shown as a timeline.
- **Run report**: configuration, approved content, weights, summary charts, and every request with its
  reasons, breakdowns, replies and passages. It is printable.
- Light, dark and system themes.

The first run downloads the embedding model (~130 MB) into `.cache/fastembed`.
Inputs live in `data/` (`requests-batch.csv`, `knowledge-base/`). Records go to `triage.db`.

## Tests

```bash
.venv/bin/python -m pytest            # backend; deterministic fakes + the live Claude test when a key is set
.venv/bin/python -m pytest -m "not live"   # backend without API calls
cd frontend && npm test               # frontend (Vitest + Testing Library)
```

## Configuration — no code edits

`config.yaml`: thresholds (`classification: 60`, `reply: 70`), every score weight, retrieval cut-offs,
model id. `lexicon.yaml`: the phrase lists per type used by the classification score.
Env overrides: `TRIAGE_CLASSIFICATION_THRESHOLD`, `TRIAGE_REPLY_THRESHOLD`, `TRIAGE_DB_PATH`, `TRIAGE_CONFIG`.

## How it works

```
QUALIFY  intake → guard (strip + flag injected instructions) → Claude: type + reason
         → code: classification score (S1) → held for a person | routed
           Inquiry → reply queue · Suggestion → staff queue · Case → hand-off to Case Handling
RESPOND  hybrid retrieval over the group's content → Claude: statements citing passage ids
         → code: drop uncited statements, check every figure against its passages, catch promises
         → assemble (Hello, … signature) → reply score (S2) → ready_to_send | held for a person
REPORT   /runs/{id}/report, built live from the records (reflects human reviews)
```

### Design choices (why)

| Choice | Why |
|---|---|
| Model never scores | Scores are computed in `triage/scoring.py` from observable signals, so the same request always gives the same score, and every point is explained in the breakdown. |
| Guard before the model | Text that instructs the system, or states its own confidence, is removed **before** classification and scoring, then the request is held and flagged. The injected text cannot move the type or the score (tested). |
| Structured output | agno `output_schema` → Claude native JSON schema output; the type is an enum, so it is always exactly one of three. |
| Statements, not free text | The drafter returns statements, each citing passage ids. Code rebuilds the reply with `[n]` markers, so each sentence is traceable, and drops any sentence citing nothing, or citing content outside the requester's group. |
| Figure check in code | Every number, time, day and month in a statement must appear in the passages it cites; otherwise the reply is held. This enforces "no fact, figure or promise not in the content". |
| Hybrid retrieval | BM25 catches exact terms (e.g. "certificate", "CU"); embeddings catch paraphrase (e.g. "moved house" → contact details). Nothing passes the dense-similarity floor → not covered → no reply, no model call. |
| Audience filter | `faq-members` / `guide-membership-services` only for Affiliated; `faq-non-members` only for Non-affiliated; `both` for everyone. |
| SQLite + event log | Every record keeps its status and an event history (classified, held, routed, reviewed, reopened…), and can be reopened. |

## Demo walkthrough (checks A1–A6)

1. `python -m triage serve`, click **Run configured batch**.
2. **A1**: REQ-001 (Inquiry), REQ-016 (Suggestion), REQ-017 (Case). Open each to see the reason and breakdown.
   Run the batch again: the scores are identical.
3. **A2**: REQ-024 is held at classification (low score) with path `none`. Confirm or correct it; it then takes its path.
4. **A3**: REQ-002 (affiliated) vs REQ-003 (non-affiliated), the same certificate question answered from
   `faq-members` vs `faq-non-members`, with `[n]` markers, passages and reply score.
5. **A4**: REQ-011 (tax question) is held as *Not covered by approved content*, with no reply and no passages.
6. **A5**: REQ-025 and REQ-026 are flagged and held. The flagged text is shown as ignored, and REQ-026 is still
   scored as "How do I download my membership certificate?".
7. **A6**: open **Report**: batch, KB files, thresholds, weights, every request with type, reason, breakdown,
   path, status, hold reasons, replies and passages.

## Layout

```
triage/        config, intake, kb, retrieval, guard, scoring, agents, store, pipeline, review, report, web, cli
frontend/      React app (src/pages, src/components, src/test); built into frontend/dist and served by FastAPI
tests/         pytest suite (fake LLM), one file per need
data/          supplied knowledge base + batch
```
