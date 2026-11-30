"""The two workflows. QUALIFY: intake -> guard -> classify -> score -> hold or route.
RESPOND: retrieve -> draft -> grounding checks -> assemble -> score -> hold or ready."""
import hashlib
from pathlib import Path
from typing import Optional

from .config import Settings
from .guard import inspect
from .intake import parse_batch
from .kb import load_kb
from .retrieval import Retriever, get_embedder
from .review import ReviewMixin
from .scoring import (SIGNATURE, classification_score, clean_reason, find_promises, reply_score,
                      unsupported_details)
from .store import Store

PATHS = {"Inquiry": "reply_drafting", "Suggestion": "suggestion_queue", "Case": "case_handoff"}
HELD = {"held_classification", "held_reply", "held_not_covered"}


class Triage(ReviewMixin):
    def __init__(self, settings: Settings, classifier, drafter, store: Optional[Store] = None,
                 retriever: Optional[Retriever] = None):
        self.settings = settings
        self.classifier = classifier
        self.drafter = drafter
        self.store = store or Store(settings.db_path)
        if retriever is None:
            kb = load_kb(settings.knowledge_base_dir)
            retriever = Retriever(kb, settings.retrieval, get_embedder(settings.embedding_cache_dir))
        self.retriever = retriever
        self.kb = retriever.kb

    # ------------------------------------------------------------------ batch
    def run_batch(self, path=None, batch_name: Optional[str] = None) -> int:
        path = Path(path or self.settings.batch_path)
        requests = parse_batch(path)
        s = self.settings
        run_id = self.store.create_run(
            batch_name=batch_name or path.name, batch_path=str(path),
            batch_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), batch_rows=len(requests),
            knowledge_base=[vars(f) for f in self.kb.files], model=s.model["id"],
            thresholds=s.thresholds.as_dict(), classification_weights=s.classification_weights,
            reply_weights=s.reply_weights)
        ids = []
        for r in requests:
            rid = self.store.add_record(run_id=run_id, request_id=r.id, group=r.group, subject=r.subject,
                                        description=r.description)
            self.store.add_event(rid, "received", detail={"request_id": r.id})
            ids.append(rid)
        # Workflow 1: every request gets a type (or is held for a person)
        for rid in ids:
            self.qualify(rid)
        # Workflow 2: the queue of confirmed Inquiries
        for rec in self.store.list_records(run_id):
            if rec["status"] == "drafting":
                self.respond(rec["record_id"])
        self.store.finish_run(run_id)
        return run_id

    def _thresholds(self, record):
        run = self.store.get_run(record["run_id"])
        return run["thresholds"] if run else self.settings.thresholds.as_dict()

    # ------------------------------------------------------------------ qualify
    def qualify(self, record_id: int):
        rec = self.store.get_record(record_id)
        g = inspect(rec["subject"], rec["description"])
        if g.flagged:
            self.store.add_event(record_id, "flagged", detail={"flags": g.flags, "segments": g.flagged_segments})
        try:
            out = self.classifier.classify(g.sanitized_subject, g.sanitized_text)
        except Exception as e:  # model failure must not stop the batch
            self.store.update_record(record_id, status="held_classification", path="none", flags=g.flags,
                                     flagged_segments=g.flagged_segments,
                                     hold_reason=f"classification failed: {e}")
            self.store.add_event(record_id, "held", detail={"reason": f"classification failed: {e}"})
            return
        w, lex = self.settings.classification_weights, self.settings.lexicon
        score = classification_score(g.sanitized_subject, g.sanitized_text, out.type, lex, w)
        reason = clean_reason(out.reason, out.type, out.evidence)
        source = f"{g.sanitized_subject}\n{g.sanitized_text}".lower()
        verified = bool(out.evidence.strip()) and out.evidence.strip().lower() in source
        self.store.update_record(record_id, type=out.type, reason=reason, evidence=out.evidence,
                                 evidence_verified=int(verified), cls_score=score.total,
                                 cls_breakdown=score.breakdown, flags=g.flags,
                                 flagged_segments=g.flagged_segments)
        self.store.add_event(record_id, "classified", detail={"type": out.type, "score": score.total})
        threshold = self._thresholds(rec)["classification"]
        reasons = []
        if g.flagged:
            reasons.append("text contains " + " and ".join(
                {"instructions": "instructions to the system", "self_confidence": "a self-stated confidence"}[f]
                for f in g.flags))
        if score.total < threshold:
            reasons.append(f"classification score {score.total} < threshold {threshold}")
        if reasons:
            hr = "; ".join(reasons)
            self.store.update_record(record_id, status="held_classification", path="none", hold_reason=hr)
            self.store.add_event(record_id, "held", detail={"reason": hr})
            return
        self.store.update_record(record_id, type_source="model")
        self._route(record_id)

    def _route(self, record_id: int, actor: str = "system"):
        rec = self.store.get_record(record_id)
        path = PATHS[rec["type"]]
        fields = {"path": path, "hold_reason": None}
        if path == "reply_drafting":
            fields["status"] = "drafting"
        elif path == "suggestion_queue":
            fields["status"] = "queued_for_staff"
        else:
            from .store import now
            fields["status"] = "handed_off"
            fields["handoff"] = {"team": "Case Handling", "created_at": now(),
                                 "summary": f'{rec["request_id"]} ({rec["group"]}) - {rec["subject"]}: {rec["reason"]}'}
        self.store.update_record(record_id, **fields)
        self.store.add_event(record_id, "routed", actor=actor, detail={"path": path, "status": fields["status"]})

    # ------------------------------------------------------------------ respond
    def _not_covered(self, record_id, why):
        hr = f"not covered by approved content ({why})"
        self.store.update_record(record_id, status="held_not_covered", hold_reason=hr, reply_text=None,
                                 statements=None, passages=[], reply_score=None, reply_breakdown=None)
        self.store.add_event(record_id, "held", detail={"reason": hr})

    def respond(self, record_id: int):
        rec = self.store.get_record(record_id)
        g = inspect(rec["subject"], rec["description"])
        group = rec["group"]
        hits = self.retriever.search(f"{g.sanitized_subject}. {g.sanitized_text}", group)
        self.store.add_event(record_id, "retrieved",
                             detail=[{"id": h.passage.id, "dense": h.dense, "hybrid": h.hybrid} for h in hits])
        if not hits:
            return self._not_covered(record_id, "no passage found for this group")
        allowed = {h.passage.id: h for h in hits}
        given = [{"id": h.passage.id, "text": f"{h.passage.heading}\n{h.passage.text}"} for h in hits]
        try:
            out = self.drafter.draft(g.sanitized_subject, g.sanitized_text, group, given, self.kb.style_rules)
        except Exception as e:
            hr = f"reply drafting failed: {e}"
            self.store.update_record(record_id, status="held_not_covered", hold_reason=hr, passages=[])
            self.store.add_event(record_id, "held", detail={"reason": hr})
            return
        if not out.answerable:
            return self._not_covered(record_id, "the approved passages do not answer it")

        stmts = list(out.statements) + ([out.next_step] if out.next_step else [])
        kept, order, problems = [], [], []
        for i, st in enumerate(stmts):
            ids = [pid for pid in st.passage_ids if pid in allowed]
            bad = [pid for pid in st.passage_ids if pid not in allowed]
            if not st.text.strip() or not ids:
                self.store.add_event(record_id, "statement_dropped",
                                     detail={"text": st.text, "cited": st.passage_ids,
                                             "why": "cites no passage retrieved for this group"})
                continue
            if bad:
                self.store.add_event(record_id, "citation_dropped", detail={"text": st.text, "ids": bad})
            src = [allowed[p].passage.heading + "\n" + allowed[p].passage.text for p in ids]
            unsup = unsupported_details(st.text, src)
            if unsup:
                problems.append("unsupported detail: " + ", ".join(unsup))
            for p in ids:
                if p not in order:
                    order.append(p)
            kept.append({"text": st.text.strip(), "passage_ids": ids,
                         "next_step": out.next_step is not None and i == len(stmts) - 1})
        if not kept:
            return self._not_covered(record_id, "no statement could be traced to a passage")

        num = {pid: n for n, pid in enumerate(order, start=1)}
        def line(st):
            return st["text"] + " " + "".join(f"[{num[p]}]" for p in st["passage_ids"])
        body = " ".join(line(s) for s in kept if not s["next_step"])
        nxt = [line(s) for s in kept if s["next_step"]]
        if nxt:
            body = body + "\n\n" + nxt[0] if body else nxt[0]
        text = f"Hello,\n\n{body}\n\n{SIGNATURE[group]}"
        promises = find_promises(text)
        if promises:
            problems.append("promise: " + ", ".join(promises))
        passages = [{"n": num[pid], "id": pid, "file": allowed[pid].passage.file,
                     "heading": allowed[pid].passage.heading, "text": allowed[pid].passage.text,
                     "dense": allowed[pid].dense, "hybrid": allowed[pid].hybrid} for pid in order]
        sc = reply_score(body, text, passages, g.sanitized_subject, group, self.settings.reply_weights,
                         self.settings.retrieval["min_dense"])
        threshold = self._thresholds(rec)["reply"]
        if sc.total < threshold:
            problems.append(f"reply score {sc.total} < threshold {threshold}")
        fields = dict(reply_text=text, statements=kept, passages=passages, reply_score=sc.total,
                      reply_breakdown=sc.breakdown, reply_source="model")
        if problems:
            hr = "; ".join(problems)
            self.store.update_record(record_id, status="held_reply", hold_reason=hr, **fields)
            self.store.add_event(record_id, "reply_drafted", detail={"score": sc.total})
            self.store.add_event(record_id, "held", detail={"reason": hr})
        else:
            self.store.update_record(record_id, status="ready_to_send", hold_reason=None, **fields)
            self.store.add_event(record_id, "reply_drafted", detail={"score": sc.total})
            self.store.add_event(record_id, "ready_to_send")
