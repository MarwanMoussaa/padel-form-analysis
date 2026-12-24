import datetime as dt

import pytest

from app.config import get_settings
from app.sample_footage import FilmedHit, FilmedSample, FilmedSamples
from app.sample_motion import FPS, Faults, SampleShot, camera, film
from app.schemas import Handedness, Movement, PlayerPosition, SessionKind, ShotType


@pytest.fixture
def footage(client, clip):
    """A computer that has footage for one sample: a stiff-legged forehand, hit too close."""
    folder = get_settings().sample_dir
    folder.mkdir()
    shot = SampleShot(ShotType.FOREHAND, (6, 2), 0, Faults(straight_legs=0.19, bent_arm=60))
    film([(2, shot)], camera()).save(folder / "sample-1.npz")
    (folder / "sample-1.mp4").write_bytes(clip)
    sample = FilmedSample(
        name="sample-1",
        title="Filmed",
        day=dt.date(2026, 1, 1),
        kind=SessionKind.MATCH,
        position=PlayerPosition.NEAR_RIGHT,
        handedness=Handedness.RIGHT,
        movement=Movement(distance_m=10, net_share=0),
        hits=[FilmedHit(frame=2 * FPS, type=ShotType.FOREHAND)],
    )
    (folder / "samples.json").write_bytes(FilmedSamples.dump_json([sample]))
    return folder


def test_samples_show_real_footage_where_there_is_some(client, footage, clip):
    client.post("/api/samples").raise_for_status()
    (session,) = client.get("/api/sessions").json()
    assert (session["id"], session["title"], session["is_sample"]) == ("sample-1", "Filmed", True)
    assert (session["video"]["width"], session["video"]["fps"]) == (320, 60)
    assert client.get("/api/sessions/sample-1/video").content == clip


def test_one_miss_is_enough_for_a_tip_in_a_filmed_sample(client, footage):
    client.post("/api/samples")
    fixes = client.get("/api/sessions/sample-1").json()["fixes"]
    assert "hip_height" in [fix["measure"] for fix in fixes]
    shot = client.get("/api/sessions/sample-1/shots/1").json()
    for fix in fixes:
        found = next(m for m in shot["measurements"] if m["key"] == fix["measure"])
        assert found["value"] < (found["low"] or -999) or found["value"] > (found["high"] or 999)


def test_tips_in_a_filmed_sample_are_no_surer_than_in_a_real_report(client, footage):
    client.post("/api/samples")
    fixes = client.get("/api/sessions/sample-1").json()["fixes"]
    certainty = {fix["measure"]: fix["certainty"] for fix in fixes}
    assert certainty == {"hip_height": "sure", "ball_distance": "not_sure"}


@pytest.mark.parametrize("path", ["/api/samples", "/api/sessions/sample-1"])
def test_removing_a_filmed_sample_keeps_its_footage(client, footage, path):
    client.post("/api/samples")
    assert client.delete(path).status_code == 204
    assert client.get("/api/sessions").json() == []
    assert (footage / "sample-1.mp4").is_file()
    assert client.post("/api/samples").status_code == 204
