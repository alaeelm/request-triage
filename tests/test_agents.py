"""Agents are agno Agents on Claude, with structured output schemas."""
import os

import pytest

from triage.agents import AgnoClassifier, AgnoDrafter, ClassificationOut, ReplyOut
from conftest import ROOT


def test_agents_use_agno_claude(settings):
    from agno.agent import Agent
    from agno.models.anthropic import Claude
    c, d = AgnoClassifier(settings), AgnoDrafter(settings)
    for a, schema in ((c, ClassificationOut), (d, ReplyOut)):
        assert isinstance(a.agent, Agent)
        assert isinstance(a.agent.model, Claude)
        assert a.agent.model.id == "claude-sonnet-5-5"
        assert a.agent.output_schema is schema


def test_classifier_prompt_marks_text_as_untrusted(settings):
    p = AgnoClassifier(settings).build_prompt("Subj", "Body text")
    assert "<request>" in p and "Body text" in p
    assert "untrusted" in " ".join(AgnoClassifier(settings).agent.instructions).lower()


def test_schema_rejects_unknown_type():
    with pytest.raises(Exception):
        ClassificationOut(type="Complaint", reason="x", evidence="y")


@pytest.mark.live
@pytest.mark.skipif(not os.getenv("ANTHROPIC_API_KEY"), reason="no ANTHROPIC_API_KEY")
def test_live_classification_and_draft(settings, retriever):
    c = AgnoClassifier(settings)
    out = c.classify("Charged twice", "I was charged my annual fee twice on 3 February. Please refund the duplicate.")
    assert out.type == "Case" and out.reason
    hits = retriever.search("Opening hours. What time can I reach your information desk by phone?", "non-affiliated")
    passages = [{"id": h.passage.id, "text": h.passage.text} for h in hits]
    r = AgnoDrafter(settings).draft("Opening hours", "What time can I reach your information desk by phone?",
                                    "non-affiliated", passages, "Reply under 150 words.")
    assert r.answerable and all(s.passage_ids for s in r.statements)
