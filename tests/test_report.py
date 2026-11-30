"""N8 / R1–R5: run report content (data served to the React report page)."""
from triage.report import build_report
from conftest import BATCH, by_request


def _full_run(make_triage):
    t = make_triage()
    run_id = t.run_batch(BATCH)
    return t, run_id, build_report(t.store, run_id)


def test_r1_header(make_triage):
    t, run_id, rep = _full_run(make_triage)
    assert rep["batch"]["name"] == "requests-batch.csv" and rep["batch"]["rows"] == 26
    assert len(rep["batch"]["sha256"]) == 64
    kb = {f["name"]: f for f in rep["knowledge_base"]}
    assert {"faq-members.md", "faq-non-members.md", "guide-fees-and-payments.md"} <= set(kb)
    assert kb["faq-members.md"]["audience"] == "affiliated" and len(kb["faq-members.md"]["sha256"]) == 64
    assert rep["thresholds"] == {"classification": 60, "reply": 70}
    assert rep["classification_weights"]["own"] == 55 and "own_saturation" in rep["classification_weights"]
    assert rep["reply_weights"]["style"] == 20 and "good_dense" in rep["reply_weights"]
    assert rep["model"] == "claude-sonnet-5-5"


def test_r2_r4_every_request(make_triage):
    t, run_id, rep = _full_run(make_triage)
    assert [r["request_id"] for r in rep["requests"]] == [f"REQ-{i:03d}" for i in range(1, 27)]
    for r in rep["requests"]:
        assert r["group"] and r["subject"]
        assert r["type"] in {"Inquiry", "Suggestion", "Case"}
        assert r["reason"] and r["cls_breakdown"] and r["status"] and r["path"]
        assert r["held"] == r["status"].startswith("held")
        if r["held"]:
            assert r["hold_reason"]
        signals = {b["signal"] for b in r["cls_breakdown"]}
        assert {"own_phrases", "competing_phrases", "text_length"} <= signals


def test_r3_type_source_after_review(make_triage):
    t = make_triage()
    run_id = t.run_batch(BATCH)
    held = by_request(t, run_id)["REQ-024"]
    t.correct(held["record_id"], "Inquiry", reviewer="alex")
    r = next(x for x in build_report(t.store, run_id)["requests"] if x["request_id"] == "REQ-024")
    assert r["type_source"] == "human_corrected" and r["type_source_label"] == "corrected by a person"


def test_r5_inquiries(make_triage):
    t, run_id, rep = _full_run(make_triage)
    inq = {r["request_id"]: r for r in rep["requests"] if r["type"] == "Inquiry" and r["path"] == "reply_drafting"}
    r1 = inq["REQ-001"]
    assert r1["reply_text"] and r1["passages"] and r1["reply_breakdown"]
    assert "grounded_details" in {b["signal"] for b in r1["reply_breakdown"]}
    tax = inq["REQ-011"]
    assert tax["not_covered"] and tax["reply_text"] is None and tax["passages"] == []


def test_summary_counts(make_triage):
    t, run_id, rep = _full_run(make_triage)
    for k in ("by_status", "by_type", "by_path", "by_group"):
        assert sum(rep["summary"][k].values()) == 26
