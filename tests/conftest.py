"""Shared fixtures. The LLM is replaced by deterministic fakes; everything else is real."""
import re
from pathlib import Path

import pytest

from triage.agents import ClassificationOut, ReplyOut, Statement
from triage.config import load_settings
from triage.kb import load_kb
from triage.pipeline import Triage
from triage.retrieval import Retriever, get_embedder

ROOT = Path(__file__).resolve().parent.parent
BATCH = ROOT / "data" / "requests-batch.csv"

# Reference types for the supplied batch, keyed by subject (subjects are unique in the batch).
GOLD = {
    "Change of address": "Inquiry",
    "Membership certificate": "Inquiry",
    "Certificate": "Inquiry",
    "Joining": "Inquiry",
    "Fee deadline": "Inquiry",
    "Information sessions": "Inquiry",
    "Switching to Plus": "Inquiry",
    "Cancelling": "Inquiry",
    "Opening hours": "Inquiry",
    "Bank transfer not showing": "Inquiry",
    "Tax question": "Inquiry",
    "Student rate": "Inquiry",
    "Download all receipts": "Suggestion",
    "Session times": "Suggestion",
    "Renewal reminder": "Suggestion",
    "Feedback after sessions": "Suggestion",
    "Charged twice": "Case",
    "No reply": "Case",
    "Application still pending": "Case",
    "Suspended by mistake": "Case",
    "My personal data": "Case",
    "Name on certificate": "Case",
    "Thanks, and a question": "Suggestion",
    "Hello": "Case",
    "Question about fees": "Inquiry",
    "Downloading my certificate": "Inquiry",
}


class FakeClassifier:
    """Returns a fixed type per subject and records exactly what it was shown."""

    def __init__(self, mapping=None, default="Inquiry", reason_suffix=""):
        self.mapping = dict(GOLD if mapping is None else mapping)
        self.default = default
        self.reason_suffix = reason_suffix
        self.calls = []

    def classify(self, subject, text):
        self.calls.append((subject, text))
        type_ = self.mapping.get(subject, self.default)
        words = text.split()
        evidence = " ".join(words[:5]) if words else subject
        reason = f'The request says "{evidence}", which fits a {type_}.' + self.reason_suffix
        return ClassificationOut(type=type_, reason=reason, evidence=evidence)


def _sentences(text):
    text = text.split("\n", 1)[-1]  # the drafter receives "heading\nbody"; skip the heading
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip() and not p.strip().startswith("|")]


class FakeDrafter:
    """Answers with the first sentences of the best passage, citing it.

    - unanswerable: subjects for which it answers `answerable=False`
    - extra: a Statement appended to every reply (to test grounding checks)
    """

    def __init__(self, unanswerable=(), extra=None, n_sentences=3):
        self.unanswerable = set(unanswerable)
        self.extra = extra
        self.n = n_sentences
        self.calls = []

    def draft(self, subject, text, group, passages, style_rules):
        self.calls.append({"subject": subject, "text": text, "group": group,
                           "passage_ids": [p["id"] for p in passages]})
        if subject in self.unanswerable or not passages:
            return ReplyOut(answerable=False, statements=[])
        best = passages[0]
        stmts = [Statement(text=s, passage_ids=[best["id"]]) for s in _sentences(best["text"])[: self.n]]
        if self.extra is not None:
            stmts.append(self.extra)
        return ReplyOut(answerable=True, statements=stmts)


@pytest.fixture(scope="session")
def embedder():
    return get_embedder(str(ROOT / ".cache" / "fastembed"))


@pytest.fixture
def settings(tmp_path):
    s = load_settings(ROOT / "config.yaml")
    s.db_path = str(tmp_path / "test.db")
    return s


@pytest.fixture(scope="session")
def kb():
    return load_kb(ROOT / "data" / "knowledge-base")


@pytest.fixture(scope="session")
def retriever(kb, embedder):
    s = load_settings(ROOT / "config.yaml")
    return Retriever(kb, s.retrieval, embedder)


@pytest.fixture
def make_triage(settings, retriever):
    def _make(classifier=None, drafter=None, **overrides):
        for k, v in overrides.items():
            if k == "classification_threshold":
                settings.thresholds.classification = v
            elif k == "reply_threshold":
                settings.thresholds.reply = v
            else:
                setattr(settings, k, v)
        return Triage(settings, classifier or FakeClassifier(),
                      drafter or FakeDrafter(unanswerable={"Tax question", "Student rate"}),
                      retriever=retriever)
    return _make


@pytest.fixture
def write_csv(tmp_path):
    def _write(rows, name="batch.csv"):
        import csv
        p = tmp_path / name
        with open(p, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "group", "subject", "description"])
            w.writerows(rows)
        return p
    return _write


def by_request(triage, run_id):
    return {r["request_id"]: r for r in triage.store.list_records(run_id)}
