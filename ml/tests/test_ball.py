import numpy as np
import pytest

torch = pytest.importorskip("torch")

from tracker.ball import fill_gaps, heat_maps, spots  # noqa: E402


class SeesRed(torch.nn.Module):
    """Stands in for the network: its heat map is bright where a frame is red."""

    def __init__(self):
        super().__init__()
        self.nothing = torch.nn.Parameter(torch.zeros(1))

    def forward(self, x):
        return (x[:, 3::3] - 0.5) * 20


@pytest.mark.parametrize("count", [1, 5, 8, 9, 12, 13, 30])
def test_every_frame_gets_its_own_heat_map(count):
    frames = np.zeros((count, 32, 64, 3), np.uint8)
    for t in range(count):
        frames[t, 10:13, 2 * t : 2 * t + 3, 0] = 255
    heat = list(heat_maps(SeesRed(), frames, np.zeros((32, 64, 3), np.uint8), batch=2))
    assert len(heat) == count
    for t, one in enumerate(heat):
        x, y, sure = spots(one)[0] * (64, 32, 1)
        assert (x, y) == pytest.approx((2 * t + 1.5, 11.5), abs=0.01)
        assert sure > 0.9


def test_no_video_gives_no_heat_maps():
    assert not list(heat_maps(SeesRed(), [], np.zeros((32, 64, 3), np.uint8)))


def test_lists_the_brightest_blob_first():
    heat = np.zeros((20, 20))
    heat[2:5, 2:5], heat[10:13, 14:17] = 0.6, 0.9
    found = spots(heat) * (20, 20, 1)
    np.testing.assert_allclose(found[:2], [(15.5, 11.5, 0.9), (3.5, 3.5, 0.6)])
    assert np.isnan(found[2:]).all()
    assert np.isnan(spots(np.full((20, 20), 0.01))).all()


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
