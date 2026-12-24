import numpy as np
import pytest

from app.sample_motion import ASPECT, CAMERA, FOCAL, PITCH, project
from app.schemas import PlayerPosition
from app.tracks import FLOOR_CORNERS, KEYPOINTS, Camera, PlayerTrack, Tracks


def sample_camera(bend: tuple[float, float] = (0.0, 0.0)) -> Camera:
    """The camera the sample data is drawn with, as a matrix."""
    cos, sin = np.cos(PITCH), np.sin(PITCH)
    turn = np.array([[1, 0, 0], [0, -sin, -cos], [0, cos, -sin]])
    lens = np.array([[FOCAL, 0, 0.5], [0, FOCAL * ASPECT, 0.5], [0, 0, 1]])
    return Camera(lens @ np.c_[turn, -turn @ np.array(CAMERA)], ASPECT, bend)


def tracks(frames: int = 5) -> Tracks:
    rng = np.random.default_rng(0)
    player = PlayerTrack(
        PlayerPosition.NEAR_RIGHT,
        rng.random((frames, len(KEYPOINTS), 3)),
        rng.random((frames, 4)),
        rng.random((frames, 2)),
    )
    player.keypoints[2] = np.nan
    return Tracks(
        fps=30,
        width=1920,
        height=1080,
        times=np.arange(frames) / 30,
        players=[player],
        ball=rng.random((frames, 3)),
        ball_filled=np.zeros(frames, bool),
        camera=sample_camera((0.1, 0.02)),
        models={"players": "test"},
    )


def test_projects_like_the_sample_camera():
    places = [(3.0, 2.0, 0.0), (7.5, 14.0, 1.2), (5.0, 10.0, 0.88)]
    expected = [project(p) for p in places]
    np.testing.assert_allclose(sample_camera().project(np.array(places)), expected, atol=1e-4)


def test_camera_position():
    np.testing.assert_allclose(sample_camera().position, CAMERA)


def test_a_point_and_one_coordinate_give_the_place():
    camera, place = sample_camera(), np.array([6.2, 3.4, 1.3])
    for axis in range(3):
        found = camera.on_plane(camera.project(place), axis, place[axis])
        np.testing.assert_allclose(found, place)


def test_a_point_above_the_horizon_is_not_on_the_floor():
    assert np.isnan(sample_camera().on_plane(np.array([0.5, 0.0]), 2, 0)).all()


def test_nothing_behind_the_camera_is_in_the_picture():
    assert np.isnan(sample_camera().project(np.array([5.0, -30.0, 1.0]))).all()


def test_lens_distortion_goes_both_ways():
    camera = sample_camera((0.12, 0.03))
    points = np.array([(0.5, 0.5), (0.02, 0.97), (0.9, 0.4)])
    np.testing.assert_allclose(camera.bend_back(camera.straighten(points)), points, atol=1e-6)
    assert not np.allclose(camera.straighten(points), points)


def test_saves_and_loads(tmp_path):
    before = tracks()
    before.save(tmp_path / "tracks.npz")
    after = Tracks.load(tmp_path / "tracks.npz")
    player = after.player(PlayerPosition.NEAR_RIGHT)
    np.testing.assert_allclose(player.keypoints, before.players[0].keypoints, atol=1e-6)
    np.testing.assert_allclose(after.times, before.times)
    np.testing.assert_allclose(
        after.camera.project(FLOOR_CORNERS), before.camera.project(FLOOR_CORNERS)
    )
    assert after.camera.bend == (0.1, 0.02)
    assert after.models == {"players": "test"}
    assert after.test_only
    assert after.player(PlayerPosition.FAR_LEFT) is None


def test_saves_without_a_camera(tmp_path):
    before = tracks()
    before.camera = None
    before.save(tmp_path / "tracks.npz")
    assert Tracks.load(tmp_path / "tracks.npz").camera is None


def test_refuses_arrays_that_do_not_line_up():
    good = tracks()
    with pytest.raises(ValueError, match="ball has shape"):
        Tracks(30, 1920, 1080, good.times, good.players, good.ball[:-1], good.ball_filled)
