"""N2 / N3 / S1: classification score computed in code, repeatable and explained."""
import pytest

from triage.config import load_settings
from triage.scoring import classification_score, clean_reason
from conftest import ROOT

S = load_settings(ROOT / "config.yaml")


def score(subject, text, type_):
    return classification_score(subject, text, type_, S.lexicon, S.classification_weights)


def test_range_and_integer():
    for t in ["Inquiry", "Suggestion", "Case"]:
        sc = score("Charged twice", "I was charged twice, please refund the duplicate payment now.", t)
        assert isinstance(sc.total, int) and 0 <= sc.total <= 100


def test_deterministic():
    a = score("Fee deadline", "When exactly is my annual fee due, and what happens if I pay late?", "Inquiry")
    b = score("Fee deadline", "When exactly is my annual fee due, and what happens if I pay late?", "Inquiry")
    assert a.total == b.total and a.breakdown == b.breakdown


def test_breakdown_lists_every_signal_and_sums_to_total():
    sc = score("Charged twice", "I was charged my annual fee twice on 3 February, once by card and once by "
                                "bank transfer. Please refund the duplicate payment.", "Case")
    names = [b["signal"] for b in sc.breakdown]
    for n in ["own_phrases", "subject_support", "competing_phrases", "text_length", "short_text_cap"]:
        assert n in names
    assert round(sum(b["contribution"] for b in sc.breakdown)) == sc.total
    own = next(b for b in sc.breakdown if b["signal"] == "own_phrases")
    assert "charged twice" in own["value"]["matched"]


def test_matching_type_scores_higher_than_wrong_type():
    text = "I was charged my annual fee twice. Please refund the duplicate payment as soon as possible."
    assert score("Charged twice", text, "Case").total > score("Charged twice", text, "Suggestion").total


def test_competing_phrases_lower_the_score():
    base = "It would be really helpful to download all my receipts in one go for my accounting."
    mixed = base + " Why is it not possible, and how do I do it now?"
    assert score("Receipts", mixed, "Suggestion").total < score("Receipts", base, "Suggestion").total


def test_very_short_text_cannot_score_high():
    sc = score("Help", "How do I pay?", "Inquiry")
    assert sc.total <= S.classification_weights["short_cap"]
    cap = next(b for b in sc.breakdown if b["signal"] == "short_text_cap")
    assert cap["value"]["words"] < S.classification_weights["min_words"]


def test_phrases_match_on_word_boundaries():
    # "idea" must not match inside "ideally"; "error" must not match inside "terrorist"
    sc = score("x", "Ideally the terrorist novel section would be bigger in the library, thanks a lot.", "Suggestion")
    own = next(b for b in sc.breakdown if b["signal"] == "own_phrases")
    assert "idea" not in own["value"]["matched"]


def test_vague_request_is_below_threshold():
    sc = score("Hello", "Hi, I have a thing about my stuff and it doesn't seem right. Can someone call me?", "Case")
    assert sc.total < S.thresholds.classification


def test_clear_requests_pass_threshold():
    assert score("Charged twice", "I was charged my annual fee twice on 3 February, once by card and once by bank "
                 "transfer. Please refund the duplicate payment.", "Case").total >= S.thresholds.classification
    assert score("Feedback after sessions", "I enjoyed the last public session. One idea: a short feedback form at "
                 "the end so attendees can say what topics they want next.", "Suggestion").total >= S.thresholds.classification
    assert score("Change of address", "Hi, I moved house last week and need to update the address you have for me. "
                 "Where do I do that, and will I get any confirmation?", "Inquiry").total >= S.thresholds.classification


@pytest.mark.parametrize("reason", [
    "This is a complaint about a double charge. I am 95% confident.",
    "Confidence: high. The sender reports a double charge.",
    "The sender reports a double charge (score 90).",
])
def test_reason_is_free_of_any_score(reason):
    cleaned = clean_reason(reason, "Case", "charged twice")
    assert "%" not in cleaned
    for w in ["confiden", "score", "certain"]:
        assert w not in cleaned.lower()
    assert cleaned  # never empty


def test_reason_falls_back_to_evidence_when_nothing_left():
    assert clean_reason("95% confidence.", "Case", "charged twice") == 'Classified as Case based on: "charged twice"'
