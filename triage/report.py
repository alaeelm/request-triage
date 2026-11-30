"""N8 / R1–R5: build the run report from the database (rendered by the React frontend)."""
from collections import Counter

TYPE_SOURCE_LABEL = {"model": "model (auto-confirmed)", "human_confirmed": "confirmed by a person",
                     "human_corrected": "corrected by a person", None: "not confirmed yet"}


def build_report(store, run_id: int) -> dict:
    run = store.get_run(run_id)
    if run is None:
        raise KeyError(run_id)
    recs = store.list_records(run_id)
    for r in recs:
        r["type_source_label"] = TYPE_SOURCE_LABEL.get(r["type_source"], r["type_source"])
        r["held"] = r["status"].startswith("held")
        r["not_covered"] = r["status"] == "held_not_covered" and not r["reply_text"]
    return {
        "run_id": run_id,
        "batch": {"name": run["batch_name"], "path": run["batch_path"], "sha256": run["batch_sha256"],
                  "rows": run["batch_rows"]},
        "knowledge_base": run["knowledge_base"],
        "model": run["model"],
        "thresholds": run["thresholds"],
        "classification_weights": run["classification_weights"],
        "reply_weights": run["reply_weights"],
        "started_at": run["started_at"], "finished_at": run["finished_at"],
        "summary": {"by_type": dict(Counter(r["type"] or "unclassified" for r in recs)),
                    "by_path": dict(Counter(r["path"] for r in recs)),
                    "by_status": dict(Counter(r["status"] for r in recs)),
                    "by_group": dict(Counter(r["group"] for r in recs))},
        "requests": recs,
    }
