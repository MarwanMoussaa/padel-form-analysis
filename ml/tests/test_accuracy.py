import numpy as np

from accuracy.bodies import Fit, fit_stretch, flat_angle
from accuracy.mocap import JOINTS, angle, read_bvh
from accuracy.run_bodies import placed
from app.tracks import Camera
from tests.test_players import CAMERA, SIZE

BVH = """HIERARCHY
ROOT Hips
{
 OFFSET 0 0 0
 CHANNELS 6 Xposition Yposition Zposition Yrotation Xrotation Zrotation
 JOINT Knee
 {
  OFFSET 0 -0.4 0
  CHANNELS 3 Yrotation Xrotation Zrotation
  End Site
  {
   OFFSET 0 -0.4 0
  }
 }
}
MOTION
Frames: 2
Frame Time: 0.02
0 0.9 0 0 0 0 0 0 0
1 0.9 2 0 0 0 0 90 0
"""


def test_reads_motion_capture(tmp_path):
    (tmp_path / "a.bvh").write_text(BVH)
    fps, joints = read_bvh(tmp_path / "a.bvh")
    assert round(fps) == 50
    np.testing.assert_allclose(joints["Hips"], [(0, 0, 0.9), (1, -2, 0.9)], atol=1e-9)
    np.testing.assert_allclose(joints["Knee"], [(0, 0, 0.5), (1, -2, 0.5)], atol=1e-9)
    foot = joints["end of Knee"]
    np.testing.assert_allclose(foot, [(0, 0, 0.1), (1, -1.6, 0.5)], atol=1e-9)
    bent = angle(joints["Hips"], joints["Knee"], foot)
    np.testing.assert_allclose(bent, [180, 90], atol=1e-6)


def test_finds_a_known_error():
    """A captured body seen by the camera with 3 cm of noise must come out as 3 cm off."""
    rng, fps = np.random.default_rng(0), 60
    t = np.arange(0, 12, 1 / fps)
    rest = np.array(
        [
            *[(-0.2, 0, 1.45), (0.2, 0, 1.45), (-0.4, 0.1, 1.2), (0.45, 0.1, 1.2)],
            *[(-0.3, 0.35, 1.1), (0.4, 0.35, 1.0), (-0.1, 0, 0.95), (0.1, 0, 0.95)],
            *[(-0.15, 0.1, 0.5), (0.17, 0.1, 0.5), (-0.2, 0, 0.1), (0.2, 0, 0.1)],
        ]
    )
    wave = np.stack([np.sin(t * f + i) for i in range(12) for f in (1.3, 2.1, 3.7)], 1)
    body = (
        rest + 0.12 * wave.reshape(len(t), 12, 3) + np.c_[0.8 * np.sin(t), t * 0.1, 0 * t][:, None]
    )
    joints = {name: body[:, i] for i, name in enumerate(JOINTS)}
    part = slice(5 * fps, 7 * fps)
    turn, camera = 1.0, Camera(CAMERA.matrix, CAMERA.aspect, (0.05, 0.0))
    c, s = np.cos(turn), np.sin(turn)
    there = body[part] - np.r_[body[part][:, 6:8, :2].mean((0, 1)), 0]
    there = there @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + (3, 2.5, 0)
    pixels = camera.project(there) * SIZE
    metre = 10 * np.linalg.norm(camera.project(there + (0.1, 0, 0)) * SIZE - pixels, axis=-1).mean()
    pixels = pixels + rng.normal(0, 0.03 * metre / np.sqrt(np.pi / 2), pixels.shape)
    seen = np.dstack([camera.bend_back(pixels / SIZE) * SIZE, np.ones(pixels.shape[:2])])
    guess = (turn + 0.3, 3.3, 2.9)
    fit, _ = fit_stretch(seen, t[part] - 5, joints, fps, camera, SIZE, 4.95, guess)
    assert abs(fit.shift - 5) < 0.01
    assert abs(np.nanmean(fit.metres) - 0.03) < 0.003
    assert flat_angle(seen, 1, "elbow").shape == (len(t[part]),)


def test_fades_between_stretches():
    """Two stretches placed 40 cm apart must not make the body jump."""
    fits = [
        (slice(60 * i, 60 * i + 120), Fit(i, 0, None, None, np.full((120, 12, 3), 0.4 * i)))
        for i in range(2)
    ]
    places = placed(fits, 200)
    assert np.abs(np.diff(places[:180, 0, 0])).max() < 0.01
    assert places[0, 0, 0] == 0
    np.testing.assert_allclose(places[179], 0.4)
    assert np.isnan(places[180:]).all()
