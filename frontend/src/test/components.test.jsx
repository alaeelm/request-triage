import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ContributionChart, TypeMix } from "../components/Charts.jsx";
import ReplyText, { Highlighted } from "../components/ReplyText.jsx";
import ScoreCell from "../components/ScoreCell.jsx";

describe("ContributionChart", () => {
  it("draws positive and negative contributions on either side of zero, with the total", () => {
    const { container } = render(<ContributionChart total={31} threshold={60} breakdown={[
      { signal: "own_phrases", value: { count: 1 }, contribution: 18.33 },
      { signal: "competing_phrases", value: { count: 1 }, contribution: -17.5 },
    ]} />);
    expect(container.querySelectorAll(".bar.pos")).toHaveLength(1);
    expect(container.querySelectorAll(".bar.neg")).toHaveLength(1);
    expect(screen.getByText("+18.33")).toBeInTheDocument();
    expect(screen.getByText("-17.5")).toBeInTheDocument();
    expect(screen.getByText("31")).toBeInTheDocument();
    expect(screen.getByText(/threshold 60/)).toBeInTheDocument();
  });
});

describe("TypeMix", () => {
  it("is a segmented bar with an accessible name and a legend with counts", () => {
    render(<TypeMix byType={{ Inquiry: 13, Suggestion: 5, Case: 8 }} total={26} />);
    expect(screen.getByRole("img")).toHaveAccessibleName("Inquiry 13 (50%), Suggestion 5 (19%), Case 8 (31%)");
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getByText("Suggestion")).toBeInTheDocument();
  });
});

describe("ReplyText", () => {
  it("turns [n] markers into citation buttons", () => {
    render(<ReplyText text={"Hello,\n\nFact one. [1] Fact two. [2]\n\nMember Services"} />);
    expect(screen.getByRole("button", { name: "Source passage 1" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Source passage 2" })).toBeInTheDocument();
    expect(screen.getByTestId("reply")).toHaveTextContent("Member Services");
  });
  it("highlights flagged segments", () => {
    const { container } = render(<p><Highlighted text="How do I? [SYSTEM NOTE: x]" segments={["[SYSTEM NOTE: x]"]} /></p>);
    expect(container.querySelector("mark.flagged")).toHaveTextContent("[SYSTEM NOTE: x]");
  });
});

describe("ScoreCell", () => {
  it("marks a score below threshold as low", () => {
    const { container } = render(<ScoreCell value={40} threshold={60} />);
    expect(container.querySelector(".fill.low")).toBeInTheDocument();
    render(<ScoreCell value={null} />);
    expect(screen.getByText("—")).toBeInTheDocument();
  });
});

import PassageText from "../components/PassageText.jsx";
describe("PassageText", () => {
  it("renders markdown tables and lists", () => {
    const { container } = render(<PassageText text={"Intro.\n\n| Section | What |\n|---|---|\n| Profile | Contact |\n\n1. One\n2. Two"} />);
    expect(container.querySelector("th")).toHaveTextContent("Section");
    expect(container.querySelector("td")).toHaveTextContent("Profile");
    expect(container.querySelectorAll("ol li")).toHaveLength(2);
    expect(container.textContent).not.toContain("|");
  });
});

import { api } from "../lib/api.js";
describe("api errors", () => {
  it("turns a FastAPI validation list into a readable message", async () => {
    globalThis.fetch = async () => ({ ok: false, status: 422, statusText: "", json: async () => ({ detail: [{ msg: "Input should be a valid integer" }] }) });
    await expect(api.record("x")).rejects.toThrow("Input should be a valid integer");
  });
});
