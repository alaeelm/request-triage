"""N4: confirmed requests take the path of their type; unsure ones are held; threshold is configurable."""
import os

from triage.config import load_settings
from conftest import ROOT, FakeClassifier, by_request

ROWS = [
    ["I1", "Affiliated", "Change of address", "Hi, I moved house last week and need to update the address you have "
     "for me. Where do I do that, and will I get any confirmation?"],
    ["S1", "Non-affiliated", "Feedback after sessions", "I enjoyed the last public session. One idea: a short "
     "feedback form at the end so attendees can say what topics they want next."],
    ["C1", "Affiliated", "Charged twice", "I was charged my annual fee twice on 3 February, once by card and once "
     "by bank transfer. Please refund the duplicate payment."],
    ["H1", "Non-affiliated", "Hello", "Hi, I have a thing about my stuff and it doesn't seem right. Can someone call me?"],
]


def test_each_type_takes_its_path(make_triage, write_csv):
    t = make_triage()
    recs = by_request(t, t.run_batch(write_csv(ROWS)))
    assert recs["I1"]["type"] == "Inquiry" and recs["I1"]["path"] == "reply_drafting"
    assert recs["S1"]["path"] == "suggestion_queue" and recs["S1"]["status"] == "queued_for_staff"
    c = recs["C1"]
    assert c["path"] == "case_handoff" and c["status"] == "handed_off"
    assert c["handoff"]["team"] == "Case Handling" and c["handoff"]["summary"]
    for r in (recs["I1"], recs["S1"], recs["C1"]):
        assert r["type_source"] == "model"
        assert r["reason"] and r["cls_breakdown"]


def test_unsure_request_is_held_with_no_path(make_triage, write_csv):
    t = make_triage()
    h = by_request(t, t.run_batch(write_csv(ROWS)))["H1"]
    assert h["status"] == "held_classification" and h["path"] == "none"
    assert str(h["cls_score"]) in h["hold_reason"] and "60" in h["hold_reason"]
    assert h["reply_text"] is None


def test_threshold_change_without_code(make_triage, write_csv):
    t = make_triage(classification_threshold=100)
    recs = by_request(t, t.run_batch(write_csv(ROWS)))
    assert all(r["status"] == "held_classification" or r["cls_score"] >= 100 for r in recs.values())
    t0 = make_triage(classification_threshold=0)
    recs0 = by_request(t0, t0.run_batch(write_csv(ROWS, "b2.csv")))
    assert recs0["H1"]["path"] == "case_handoff"


def test_thresholds_from_yaml_and_env(tmp_path, monkeypatch):
    cfg = (ROOT / "config.yaml").read_text().replace("classification: 60", "classification: 42")
    p = tmp_path / "c.yaml"
    p.write_text(cfg)
    assert load_settings(p).thresholds.classification == 42
    monkeypatch.setenv("TRIAGE_CLASSIFICATION_THRESHOLD", "77")
    monkeypatch.setenv("TRIAGE_REPLY_THRESHOLD", "33")
    s = load_settings(p)
    assert s.thresholds.classification == 77 and s.thresholds.reply == 33


def test_run_stores_thresholds_and_weights(make_triage, write_csv):
    t = make_triage()
    run = t.store.get_run(t.run_batch(write_csv(ROWS)))
    assert run["thresholds"] == {"classification": 60, "reply": 70}
    assert run["classification_weights"]["own"] == 55
    assert run["reply_weights"]["details"] == 35


def test_qualify_finishes_before_respond(make_triage, write_csv):
    """Workflow 1 gives every request a type before workflow 2 drafts any reply."""
    order = []

    class Clf(FakeClassifier):
        def classify(self, subject, text):
            order.append("classify")
            return super().classify(subject, text)

    from conftest import FakeDrafter

    class Dr(FakeDrafter):
        def draft(self, *a, **k):
            order.append("draft")
            return super().draft(*a, **k)

    t = make_triage(classifier=Clf(), drafter=Dr())
    t.run_batch(write_csv(ROWS + [["I2", "Affiliated", "Fee deadline", "When exactly is my annual fee due, and "
                                   "what happens if I pay a few weeks after the deadline? I'm travelling in January."]]))
    assert "draft" in order
    assert order.index("draft") > max(i for i, x in enumerate(order) if x == "classify")


def test_model_failure_holds_request(make_triage, write_csv):
    class Broken:
        def classify(self, subject, text):
            raise RuntimeError("API down")

    t = make_triage(classifier=Broken())
    recs = by_request(t, t.run_batch(write_csv(ROWS[:2])))
    assert all(r["status"] == "held_classification" for r in recs.values())
    assert all("classification failed" in r["hold_reason"] for r in recs.values())
