import numpy as np
import pytest

from tracker.court import COURT_POINTS, _camera, _looking_at, calibrate

SIZE = np.array([1920, 1080])


def marks_from(position, f, bend, names, noise=0.0):
    position = np.array(position, float)
    p = np.r_[np.log(f), _looking_at(position, np.array([5, 9, 0.5])), position, bend]
    camera = _camera(p, 1920 / 1080)
    rng = np.random.default_rng(1)
    pixels = camera.bend_back(camera.project(np.array([COURT_POINTS[n] for n in names]))) * SIZE
    return {n: tuple(q + rng.normal(0, noise, 2)) for n, q in zip(names, pixels, strict=True)}


ALL = [n for n in COURT_POINTS if "glass" not in n]
LOW_VIEW = [n for n in COURT_POINTS if n.startswith(("far", "net")) or "service" in n]


@pytest.mark.parametrize(
    ("position", "f", "bend", "names"),
    [
        ((5, -15.5, 7.6), 1.4, 0.0, ALL),
        ((4.2, -2.5, 3.2), 0.75, 0.08, LOW_VIEW),
        ((5, -3, 1.45), 0.7, 0.0, LOW_VIEW),
        ((-6, 9, 3), 0.7, 0.0, LOW_VIEW),
    ],
)
def test_finds_the_camera(position, f, bend, names):
    camera = calibrate(marks_from(position, f, bend, names), 1920, 1080)
    np.testing.assert_allclose(camera.position, position, atol=0.05)
    assert camera.error_px < 0.5


def test_marks_a_pixel_or_two_off_still_give_good_places():
    names = LOW_VIEW
    exact = calibrate(marks_from((5, -3, 3), 0.75, 0.05, names), 1920, 1080)
    rough = calibrate(marks_from((5, -3, 3), 0.75, 0.05, names, noise=1.5), 1920, 1080)
    spots = np.array([(3.0, 2.0, 0), (7.0, 6.0, 0), (5.0, 9.0, 0)])
    found = rough.on_plane(exact.project(spots), 2, 0)
    assert np.linalg.norm(found - spots, axis=1).max() < 0.1


def test_needs_enough_marks():
    with pytest.raises(ValueError, match="at least"):
        calibrate({"near_left": (0, 0)}, 1920, 1080)
