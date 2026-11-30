import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it } from "vitest";
import Layout from "../components/Layout.jsx";
import Dashboard from "../pages/Dashboard.jsx";
import RecordPage from "../pages/RecordPage.jsx";
import ReportPage from "../pages/ReportPage.jsx";
import RunsPage from "../pages/RunsPage.jsx";
import { mockFetch, records, run, runDetail } from "./fixtures.js";

function at(path) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<RunsPage />} />
          <Route path="runs/:id" element={<Dashboard />} />
          <Route path="runs/:id/report" element={<ReportPage />} />
          <Route path="records/:id" element={<RecordPage />} />
        </Route>
      </Routes>
    </MemoryRouter>
  );
}

const recordPayload = (r) => ({ record: r, run, events: [{ event_id: 1, action: "received", actor: "system", at: "t", detail: null }],
  held: r.status.startsWith("held") });

beforeEach(() => { try { localStorage.clear(); } catch { /* ignore */ } });

describe("Dashboard", () => {
  it("shows KPI cards, charts and the records table", async () => {
    mockFetch({ "/api/runs/1": runDetail });
    at("/runs/1");
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(within(screen.getByTestId("stat-Requests")).getByText("3")).toBeInTheDocument();
    expect(within(screen.getByTestId("stat-Held for review")).getByText("1")).toBeInTheDocument();
    expect(within(screen.getByTestId("stat-Replies ready")).getByText("1")).toBeInTheDocument();
    for (const t of ["Type mix", "Outcomes", "Classification scores", "Reply scores"]) expect(screen.getByText(t)).toBeInTheDocument();
    expect(screen.getByText("REQ-024")).toBeInTheDocument();
    expect(screen.getByText("REQ-017")).toBeInTheDocument();
    expect(screen.getAllByText(/Review queue/).length).toBeGreaterThan(0); // sidebar knows the run
  });

  it("filters to held items and by search", async () => {
    mockFetch({ "/api/runs/1": runDetail });
    at("/runs/1?held=1");
    expect(await screen.findByRole("heading", { name: "Review queue" })).toBeInTheDocument();
    expect(screen.getByText("REQ-024")).toBeInTheDocument();
    expect(screen.queryByText("REQ-017")).not.toBeInTheDocument();
    await userEvent.click(screen.getByLabelText("Held only"));
    await userEvent.type(screen.getByLabelText("Search"), "charged");
    expect(screen.getByText("REQ-017")).toBeInTheDocument();
    expect(screen.queryByText("REQ-024")).not.toBeInTheDocument();
  });

  it("chart cards offer a table view", async () => {
    mockFetch({ "/api/runs/1": runDetail });
    at("/runs/1");
    await screen.findByText("Type mix");
    const typeCard = screen.getByText("Type mix").closest("section");
    await userEvent.click(within(typeCard).getByRole("button", { name: "Table" }));
    expect(within(typeCard).getByRole("table")).toHaveTextContent("Case2");
  });
});

describe("Record review", () => {
  it("held classification: needs a name, then confirms the type via the API", async () => {
    const held = records[0];
    const confirmed = { ...held, status: "handed_off", type_source: "human_confirmed", path: "case_handoff", hold_reason: null,
      handoff: { team: "Case Handling", summary: "REQ-024 vague", created_at: "t" } };
    const calls = mockFetch({
      "GET /api/records/10": recordPayload(held),
      "/api/runs/1": runDetail,
      "POST /api/records/10/review": recordPayload(confirmed),
    });
    at("/records/10");
    expect(await screen.findByText(/classification score 26 < threshold 60/)).toBeInTheDocument();
    expect(screen.getByText("own_phrases")).toBeInTheDocument();
    const confirm = screen.getByRole("button", { name: /Confirm Case/ });
    await userEvent.click(confirm);
    expect(screen.getByText(/Enter your name first/)).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Your name"), "Alex");
    await userEvent.click(confirm);
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    const post = calls.find((c) => c.method === "POST");
    expect(post.body).toEqual({ reviewer: "Alex", action: "confirm" });
    expect(await screen.findByText("Hand-off record")).toBeInTheDocument();
  });

  it("choosing another type sends a correction", async () => {
    const calls = mockFetch({ "GET /api/records/10": recordPayload(records[0]), "/api/runs/1": runDetail,
      "POST /api/records/10/review": recordPayload({ ...records[0], status: "queued_for_staff", type: "Suggestion" }) });
    localStorage.setItem("triage-reviewer", "Sam");
    at("/records/10");
    await screen.findByText(/Confirm the type/);
    await userEvent.click(screen.getByRole("button", { name: "Suggestion" }));
    await userEvent.click(screen.getByRole("button", { name: /Correct to Suggestion/ }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST")?.body).toEqual({ reviewer: "Sam", action: "correct", type: "Suggestion" }));
  });

  it("shows a reply with citations, passages and its score; offers reopen when not held", async () => {
    mockFetch({ "GET /api/records/11": recordPayload(records[1]), "/api/runs/1": runDetail });
    at("/records/11");
    expect(await screen.findByRole("button", { name: "Source passage 1" })).toBeInTheDocument();
    expect(screen.getByText("How do I get my membership certificate?")).toBeInTheDocument();
    expect(screen.getByText("grounded_details")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Reopen for review/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Reject and close/ })).not.toBeInTheDocument();
  });

  it("shows API conflicts", async () => {
    mockFetch({ "GET /api/records/10": recordPayload(records[0]), "/api/runs/1": runDetail,
      "POST /api/records/10/review": { __status: 409, __body: { detail: "record REQ-024 is handed_off" } } });
    localStorage.setItem("triage-reviewer", "Sam");
    at("/records/10");
    await userEvent.click(await screen.findByRole("button", { name: /Confirm Case/ }));
    expect(await screen.findByText("record REQ-024 is handed_off")).toBeInTheDocument();
  });

  it("not covered: no reply, write one or reject", async () => {
    const nc = { ...records[1], record_id: 13, status: "held_not_covered", reply_text: null, passages: [], reply_breakdown: null,
      reply_score: null, hold_reason: "not covered by approved content" };
    mockFetch({ "GET /api/records/13": recordPayload(nc), "/api/runs/1": runDetail });
    at("/records/13");
    expect(await screen.findByText(/Not covered by approved content\./)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Accept reply/ })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Write a reply")).toHaveValue("Hello,\n\n\n\nMember Services");
  });
});

describe("Runs and report", () => {
  it("lists runs and starts the configured batch", async () => {
    const calls = mockFetch({
      "/api/config": { batch_path: "/x/data/requests-batch.csv", model: "claude-sonnet-5-5", thresholds: { classification: 60, reply: 70 } },
      "GET /api/runs": [{ ...run, held: 7, ready: 8 }],
      "POST /api/runs": { run_id: 1 },
      "/api/runs/1": runDetail,
    });
    at("/");
    expect(await screen.findByText("requests-batch.csv")).toBeInTheDocument();
    await userEvent.click(await screen.findByRole("button", { name: /Run configured batch/ }));
    await waitFor(() => expect(calls.find((c) => c.method === "POST")?.body).toEqual({ batch_path: "/x/data/requests-batch.csv" }));
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
  });

  it("report shows configuration, weights and each request", async () => {
    mockFetch({ "/api/runs/1/report": {
      run_id: 1, batch: { name: "requests-batch.csv", rows: 3, sha256: "a".repeat(64) }, model: "claude-sonnet-5-5",
      thresholds: run.thresholds, classification_weights: { own: 55 }, reply_weights: { style: 20 },
      knowledge_base: [{ name: "faq-members.md", title: "Member FAQ", audience: "affiliated", sha256: "b".repeat(64) }],
      started_at: "t", finished_at: "t", summary: runDetail.summary,
      requests: records.map((r) => ({ ...r, held: r.status.startsWith("held"), type_source_label: "x",
        not_covered: false })),
    } });
    at("/runs/1/report");
    expect(await screen.findByText("Run report #1")).toBeInTheDocument();
    expect(screen.getByText("faq-members.md")).toBeInTheDocument();
    expect(screen.getByText("own")).toBeInTheDocument();
    for (const r of records) expect(screen.getByText(r.request_id)).toBeInTheDocument();
  });
});
