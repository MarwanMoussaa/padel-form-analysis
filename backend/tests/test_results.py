import datetime as dt

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.db import get_engine
from app.models import SessionRow
from app.results import save_analysis
from app.samples import SESSIONS, build_sample
from app.schemas import (
    Analysis,
    Certainty,
    MeasureKey,
    Measurement,
    Shot,
    ShotType,
    Track,
    TrackFrame,
)

TRACK = Track(fps=30, contact_frame=0, frames=[TrackFrame(pose=None, ball=(0.5, 0.5))])


def a_shot(number, elbow, certainty=Certainty.SURE, type_=ShotType.BANDEJA):
    return Shot(
        number=number,
        type=type_,
        contact_time_s=number,
        court_x=5,
        court_y=5,
        measurements=[
            Measurement(
                key=MeasureKey.ELBOW_ANGLE, value=elbow, low=140, high=170, certainty=certainty
            )
        ],
        track=TRACK,
    )


def store(day, shots, fixes=()):
    with Session(get_engine()) as db:
        session = SessionRow(
            title=f"Day {day}",
            recorded_on=dt.date(2026, 1, day),
            kind="training",
            camera_angle="back",
            player_position="near_left",
            handedness="right",
            focus="everything",
        )
        db.add(session)
        db.flush()
        analysis = Analysis(
            frame_aspect=1.78, court=None, movement=None, shots=shots, fixes=list(fixes)
        )
        save_analysis(db, session, analysis)
        return session.id


def test_samples_fill_every_page(client):
    assert client.post("/api/samples").status_code == 204
    sessions = client.get("/api/sessions").json()
    assert len(sessions) == len(SESSIONS)
    assert all(s["is_sample"] and s["status"] == "ready" and s["fix_count"] for s in sessions)

    detail = client.get(f"/api/sessions/{sessions[-1]['id']}").json()
    assert "track" not in detail["shots"][0]
    assert {fix["certainty"] for fix in detail["fixes"]} == {"sure", "not_sure"}

    shot = client.get(f"/api/sessions/{detail['id']}/shots/1").json()
    assert len(shot["track"]["frames"][0]["pose"]) == 17
    assert shot["track"]["frames"][shot["track"]["contact_frame"]]["ball"] is not None


def test_loading_samples_twice_does_not_double_them(client):
    client.post("/api/samples")
    client.post("/api/samples")
    assert len(client.get("/api/sessions").json()) == len(SESSIONS)


def test_clearing_samples_keeps_real_sessions(client):
    real = store(1, [a_shot(1, 150)])
    client.post("/api/samples")
    assert client.delete("/api/samples").status_code == 204
    assert [s["id"] for s in client.get("/api/sessions").json()] == [real]


def test_sample_fixes_only_name_shots_that_missed_the_range():
    for seed, sample in enumerate(SESSIONS, start=1):
        analysis = build_sample(sample, seed)
        shots = {shot.number: shot for shot in analysis.shots}
        for fix in analysis.fixes:
            for number in fix.shot_numbers:
                assert shots[number].type is fix.shot_type
                found = next(m for m in shots[number].measurements if m.key is fix.measure)
                too_low = found.low is not None and found.value < found.low
                assert too_low or (found.high is not None and found.value > found.high)


def test_a_new_result_replaces_the_old_one(client):
    session_id = store(1, [a_shot(1, 150), a_shot(2, 150)])
    with Session(get_engine()) as db:
        result = Analysis(
            frame_aspect=1.78, court=None, movement=None, shots=[a_shot(1, 120)], fixes=[]
        )
        save_analysis(db, db.get(SessionRow, session_id), result)
    shots = client.get(f"/api/sessions/{session_id}").json()["shots"]
    assert [shot["measurements"][0]["value"] for shot in shots] == [120]


def test_analysis_must_be_consistent():
    good = {"frame_aspect": 1.78, "court": None, "movement": None, "fixes": []}
    with pytest.raises(ValidationError, match="same number"):
        Analysis(**good, shots=[a_shot(1, 150), a_shot(1, 150)])
    fix = {"shot_type": "bandeja", "measure": "elbow_angle", "title": "t", "why": "w", "how": "h"}
    fix |= {"certainty": "sure", "shot_numbers": [9]}
    with pytest.raises(ValidationError, match="does not exist"):
        Analysis(**good | {"fixes": [fix]}, shots=[a_shot(1, 150)])


def test_history_is_empty_without_results(client):
    assert client.get("/api/history").json() == {
        "is_sample": False,
        "shot_types": [],
        "shot_type": None,
        "sessions": [],
        "measures": [],
    }


def test_history_averages_clear_measurements_oldest_first(client):
    store(20, [a_shot(1, 150), a_shot(2, 160)])
    store(5, [a_shot(1, 120), a_shot(2, 150), a_shot(3, 10, Certainty.NOT_SURE)])
    history = client.get("/api/history", params={"shot_type": "bandeja"}).json()
    assert [(s["title"], s["shots"]) for s in history["sessions"]] == [("Day 5", 3), ("Day 20", 2)]
    (elbow,) = history["measures"]
    assert elbow["key"] == "elbow_angle"
    assert [
        (p["recorded_on"], p["average"], p["shots"], p["in_range"]) for p in elbow["points"]
    ] == [("2026-01-05", 135, 2, 1), ("2026-01-20", 155, 2, 2)]


def test_history_picks_the_most_seen_shot_and_drops_samples_once_results_are_real(client):
    client.post("/api/samples")
    assert client.get("/api/history").json()["is_sample"] is True
    store(1, [a_shot(1, 150, type_=ShotType.SMASH)])
    history = client.get("/api/history").json()
    assert history["is_sample"] is False
    assert history["shot_type"] == "smash"
    assert history["shot_types"] == [{"type": "smash", "sessions": 1, "shots": 1}]
