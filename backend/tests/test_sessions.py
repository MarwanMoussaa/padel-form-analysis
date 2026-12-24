import shutil
from collections import namedtuple

import pytest

from app.config import get_settings
from app.db import get_engine
from app.models import Base
from app.videos import prepare_storage

SESSION = {
    "title": "Tuesday drills",
    "recorded_on": "2026-12-15",
    "kind": "training",
    "player_position": "near_left",
    "handedness": "right",
}


def create(client, **changes):
    response = client.post("/api/sessions", json=SESSION | changes)
    assert response.status_code == 201, response.text
    return response.json()


def upload(client, session_id, content, name="clip.mp4"):
    return client.put(f"/api/sessions/{session_id}/video", params={"name": name}, content=content)


def stored_files():
    return list(get_settings().video_dir.iterdir())


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok", "ffmpeg": True}


def test_migrations_match_the_models(client):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    with get_engine().connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []


def test_new_session_waits_for_its_video(client):
    session = create(client)
    assert session["status"] == "awaiting_video"
    assert session["camera_angle"] == "back"
    assert session["focus"] == "everything"
    assert session["height_cm"] is None
    assert [row["id"] for row in client.get("/api/sessions").json()] == [session["id"]]


def test_height_is_kept(client):
    session = create(client, height_cm=182)
    assert client.get(f"/api/sessions/{session['id']}").json()["height_cm"] == 182


def test_sessions_are_listed_newest_recording_first(client):
    create(client, title="old", recorded_on="2026-01-02")
    create(client, title="new", recorded_on="2026-12-01")
    create(client, title="middle", recorded_on="2026-06-01")
    assert [s["title"] for s in client.get("/api/sessions").json()] == ["new", "middle", "old"]


@pytest.mark.parametrize(
    "changes",
    [
        {"title": "   "},
        {"focus": "shots"},
        {"focus": "movement", "shot_types": ["bandeja"]},
        {"shot_types": ["moonball"], "focus": "shots"},
        {"player_position": "umpire"},
        {"height_cm": 18},
    ],
)
def test_bad_session_details_are_refused(client, changes):
    assert client.post("/api/sessions", json=SESSION | changes).status_code == 422


def test_upload_saves_the_video_and_queues_it(client, clip):
    session = create(client, focus="shots", shot_types=["bandeja", "smash"])
    response = upload(client, session["id"], clip, "My clip.MP4")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "queued"
    assert body["shot_types"] == ["bandeja", "smash"]
    assert body["video"] == {
        "name": "My clip.MP4",
        "size_bytes": len(clip),
        "width": 320,
        "height": 180,
        "fps": 60,
        "duration_s": 1,
    }
    assert client.get(f"/api/sessions/{session['id']}/video").content == clip


def test_video_can_be_read_in_parts(client, clip):
    session = create(client)
    upload(client, session["id"], clip)
    part = client.get(f"/api/sessions/{session['id']}/video", headers={"Range": "bytes=10-19"})
    assert part.status_code == 206
    assert part.content == clip[10:20]


def test_a_session_keeps_its_first_video(client, clip):
    session = create(client)
    upload(client, session["id"], clip)
    assert upload(client, session["id"], clip).status_code == 409
    assert len(stored_files()) == 1


@pytest.mark.parametrize(
    ("name", "content", "status"),
    [("notes.txt", b"hello", 415), ("clip.mp4", b"", 422), ("clip.mp4", b"not a video", 422)],
)
def test_unusable_uploads_leave_nothing_behind(client, name, content, status):
    session = create(client)
    assert upload(client, session["id"], content, name).status_code == status
    assert stored_files() == []
    assert client.get(f"/api/sessions/{session['id']}").json()["status"] == "awaiting_video"


def test_upload_is_refused_when_the_disk_is_nearly_full(client, clip, monkeypatch):
    session = create(client)
    usage = namedtuple("usage", "total used free")(10**12, 10**12 - 10**9, 10**9)
    monkeypatch.setattr(shutil, "disk_usage", lambda _: usage)
    response = upload(client, session["id"], clip)
    assert response.status_code == 507
    assert "1.0 GB free" in response.json()["detail"]


def test_upload_works_without_ffprobe(client, clip, monkeypatch):
    session = create(client)
    monkeypatch.setattr(shutil, "which", lambda _: None)
    body = upload(client, session["id"], clip).json()
    assert body["status"] == "queued"
    assert body["video"]["fps"] is None


def test_unfinished_uploads_are_cleared_at_startup(client):
    (get_settings().video_dir / "crashed.part").write_bytes(b"half a video")
    prepare_storage()
    assert stored_files() == []


def test_deleting_a_session_deletes_its_video(client, clip):
    session = create(client)
    upload(client, session["id"], clip)
    assert client.delete(f"/api/sessions/{session['id']}").status_code == 204
    assert stored_files() == []
    assert client.get(f"/api/sessions/{session['id']}").status_code == 404


def test_unknown_things_are_not_found(client):
    session = create(client)
    for path in ["missing", "missing/video", f"{session['id']}/video", f"{session['id']}/shots/1"]:
        assert client.get(f"/api/sessions/{path}").status_code == 404
