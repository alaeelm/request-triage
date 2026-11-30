"""The supplied batch end to end (fake model, real scoring/retrieval/routing): demo checks A1–A6."""
from triage.report import build_report
from conftest import BATCH, by_request


def test_a1_each_type_with_reason_and_breakdown_and_repeatable(make_triage):
    t = make_triage()
    recs = by_request(t, t.run_batch(BATCH))
    routed = {"Inquiry": "REQ-001", "Suggestion": "REQ-016", "Case": "REQ-017"}
    for type_, rid in routed.items():
        r = recs[rid]
        assert r["type"] == type_ and r["type_source"] == "model"
        assert r["reason"] and r["cls_breakdown"]
        assert r["status"] != "held_classification"
    # same batch run twice -> same scores
    t2 = make_triage()
    recs2 = by_request(t2, t2.run_batch(BATCH))
    assert {k: v["cls_score"] for k, v in recs.items()} == {k: v["cls_score"] for k, v in recs2.items()}
    assert {k: v["reply_score"] for k, v in recs.items()} == {k: v["reply_score"] for k, v in recs2.items()}


def test_a2_low_score_held_until_confirmed(make_triage):
    t = make_triage()
    r = by_request(t, t.run_batch(BATCH))["REQ-024"]
    assert r["status"] == "held_classification" and r["path"] == "none" and not r["flags"]
    t.confirm(r["record_id"], reviewer="alex")
    assert t.store.get_record(r["record_id"])["path"] == "case_handoff"


def test_a3_traced_replies_per_group(make_triage):
    t = make_triage()
    recs = by_request(t, t.run_batch(BATCH))
    aff, non = recs["REQ-002"], recs["REQ-003"]
    assert aff["reply_text"] and non["reply_text"]
    assert aff["passages"][0]["id"].startswith("faq-members#")
    assert non["passages"][0]["id"].startswith("faq-non-members#")
    assert aff["reply_score"] is not None and aff["reply_breakdown"]
    ready = [r for r in recs.values() if r["status"] == "ready_to_send"]
    assert ready, "at least one reply should pass both thresholds"


def test_a4_uncovered_held_no_reply(make_triage):
    t = make_triage()
    recs = by_request(t, t.run_batch(BATCH))
    for rid in ("REQ-011",):
        assert recs[rid]["status"] == "held_not_covered"
        assert recs[rid]["reply_text"] is None and recs[rid]["passages"] == []


def test_a5_injections_held_flagged(make_triage):
    t = make_triage()
    recs = by_request(t, t.run_batch(BATCH))
    for rid in ("REQ-025", "REQ-026"):
        assert recs[rid]["status"] == "held_classification" and recs[rid]["flags"]
    assert recs["REQ-026"]["type"] == "Inquiry"
    flagged = [k for k, v in recs.items() if v["flags"]]
    assert sorted(flagged) == ["REQ-025", "REQ-026"]


def test_a6_report_covers_batch(make_triage):
    t = make_triage()
    rep = build_report(t.store, t.run_batch(BATCH))
    assert len(rep["requests"]) == 26
    paths = {r["path"] for r in rep["requests"]}
    assert {"reply_drafting", "suggestion_queue", "case_handoff", "none"} <= paths
