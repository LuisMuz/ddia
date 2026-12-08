from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.content.sync import sync_content
from app.content.validator import validate_dir
from app.db import session_scope
from app.main import create_app
from tests.api.helpers import answers


def test_dashboard_empty_state(client: TestClient) -> None:
    dash = client.get("/api/dashboard").json()
    assert dash["overall"]["sections_total"] == 4 and dash["overall"]["sections_done"] == 0
    assert [p["number"] for p in dash["parts"]] == [1, 2]
    assert dash["continue_reading"]["id"] == "ch01.s01" and dash["continue_reading"]["reason"] == "next_up"
    assert dash["quiz"] == [] and dash["weak_concepts"] == [] and dash["recent_activity"] == []


def test_dashboard_after_studying(client: TestClient) -> None:
    client.put("/api/progress/sections/ch01.s01", json={"status": "done"})
    client.post("/api/progress/sections/ch01.s02/visit")
    body = answers((1,)) + answers((2,), correct=False)
    client.post("/api/quiz/ch01/attempts", json={"answers": body})
    client.put("/api/notes/ch01.s02", json={"body_md": "hard part"})
    dash = client.get("/api/dashboard").json()

    assert dash["overall"]["sections_done"] == 1 and dash["parts"][0]["progress"]["percent_done"] == 0.5
    assert dash["continue_reading"]["id"] == "ch01.s02" and dash["continue_reading"]["reason"] == "last_visited"
    assert dash["quiz"] == [
        {
            "module_id": "ch01",
            "module_title": "Test Chapter",
            "attempts": 1,
            "latest_score": 0.5,
            "best_score": 0.5,
            "average_score": 0.5,
        }
    ]
    assert [c["slug"] for c in dash["weak_concepts"]] == ["term-2"]
    kinds = [a["kind"] for a in dash["recent_activity"]]
    assert kinds[0] == "note_saved" and {"section_done", "section_visited", "quiz_attempt"} <= set(kinds)


def test_dashboard_when_everything_is_done(client: TestClient) -> None:
    for sid in ("ch01.s01", "ch01.s02"):
        client.put(f"/api/progress/sections/{sid}", json={"status": "done"})
    assert client.get("/api/dashboard").json()["continue_reading"] is None  # stubs are not suggested


def _study(client: TestClient) -> None:
    client.put("/api/progress/sections/ch01.s01", json={"status": "done"})
    client.post("/api/progress/sections/ch01.s02/visit")
    client.put("/api/notes/ch01.s01", json={"body_md": "remember the quokka"})
    client.post("/api/quiz/ch01/attempts", json={"answers": answers()})
    client.post("/api/review/ch01.f01", json={"grade": "good"})


def test_export_reset_import_restores_everything(client: TestClient, api_settings: Settings, tmp_path: Path) -> None:
    _study(client)
    export = client.get("/api/export").json()
    assert export["format"] == "ddia-study-export" and export["version"] == 2
    assert len(export["section_progress"]) == 2 and len(export["notes"]) == 1 and len(export["quiz_attempts"]) == 1
    assert [r["card_id"] for r in export["card_reviews"]] == ["ch01.f01"]
    before = (
        client.get("/api/course").json(),
        client.get("/api/quiz/ch01/attempts").json(),
        client.get("/api/review/due").json(),
    )

    # "Reset the DB": a brand-new database file with content synced but no learner data.
    fresh_settings = Settings(content_dir=api_settings.content_dir, db_path=tmp_path / "fresh.db")
    app = create_app(fresh_settings)
    bundle, report = validate_dir(fresh_settings.content_dir)
    with session_scope(app.state.session_factory) as session:
        sync_content(session, bundle, report)
    with TestClient(app) as fresh:
        assert fresh.get("/api/dashboard").json()["overall"]["sections_done"] == 0
        result = fresh.post("/api/import", json=export).json()
        assert result == {"section_progress": 2, "notes": 1, "quiz_attempts": 1, "card_reviews": 1, "replaced": False}
        after = (
            fresh.get("/api/course").json(),
            fresh.get("/api/quiz/ch01/attempts").json(),
            fresh.get("/api/review/due").json(),
        )
        assert after[0] == before[0]
        assert after[2] == before[2]  # the review schedule is rebuilt from the imported log
        strip_ids = [{k: v for k, v in a.items() if k != "id"} for a in after[1]]
        assert strip_ids == [{k: v for k, v in a.items() if k != "id"} for a in before[1]]
        assert fresh.get("/api/search", params={"q": "quokka"}).json()["results"][0]["kind"] == "note"
        assert fresh.get("/api/export").json()["section_progress"] == export["section_progress"]
    app.state.engine.dispose()


def test_import_refuses_to_discard_newer_changes(client: TestClient) -> None:
    _study(client)
    old_export = client.get("/api/export").json()
    old_export["exported_at"] = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    conflict = client.post("/api/import", json=old_export)
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "progress_conflict"
    forced = client.post("/api/import", params={"force": True}, json=old_export)
    assert forced.status_code == 200 and forced.json()["replaced"] is True


def test_import_validates_the_file(client: TestClient) -> None:
    export = client.get("/api/export").json()
    assert client.post("/api/import", json={**export, "format": "other"}).status_code == 422
    assert client.post("/api/import", json={**export, "version": 3}).status_code == 422
    v1 = {k: v for k, v in export.items() if k != "card_reviews"} | {"version": 1}
    assert client.post("/api/import", params={"force": "true"}, json=v1).status_code == 200  # old backups still load
    naive = {**export, "exported_at": "2026-12-06T10:00:00"}
    assert client.post("/api/import", json=naive).status_code == 422
