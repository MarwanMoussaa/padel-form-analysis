import numpy as np

from tracker.path import drop_bodies, fill_gaps, follow_ball

FRAMES, ASPECT = 60, 16 / 9
TIMES = np.arange(FRAMES) / 60


def flight():
    """Up and down across the picture."""
    s = np.linspace(0, 1, FRAMES)
    return np.c_[0.2 + 0.5 * s, 0.6 - 1.2 * s + 1.2 * s**2]


def spots(ball, bright, noise=2):
    rng = np.random.default_rng(3)
    out = np.full((FRAMES, 5, 3), np.nan)
    out[:, 0] = np.c_[ball, bright]
    for k in range(1, 1 + noise):
        out[:, k] = np.c_[rng.random((FRAMES, 2)), rng.uniform(0.1, 0.35, FRAMES)]
    brightest_first = np.argsort(-np.nan_to_num(out[..., 2]), axis=1)
    return np.take_along_axis(out, brightest_first[..., None], 1)


def test_follows_a_faint_ball_among_stray_spots():
    ball = flight()
    found = follow_ball(spots(ball, np.full(FRAMES, 0.4)), TIMES, ASPECT)
    right = np.linalg.norm(found[:, :2] - ball, axis=1) < 0.001
    assert right.mean() > 0.95


def test_bridges_frames_without_a_spot_but_does_not_fill_them():
    ball, bright = flight(), np.full(FRAMES, 0.6)
    ball[30:33] = np.nan
    found = follow_ball(spots(ball, bright, noise=0), TIMES, ASPECT)
    assert np.isnan(found[30:33, 0]).all()
    assert np.isfinite(found[33:, 0]).all()


def test_ignores_a_faint_lamp():
    wobble = np.random.default_rng(0).normal(0, 0.0005, (FRAMES, 2))
    still = np.tile((0.4, 0.2), (FRAMES, 1)) + wobble
    assert np.isnan(follow_ball(spots(still, np.full(FRAMES, 0.45), 0), TIMES, ASPECT)).all()


def test_keeps_a_bright_spot_that_is_on_no_path():
    nothing = np.full((FRAMES, 2), np.nan)
    seen = spots(nothing, np.zeros(FRAMES), 0)
    seen[20, 0] = 0.3, 0.7, 0.9
    found = follow_ball(seen, TIMES, ASPECT)
    assert np.flatnonzero(np.isfinite(found[:, 0])).tolist() == [20]


def test_ignores_stray_spots():
    nothing = np.full((FRAMES, 2), np.nan)
    assert np.isnan(follow_ball(spots(nothing, np.zeros(FRAMES), 3), TIMES, ASPECT)).mean() > 0.9


def test_a_hit_starts_a_new_path():
    ball = flight()
    ball[30:, 0] = 2 * ball[30, 0] - ball[30:, 0]
    found = follow_ball(spots(ball, np.full(FRAMES, 0.7), 0), TIMES, ASPECT)
    assert np.isfinite(found[:, 0]).mean() > 0.95


def test_drops_faces_and_belts_but_not_a_ball_beside_the_body():
    points = np.full((1, 1, 23, 3), 0.9)
    points[0, 0, [5, 6], :2] = (0.48, 0.4), (0.52, 0.4)
    points[0, 0, [11, 12], :2] = (0.49, 0.6), (0.51, 0.6)
    face, belt, beside = (0.5, 0.32, 0.6), (0.5, 0.59, 0.4), (0.57, 0.5, 0.3)
    in_front = (0.5, 0.5, 0.55)
    seen = np.array([[face, in_front, belt, beside, (np.nan,) * 3]])
    kept = drop_bodies(seen, points, ASPECT)[0]
    np.testing.assert_allclose(kept[:2], [in_front, beside])
    assert np.isnan(kept[2:]).all()


def test_keeps_every_spot_when_no_player_is_seen():
    seen = spots(flight(), np.full(FRAMES, 0.4))
    nobody = np.full((2, FRAMES, 23, 3), np.nan)
    np.testing.assert_array_equal(drop_bodies(seen, nobody, ASPECT), seen)


def falling(frames=20):
    times = np.arange(frames) / 60
    return np.c_[0.2 + times, 0.3 + 2 * times**2, np.ones(frames)], times


def test_fills_a_short_gap_along_the_curve():
    true, times = falling()
    ball = true.copy()
    ball[8:12] = np.nan
    filled = fill_gaps(ball, times)
    assert np.flatnonzero(filled).tolist() == [8, 9, 10, 11]
    np.testing.assert_allclose(ball[8:12, :2], true[8:12, :2], atol=0.002)
    assert (ball[8:12, 2] == 0).all()


def test_leaves_a_long_gap_and_the_ends_empty():
    ball, times = falling(60)
    ball[:3], ball[20:40], ball[57:] = np.nan, np.nan, np.nan
    assert not fill_gaps(ball, times).any()
    assert np.isnan(ball[25, 0])
