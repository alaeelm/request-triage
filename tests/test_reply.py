"""N5 / N6 / S2: replies from approved, group-appropriate content only; traced; scored in code."""
import re

from triage.agents import Statement
from triage.config import load_settings
from triage.scoring import extract_details, find_promises, reply_score
from conftest import ROOT, FakeDrafter, by_request

S = load_settings(ROOT / "config.yaml")

CERT_AFF = ["A", "Affiliated", "Membership certificate", "My landlord is asking for proof that I'm a member. How can "
            "I get a certificate, and how long does it take? A paper one would be best if possible."]
CERT_NON = ["N", "Non-affiliated", "Certificate", "I attended one of your sessions and would like a membership "
            "certificate for my records. How do I request one?"]


def test_reply_is_traced_to_listed_passages(make_triage, write_csv):
    t = make_triage()
    rec = by_request(t, t.run_batch(write_csv([CERT_AFF])))["A"]
    assert rec["path"] == "reply_drafting" and rec["reply_text"]
    assert rec["reply_text"].startswith("Hello,")
    assert rec["reply_text"].rstrip().endswith("Member Services")
    assert rec["passages"]
    markers = {int(m) for m in re.findall(r"\[(\d+)\]", rec["reply_text"])}
    assert markers and markers <= {p["n"] for p in rec["passages"]}
    for p in rec["passages"]:
        assert p["id"] and p["heading"] and p["text"]
    for st in rec["statements"]:
        assert st["passage_ids"]


def test_same_question_answered_from_each_groups_content(make_triage, write_csv):
    t = make_triage()
    recs = by_request(t, t.run_batch(write_csv([CERT_AFF, CERT_NON])))
    aff, non = recs["A"], recs["N"]
    assert aff["passages"][0]["id"].startswith("faq-members#")
    assert non["passages"][0]["id"].startswith("faq-non-members#")
    assert all(not p["id"].startswith("faq-members") for p in non["passages"])
    assert non["reply_text"].rstrip().endswith("Information Desk")


def test_not_covered_inquiry_is_held_without_reply(make_triage, write_csv):
    t = make_triage(drafter=FakeDrafter(unanswerable={"Tax question"}))
    rec = by_request(t, t.run_batch(write_csv([["T", "Non-affiliated", "Tax question",
        "Is the membership fee tax-deductible if I join as an individual? I need to know before I apply."]])))["T"]
    assert rec["status"] == "held_not_covered"
    assert rec["reply_text"] is None and rec["passages"] == []
    assert "not covered" in rec["hold_reason"].lower()


def test_no_retrieved_passage_means_no_model_call(make_triage, write_csv):
    d = FakeDrafter()
    t = make_triage(drafter=d, classification_threshold=0)
    rec = by_request(t, t.run_batch(write_csv([["Z", "Affiliated", "Cake recipe",
        "How do I bake the best chocolate lava cake with raspberries for my grandmother's birthday party?"]])))["Z"]
    assert rec["status"] == "held_not_covered" and d.calls == []


def test_statement_citing_other_groups_passage_is_dropped(make_triage, write_csv):
    bad = Statement(text="Certificates are issued to members only.",
                    passage_ids=["faq-non-members#can-i-get-a-membership-certificate"])
    t = make_triage(drafter=FakeDrafter(extra=bad))
    rec = by_request(t, t.run_batch(write_csv([CERT_AFF])))["A"]
    assert "issued to members only" not in (rec["reply_text"] or "")
    assert all(not p["id"].startswith("faq-non-members") for p in rec["passages"])
    assert any(e["action"] == "statement_dropped" for e in t.store.events(rec["record_id"]))


def test_uncited_statement_is_dropped(make_triage, write_csv):
    t = make_triage(drafter=FakeDrafter(extra=Statement(text="We love our members.", passage_ids=[])))
    rec = by_request(t, t.run_batch(write_csv([CERT_AFF])))["A"]
    assert "We love our members" not in rec["reply_text"]


def test_unsupported_figure_holds_reply(make_triage, write_csv):
    extra = Statement(text="You also get a 50% discount on your next fee.",
                      passage_ids=["faq-members#how-do-i-get-my-membership-certificate"])
    t = make_triage(drafter=FakeDrafter(extra=extra), reply_threshold=0)
    rec = by_request(t, t.run_batch(write_csv([CERT_AFF])))["A"]
    assert rec["status"] == "held_reply"
    assert "unsupported detail" in rec["hold_reason"] and "50%" in rec["hold_reason"]


def test_promise_holds_reply(make_triage, write_csv):
    extra = Statement(text="We will refund you as an exception.",
                      passage_ids=["faq-members#how-do-i-get-my-membership-certificate"])
    t = make_triage(drafter=FakeDrafter(extra=extra), reply_threshold=0)
    rec = by_request(t, t.run_batch(write_csv([CERT_AFF])))["A"]
    assert rec["status"] == "held_reply" and "promise" in rec["hold_reason"]


def test_extract_details_and_promises():
    d = extract_details("Call Monday to Friday, 09:00 to 17:00. It costs 5 CU, due 31 January, within 2 working days.")
    for x in ["Monday", "Friday", "09:00", "17:00", "5 CU", "31", "January", "2 working days"]:
        assert any(x in y for y in d), x
    assert find_promises("We will refund you.") and find_promises("You will get a discount.")
    assert not find_promises("A full refund is given when a member cancels within 14 days of joining.")


def _score(body, text, passages, subject="Membership certificate", group="affiliated"):
    return reply_score(body, text, passages, subject, group, S.reply_weights, S.retrieval["min_dense"])


PASSAGE = {"id": "p", "text": "It is available immediately as a download. A paper copy can be sent by post on "
           "request, within 5 working days.", "dense": 0.8}
BODY = "Your membership certificate is available immediately as a download [1]. A paper copy is sent within 5 working days [1]."
FULL = "Hello,\n\n" + BODY + "\n\nMember Services"


def test_reply_score_breakdown_and_determinism():
    a, b = _score(BODY, FULL, [PASSAGE]), _score(BODY, FULL, [PASSAGE])
    assert a.total == b.total and a.breakdown == b.breakdown and 0 <= a.total <= 100
    names = {x["signal"] for x in a.breakdown}
    assert names >= {"passages_found", "grounded_details", "subject_coverage", "style"}
    assert round(sum(x["contribution"] for x in a.breakdown)) == a.total
    assert a.total >= S.thresholds.reply


def test_reply_score_signals_react():
    good = _score(BODY, FULL, [PASSAGE]).total
    ungrounded = BODY.replace("5 working days", "9 working days")
    assert _score(ungrounded, FULL.replace("5 working", "9 working"), [PASSAGE]).total < good
    assert _score(BODY, FULL.replace("Member Services", "Information Desk"), [PASSAGE]).total < good
    long = FULL.replace(BODY, BODY + " word" * 160)
    assert _score(BODY + " word" * 160, long, [PASSAGE]).total < good
    weak = dict(PASSAGE, dense=0.63)
    assert _score(BODY, FULL, [weak]).total < good
    assert _score("Thanks for asking [1].", "Hello,\n\nThanks for asking [1].\n\nMember Services", [PASSAGE]).total < good


def test_ready_needs_both_scores(make_triage, write_csv):
    t = make_triage(reply_threshold=101)
    rec = by_request(t, t.run_batch(write_csv([CERT_AFF])))["A"]
    assert rec["status"] == "held_reply" and "reply score" in rec["hold_reason"]
    t2 = make_triage(reply_threshold=0)
    rec2 = by_request(t2, t2.run_batch(write_csv([CERT_AFF], "b2.csv")))["A"]
    assert rec2["cls_score"] >= 60 and rec2["status"] == "ready_to_send"
    assert rec2["reply_source"] == "model"
