"""N7: a person can accept, edit or reject held items; accepted/edited items continue; rejected close."""
import pytest

from triage.review import ReviewError
from conftest import FakeClassifier, FakeDrafter, by_request

VAGUE = ["H1", "Non-affiliated", "Hello", "Hi, I have a thing about my stuff and it doesn't seem right. Can someone call me?"]
FEES = ["F1", "Non-affiliated", "Joining", "I'm thinking of joining as an individual. What are the steps, how long "
        "until I hear back, and what does it cost?"]
TAX = ["T1", "Non-affiliated", "Tax question", "Is the membership fee tax-deductible if I join as an individual? I "
       "need to know before I apply."]


def _run(t, write_csv, rows):
    return by_request(t, t.run_batch(write_csv(rows)))


def test_confirm_routes_held_classification(make_triage, write_csv):
    t = make_triage()
    h = _run(t, write_csv, [VAGUE])["H1"]
    assert h["status"] == "held_classification"
    t.confirm(h["record_id"], reviewer="alex")
    r = t.store.get_record(h["record_id"])
    assert r["type"] == "Case" and r["type_source"] == "human_confirmed"
    assert r["path"] == "case_handoff" and r["status"] == "handed_off"


def test_correct_type_to_inquiry_drafts_reply(make_triage, write_csv):
    t = make_triage(classifier=FakeClassifier({"Joining": "Suggestion"}), classification_threshold=100)
    f = _run(t, write_csv, [FEES])["F1"]
    assert f["status"] == "held_classification" and f["type"] == "Suggestion"
    t.correct(f["record_id"], "Inquiry", reviewer="alex")
    r = t.store.get_record(f["record_id"])
    assert r["type_source"] == "human_corrected" and r["path"] == "reply_drafting"
    assert r["reply_text"] and r["status"] in {"ready_to_send", "held_reply"}


def test_correct_changes_type(make_triage, write_csv):
    t = make_triage()
    h = _run(t, write_csv, [VAGUE])["H1"]
    t.correct(h["record_id"], "Suggestion", reviewer="alex")
    r = t.store.get_record(h["record_id"])
    assert r["type"] == "Suggestion" and r["status"] == "queued_for_staff"


def test_reject_needs_reason_and_closes(make_triage, write_csv):
    t = make_triage()
    h = _run(t, write_csv, [VAGUE])["H1"]
    with pytest.raises(ReviewError):
        t.reject(h["record_id"], reason="  ", reviewer="alex")
    t.reject(h["record_id"], reason="Spam", reviewer="alex")
    r = t.store.get_record(h["record_id"])
    assert r["status"] == "closed_rejected" and r["closed_reason"] == "Spam"


def test_accept_and_edit_held_reply(make_triage, write_csv):
    t = make_triage(reply_threshold=101)
    f = _run(t, write_csv, [FEES])["F1"]
    assert f["status"] == "held_reply"
    t.accept(f["record_id"], reviewer="alex")
    r = t.store.get_record(f["record_id"])
    assert r["status"] == "ready_to_send" and r["reply_source"] == "human_accepted"

    t2 = make_triage(reply_threshold=101)
    f2 = by_request(t2, t2.run_batch(write_csv([FEES], "b2.csv")))["F1"]
    t2.edit(f2["record_id"], "Hello,\n\nPlease apply online.\n\nInformation Desk", reviewer="sam")
    r2 = t2.store.get_record(f2["record_id"])
    assert r2["status"] == "ready_to_send" and r2["reply_source"] == "human_edited"
    assert "apply online" in r2["reply_text"]


def test_not_covered_can_be_written_by_person_but_not_accepted(make_triage, write_csv):
    t = make_triage(drafter=FakeDrafter(unanswerable={"Tax question"}))
    r = _run(t, write_csv, [TAX])["T1"]
    assert r["status"] == "held_not_covered"
    with pytest.raises(ReviewError):
        t.accept(r["record_id"], reviewer="alex")
    t.edit(r["record_id"], "Hello,\n\nWe cannot advise on tax.\n\nInformation Desk", reviewer="alex")
    assert t.store.get_record(r["record_id"])["status"] == "ready_to_send"


def test_cannot_review_item_that_is_not_held(make_triage, write_csv):
    t = make_triage()
    c = _run(t, write_csv, [["C1", "Affiliated", "Charged twice", "I was charged my annual fee twice on 3 "
                             "February, once by card and once by bank transfer. Please refund the duplicate payment."]])["C1"]
    assert c["status"] == "handed_off"
    for fn in (lambda: t.confirm(c["record_id"], reviewer="a"), lambda: t.accept(c["record_id"], reviewer="a"),
               lambda: t.reject(c["record_id"], reason="x", reviewer="a")):
        with pytest.raises(ReviewError):
            fn()


def test_review_actions_are_logged(make_triage, write_csv):
    t = make_triage()
    h = _run(t, write_csv, [VAGUE])["H1"]
    t.confirm(h["record_id"], reviewer="alex")
    ev = t.store.events(h["record_id"])
    assert any(e["action"] == "type_confirmed" and e["actor"] == "alex" for e in ev)


def test_reopen_after_reply(make_triage, write_csv):
    t = make_triage(reply_threshold=0)
    f = _run(t, write_csv, [FEES])["F1"]
    assert f["status"] == "ready_to_send"
    t.reopen(f["record_id"], reviewer="alex", note="wrong answer")
    r = t.store.get_record(f["record_id"])
    assert r["status"] == "held_classification"
    with pytest.raises(ReviewError):
        t.reopen(r["record_id"], reviewer="alex", note="again")  # already held
