"""FastAPI backend: a JSON API for the React frontend, which it also serves from frontend/dist."""
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .intake import BatchError
from .report import build_report
from .review import HELD, ReviewError

DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
ORDER = {"held_classification": 0, "held_reply": 1, "held_not_covered": 2}


class RunIn(BaseModel):
    batch_path: Optional[str] = None


class ReviewIn(BaseModel):
    action: str
    reviewer: str = "reviewer"
    type: Optional[str] = None
    text: Optional[str] = None
    reason: Optional[str] = None


class ReopenIn(BaseModel):
    reviewer: str = "reviewer"
    note: str = ""


def create_app(triage, dist: Optional[Path] = DIST) -> FastAPI:
    app = FastAPI(title="Request Triage")

    def run_or_404(run_id):
        run = triage.store.get_run(run_id)
        if not run:
            raise HTTPException(404, "run not found")
        return run

    def record_or_404(record_id):
        rec = triage.store.get_record(record_id)
        if not rec:
            raise HTTPException(404, "record not found")
        return rec

    def record_payload(record_id):
        rec = record_or_404(record_id)
        run = triage.store.get_run(rec["run_id"])
        return {"record": rec, "run": run, "events": triage.store.events(record_id),
                "held": rec["status"] in HELD}

    # ------------------------------------------------------------------ API
    @app.get("/api/config")
    def config():
        s = triage.settings
        return {"batch_path": s.batch_path, "model": s.model["id"], "thresholds": s.thresholds.as_dict()}

    @app.get("/api/runs")
    def runs():
        out = []
        for r in triage.store.list_runs():
            recs = triage.store.list_records(r["run_id"])
            r["held"] = sum(1 for x in recs if x["status"] in HELD)
            r["ready"] = sum(1 for x in recs if x["status"] == "ready_to_send")
            out.append(r)
        return out

    @app.post("/api/runs")
    async def create_run(request: Request):
        try:
            if request.headers.get("content-type", "").startswith("multipart/form-data"):
                form = await request.form()
                file = form.get("file")
                if file is None or not getattr(file, "filename", ""):
                    raise HTTPException(400, "no file uploaded")
                d = Path(tempfile.mkdtemp(prefix="triage-upload-"))
                p = d / Path(file.filename).name
                p.write_bytes(await file.read())
                run_id = triage.run_batch(p, batch_name=p.name)
            else:
                body = RunIn(**(await request.json() if await request.body() else {}))
                run_id = triage.run_batch(body.batch_path or None)
        except (BatchError, FileNotFoundError) as e:
            raise HTTPException(400, str(e))
        return {"run_id": run_id}

    @app.get("/api/runs/{run_id}")
    def run_detail(run_id: int):
        run = run_or_404(run_id)
        recs = triage.store.list_records(run_id)
        recs.sort(key=lambda r: (ORDER.get(r["status"], 9), r["record_id"]))
        summary = build_report(triage.store, run_id)["summary"]
        return {"run": run, "records": recs, "summary": summary,
                "held": sum(1 for r in recs if r["status"] in HELD)}

    @app.get("/api/runs/{run_id}/report")
    def report(run_id: int):
        run_or_404(run_id)
        return build_report(triage.store, run_id)

    @app.get("/api/records/{record_id}")
    def record(record_id: int):
        return record_payload(record_id)

    @app.post("/api/records/{record_id}/review")
    def review(record_id: int, body: ReviewIn):
        record_or_404(record_id)
        who = (body.reviewer or "reviewer").strip() or "reviewer"
        actions = {
            "confirm": lambda: triage.confirm(record_id, reviewer=who),
            "correct": lambda: triage.correct(record_id, body.type, reviewer=who),
            "accept": lambda: triage.accept(record_id, reviewer=who),
            "edit": lambda: triage.edit(record_id, body.text, reviewer=who),
            "reject": lambda: triage.reject(record_id, reason=body.reason, reviewer=who),
        }
        if body.action not in actions:
            raise HTTPException(400, f"unknown action {body.action}")
        try:
            actions[body.action]()
        except ReviewError as e:
            raise HTTPException(409, str(e))
        return record_payload(record_id)

    @app.post("/api/records/{record_id}/reopen")
    def reopen(record_id: int, body: ReopenIn):
        record_or_404(record_id)
        try:
            triage.reopen(record_id, reviewer=body.reviewer or "reviewer", note=body.note)
        except ReviewError as e:
            raise HTTPException(409, str(e))
        return record_payload(record_id)

    @app.api_route("/api/{rest:path}", methods=["GET", "POST"])
    def api_404(rest: str):
        raise HTTPException(404, "not found")

    # ------------------------------------------------------------------ React app
    if dist is not None and (dist / "index.html").exists():
        if (dist / "assets").exists():
            app.mount("/assets", StaticFiles(directory=str(dist / "assets")), name="assets")

        @app.get("/{rest:path}", include_in_schema=False)
        def spa(rest: str):
            f = dist / rest
            if rest and f.is_file() and dist in f.resolve().parents:
                return FileResponse(str(f))
            return FileResponse(str(dist / "index.html"))
    else:
        @app.get("/{rest:path}", include_in_schema=False)
        def no_build(rest: str):
            return HTMLResponse("<h1>Request Triage API</h1><p>The frontend is not built. Run "
                                "<code>cd frontend && npm install && npm run build</code>, or use the Vite "
                                "dev server (<code>npm run dev</code>).</p>", status_code=503)

    return app
