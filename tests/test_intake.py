"""N1: accept requests, keep them as records with status and history, allow reopening."""
import pytest

from triage.intake import BatchError, parse_batch
from conftest import BATCH, by_request


def test_parses_supplied_batch():
    reqs = parse_batch(BATCH)
    assert len(reqs) == 26
    first = reqs[0]
    assert (first.id, first.group, first.subject) == ("REQ-001", "affiliated", "Change of address")
    assert "moved house" in first.description
    assert {r.group for r in reqs} == {"affiliated", "non-affiliated"}
    # quoted subject with a comma survives
    assert any(r.subject == "Thanks, and a question" for r in reqs)


def test_rejects_unknown_group(write_csv):
    p = write_csv([["X-1", "Martian", "s", "d"]])
    with pytest.raises(BatchError, match="X-1"):
        parse_batch(p)


def test_rejects_missing_id_and_duplicates(write_csv):
    with pytest.raises(BatchError):
        parse_batch(write_csv([["", "Affiliated", "s", "d"]]))
    with pytest.raises(BatchError, match="duplicate"):
        parse_batch(write_csv([["A", "Affiliated", "s", "d"], ["A", "Affiliated", "s", "d"]]))


def test_records_keep_fields_status_and_events(make_triage, write_csv):
    t = make_triage()
    run_id = t.run_batch(write_csv([["R1", "Affiliated", "Change of address",
                                     "Hi, I moved house last week and need to update the address you have "
                                     "for me. Where do I do that, and will I get any confirmation?"]]))
    rec = by_request(t, run_id)["R1"]
    assert rec["group"] == "affiliated" and rec["subject"] == "Change of address"
    assert rec["status"] in {"ready_to_send", "held_reply", "held_not_covered", "held_classification"}
    actions = [e["action"] for e in t.store.events(rec["record_id"])]
    assert actions[0] == "received"
    assert "classified" in actions


def test_record_survives_new_store_instance(make_triage, write_csv, settings):
    from triage.store import Store
    t = make_triage()
    run_id = t.run_batch(write_csv([["R1", "Affiliated", "Charged twice",
                                     "I was charged my annual fee twice on 3 February. Please refund the duplicate payment."]]))
    again = Store(settings.db_path)
    recs = again.list_records(run_id)
    assert len(recs) == 1 and recs[0]["request_id"] == "R1"
    assert again.get_run(run_id)["batch_name"] == "batch.csv"


def test_reopen_returns_record_to_review(make_triage, write_csv):
    t = make_triage()
    run_id = t.run_batch(write_csv([["R1", "Affiliated", "Charged twice",
                                     "I was charged my annual fee twice on 3 February, once by card and once by "
                                     "bank transfer. Please refund the duplicate payment."]]))
    rec = by_request(t, run_id)["R1"]
    assert rec["status"] == "handed_off"
    t.reopen(rec["record_id"], reviewer="alex", note="customer called again")
    rec = t.store.get_record(rec["record_id"])
    assert rec["status"] == "held_classification"
    assert rec["path"] == "none"
    assert [e["action"] for e in t.store.events(rec["record_id"])][-1] == "reopened"
