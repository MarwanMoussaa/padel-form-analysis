import numpy as np

from tracker.sides import FLIP, PAIRS, untangle


def person(frames=240):
    """Someone 150 pixels tall, seen from behind, who sways, walks and swings an arm."""
    rng = np.random.default_rng(0)
    t = np.arange(frames) / 60
    rest = np.c_[np.zeros(23), np.linspace(10, 150, 23)]
    for left, right in PAIRS:
        aside = rng.uniform(10, 25)
        rest[left], rest[right] = (-aside, 7 * left), (aside, 7 * left)
    points = np.repeat(rest[None], frames, 0) + np.c_[60 * np.sin(t), 5 * np.cos(3 * t)][:, None]
    points[:, 10] += np.c_[50 * np.sin(6 * t), 40 * np.cos(6 * t)]
    points += rng.normal(0, 1.5, points.shape)
    sure = np.full((frames, 23), 0.9)
    sure[:, :3] = 0.05
    return np.dstack([points, sure]), t


def swap(points, frames):
    out = points.copy()
    out[frames] = points[frames][:, FLIP]
    return out


def test_flip_is_its_own_opposite():
    assert (FLIP[FLIP] == np.arange(23)).all()
    assert FLIP[0] == 0


def test_puts_swapped_frames_back():
    points, times = person()
    bad = np.r_[20:35, 90:91, 150:200]
    fixed = untangle(swap(points, bad), times, np.full(len(times), 150.0))
    np.testing.assert_allclose(fixed, points)


def test_leaves_a_clean_track_alone():
    points, times = person()
    points[50:60] = np.nan
    np.testing.assert_allclose(untangle(points, times, np.full(len(times), 150.0)), points)


def test_judges_each_part_by_itself_after_a_long_gap():
    points, times = person()
    points[80:160] = np.nan
    bad = np.r_[10:20, 170:180]
    fixed = untangle(swap(points, bad), times, np.full(len(times), 150.0))
    np.testing.assert_allclose(fixed, points)


def test_believes_the_face_when_most_frames_are_swapped():
    points, times = person()
    bad = np.r_[0:90, 120:240]
    fixed = untangle(swap(points, bad), times, np.full(len(times), 150.0))
    np.testing.assert_allclose(fixed, points)
