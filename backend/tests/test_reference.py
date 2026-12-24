"""How the professional shots are sorted, on made-up balls whose path is known."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.append(str(Path(__file__).parents[1] / "reference"))

from padeltracker100 import CAMERA, FILMED, arrival, flight, new_pictures  # noqa: E402

DEPTH = 2.5  # metres from the back glass to the player
HIT = 60


def path(*points):
    """The ball in every picture up to the hit, in the frame. It flies in a curve between points of
    (seconds before the hit, x, y, z), so it touches something at each one."""
    ball = np.full((HIT + 5, 2), np.nan)
    for (t0, *a), (t1, *b) in zip(points, points[1:], strict=False):
        for picture in range(HIT - round(t0 * FILMED), HIT - round(t1 * FILMED) + 1):
            t = (HIT - picture) / FILMED
            share = (t0 - t) / (t0 - t1)
            place = np.add(np.multiply(a, 1 - share), np.multiply(b, share))
            place[2] += 9.81 / 2 * (t0 - t) * (t - t1)
            ball[picture] = CAMERA.project(place)
    return ball


FAR = (1.6, 4, 16, 1)
ARRIVALS = {
    "volley": [(0.8, 4, 16, 1), (0, 6, DEPTH, 1.2)],
    "direct": [FAR, (0.4, 6, 5, 0), (0, 7, DEPTH, 0.8)],
    "side_glass": [FAR, (0.6, 7.5, 6, 0), (0.24, 9.9, 3.5, 0.9), (0, 8.6, DEPTH, 0.7)],
    "back_glass": [FAR, (0.8, 6, 3, 0), (0.4, 6.4, 0.1, 1.3), (0, 6.8, DEPTH, 0.7)],
}


@pytest.mark.parametrize("expected", ARRIVALS)
def test_how_the_ball_came_shows_in_its_path(expected):
    ball = path(*ARRIVALS[expected])
    last_hit = HIT - round(ARRIVALS[expected][0][0] * FILMED)
    assert arrival(ball, last_hit, HIT, DEPTH) == expected
    ball[last_hit + 5 : HIT - 5] = np.nan
    assert arrival(ball, last_hit, HIT, DEPTH) == ""


@pytest.mark.parametrize(("seconds", "expected"), [(0.9, "drive"), (2.0, "lob")])
def test_a_lob_climbs_higher_in_the_picture(seconds, expected):
    # The path ends at the hit, so turn it round: here the hit is the start
    ball = path((seconds, 5, DEPTH, 0.8), (0, 5, 17, 0))
    hit = HIT - round(seconds * FILMED)
    assert flight(ball, hit, len(ball)) == expected
    assert flight(ball, hit, hit + 4) == ""


def test_repeated_pictures_are_found_even_when_the_repeat_shifts():
    rng = np.random.default_rng(1)
    film = [np.append(place, 1) for place in np.cumsum(rng.normal(0.005, 0.001, (200, 2)), axis=0)]
    frames, repeats = [], []
    for picture in range(200):
        frames.append(film[picture])
        # Every sixth frame repeats, and a cut half way moves the count by two
        if (len(frames) - (0 if picture < 100 else 2)) % 6 == 5:
            repeats.append(len(frames))
            frames.append(film[picture])
    people = [{0: np.tile(place, (17, 1))} for place in frames]
    found = new_pictures(people, np.full((len(frames), 2), np.nan))
    wrong = np.setxor1d(found, np.setdiff1d(np.arange(len(frames)), repeats))
    assert all(abs(frame - 119) < 25 for frame in wrong)
