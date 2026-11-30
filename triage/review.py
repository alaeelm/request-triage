"""N7: human review of held items (accept / edit / reject) and reopening of records."""

HELD = {"held_classification", "held_reply", "held_not_covered"}
TYPES = {"Inquiry", "Suggestion", "Case"}


class ReviewError(Exception):
    pass


class ReviewMixin:
    def _get(self, record_id):
        rec = self.store.get_record(record_id)
        if rec is None:
            raise KeyError(record_id)
        return rec

    def _require(self, rec, statuses):
        if rec["status"] not in statuses:
            raise ReviewError(f'record {rec["request_id"]} is {rec["status"]}, expected one of {sorted(statuses)}')

    # ---- classification holds
    def _after_type(self, record_id, actor):
        self._route(record_id, actor=actor)
        if self.store.get_record(record_id)["status"] == "drafting":
            self.respond(record_id)

    def confirm(self, record_id, reviewer):
        rec = self._get(record_id)
        self._require(rec, {"held_classification"})
        if not rec["type"]:
            raise ReviewError("no proposed type to confirm; use correct with a type")
        self.store.update_record(record_id, type_source="human_confirmed")
        self.store.add_event(record_id, "type_confirmed", actor=reviewer, detail={"type": rec["type"]})
        self._after_type(record_id, reviewer)

    def correct(self, record_id, new_type, reviewer):
        rec = self._get(record_id)
        self._require(rec, {"held_classification"})
        if new_type not in TYPES:
            raise ReviewError(f"unknown type {new_type!r}")
        if new_type == rec["type"]:
            return self.confirm(record_id, reviewer)
        self.store.update_record(record_id, type=new_type, type_source="human_corrected")
        self.store.add_event(record_id, "type_corrected", actor=reviewer,
                             detail={"from": rec["type"], "to": new_type})
        self._after_type(record_id, reviewer)

    # ---- reply holds
    def accept(self, record_id, reviewer):
        rec = self._get(record_id)
        self._require(rec, {"held_reply", "held_not_covered"})
        if not rec["reply_text"]:
            raise ReviewError("there is no reply to accept; edit to write one, or reject")
        self.store.update_record(record_id, status="ready_to_send", reply_source="human_accepted", hold_reason=None)
        self.store.add_event(record_id, "reply_accepted", actor=reviewer)

    def edit(self, record_id, text, reviewer):
        rec = self._get(record_id)
        self._require(rec, {"held_reply", "held_not_covered"})
        if not (text or "").strip():
            raise ReviewError("edited reply is empty")
        self.store.update_record(record_id, status="ready_to_send", reply_source="human_edited",
                                 reply_text=text.strip(), hold_reason=None)
        self.store.add_event(record_id, "reply_edited", actor=reviewer, detail={"previous": rec["reply_text"]})

    # ---- any hold
    def reject(self, record_id, reason, reviewer):
        rec = self._get(record_id)
        self._require(rec, HELD)
        if not (reason or "").strip():
            raise ReviewError("a reason is required to reject")
        self.store.update_record(record_id, status="closed_rejected", closed_reason=reason.strip())
        self.store.add_event(record_id, "rejected", actor=reviewer, detail={"reason": reason.strip(),
                                                                             "was": rec["status"]})

    def reopen(self, record_id, reviewer, note=""):
        rec = self._get(record_id)
        if rec["status"] in HELD:
            raise ReviewError("record is already held for review")
        self.store.add_event(record_id, "reopened", actor=reviewer,
                             detail={"note": note, "previous_status": rec["status"], "previous_path": rec["path"],
                                     "previous_reply": rec["reply_text"], "previous_handoff": rec["handoff"]})
        self.store.update_record(record_id, status="held_classification", path="none", handoff=None,
                                 reply_text=None, statements=None, passages=[], reply_score=None,
                                 reply_breakdown=None, reply_source=None, closed_reason=None,
                                 hold_reason=f"reopened by {reviewer}" + (f": {note}" if note else ""))
