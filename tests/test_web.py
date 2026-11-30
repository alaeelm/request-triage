"""JSON API used by the React frontend, and serving of the built app."""
from fastapi.testclient import TestClient

from triage.web import create_app
from conftest import BATCH, by_request


def _client(t, dist=None):
    return TestClient(create_app(t, dist=dist))


def test_full_flow(make_triage):
    t = make_triage()
    c = _client(t)
    assert c.get("/api/config").json()["thresholds"] == {"classification": 60, "reply": 70}
    assert c.get("/api/runs").json() == []

    r = c.post("/api/runs", json={"batch_path": str(BATCH)})
    assert r.status_code == 200
    run_id = r.json()["run_id"]

    runs = c.get("/api/runs").json()
    assert runs[0]["run_id"] == run_id and runs[0]["held"] > 0 and runs[0]["ready"] > 0

    d = c.get(f"/api/runs/{run_id}").json()
    assert len(d["records"]) == 26 and d["held"] > 0
    assert d["records"][0]["status"].startswith("held")  # held items first
    assert sum(d["summary"]["by_type"].values()) == 26

    held = by_request(t, run_id)["REQ-024"]
    det = c.get(f"/api/records/{held['record_id']}").json()
    assert det["held"] and det["record"]["status"] == "held_classification"
    assert det["run"]["thresholds"]["classification"] == 60
    assert any(e["action"] == "received" for e in det["events"])

    r = c.post(f"/api/records/{held['record_id']}/review",
               json={"action": "correct", "type": "Suggestion", "reviewer": "alex"})
    assert r.status_code == 200 and r.json()["record"]["status"] == "queued_for_staff"

    r = c.post(f"/api/records/{held['record_id']}/review", json={"action": "confirm", "reviewer": "alex"})
    assert r.status_code == 409 and "queued_for_staff" in r.json()["detail"]

    rep = c.get(f"/api/runs/{run_id}/report").json()
    assert rep["batch"]["name"] == "requests-batch.csv" and len(rep["requests"]) == 26

    rec = by_request(t, run_id)["REQ-017"]
    r = c.post(f"/api/records/{rec['record_id']}/reopen", json={"reviewer": "alex", "note": "n"})
    assert r.status_code == 200 and r.json()["record"]["status"] == "held_classification"


def test_review_validation(make_triage):
    t = make_triage()
    c = _client(t)
    run_id = c.post("/api/runs", json={"batch_path": str(BATCH)}).json()["run_id"]
    held = by_request(t, run_id)["REQ-024"]
    assert c.post(f"/api/records/{held['record_id']}/review", json={"action": "fly"}).status_code == 400
    r = c.post(f"/api/records/{held['record_id']}/review", json={"action": "reject", "reason": " "})
    assert r.status_code == 409


def test_upload_csv(make_triage, write_csv):
    t = make_triage()
    c = _client(t)
    p = write_csv([["U1", "Affiliated", "Charged twice", "I was charged twice. Please refund the duplicate payment now please."]])
    with open(p, "rb") as f:
        r = c.post("/api/runs", files={"file": ("mine.csv", f, "text/csv")})
    assert r.status_code == 200
    d = c.get(f"/api/runs/{r.json()['run_id']}").json()
    assert d["run"]["batch_name"] == "mine.csv" and d["records"][0]["request_id"] == "U1"


def test_bad_batch_is_400(make_triage, write_csv):
    c = _client(make_triage())
    p = write_csv([["X", "Martian", "s", "d"]])
    assert c.post("/api/runs", json={"batch_path": str(p)}).status_code == 400


def test_404(make_triage):
    c = _client(make_triage())
    assert c.get("/api/records/9999").status_code == 404
    assert c.get("/api/runs/9999/report").status_code == 404
    assert c.get("/api/nope").status_code == 404


def test_serves_built_frontend_with_spa_fallback(make_triage, tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<div id=root></div>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    c = _client(make_triage(), dist=dist)
    assert c.get("/").text == "<div id=root></div>"
    assert c.get("/runs/3/report").text == "<div id=root></div>"  # client-side route
    assert c.get("/assets/app.js").text == "console.log(1)"
    assert c.get("/api/runs").status_code == 200


def test_without_build_explains(make_triage, tmp_path):
    c = _client(make_triage(), dist=tmp_path / "missing")
    r = c.get("/")
    assert r.status_code == 503 and "npm run build" in r.text
