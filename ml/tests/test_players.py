import numpy as np

from app.sample_motion import project
from app.schemas import PlayerPosition as P
from tracker.court import COURT_POINTS, calibrate
from tracker.players import People, follow, standing

SIZE = np.array([1920, 1080])
CAMERA = calibrate({n: tuple(np.array(project(p)) * SIZE) for n, p in COURT_POINTS.items()}, *SIZE)
KITS = np.eye(64)[[1, 2, 3, 4]] * 0.6 + np.eye(64)[0] * 0.4


def person(x, y):
    """The box of someone 1.8 m tall standing at x, y."""
    foot = np.array(project((x, y, 0))) * SIZE
    head = np.array(project((x, y, 1.8))) * SIZE
    half = (foot[1] - head[1]) * 0.2
    return [foot[0] - half, head[1], foot[0] + half, foot[1]]


def frames(paths, hidden=(), extra=()):
    """paths: (players, frames, 2). Shuffles the people so their order says nothing."""
    rng, out, truth = np.random.default_rng(0), [], []
    for t in range(paths.shape[1]):
        who = [i for i in range(4) if (i, t) not in hidden]
        spots = [person(*paths[i, t]) for i in who] + [person(*e) for e in extra]
        looks = [KITS[i] for i in who] + [np.eye(64)[9]] * len(extra)
        order = rng.permutation(len(spots))
        out.append(People(np.array(spots)[order], np.full(len(spots), 0.9), np.array(looks)[order]))
        names = np.array(who + [-1] * len(extra))[order]
        truth.append({n: int(np.flatnonzero(names == n)[0]) for n in who})
    return out, truth


def walking(n=120):
    t = np.linspace(0, 1, n)
    return np.stack(
        [
            np.c_[2 + 3 * t, 2 + 5 * t],
            np.c_[8 - 2 * t, 3 + 0 * t],
            np.c_[3 + 0 * t, 17 - 4 * t],
            np.c_[7 + t, 18 - 1 * t],
        ]
    )


def check(found, truth, frames_to_check):
    for i, name in enumerate([P.NEAR_LEFT, P.NEAR_RIGHT, P.FAR_LEFT, P.FAR_RIGHT]):
        for t in frames_to_check:
            assert found[name][t] == truth[t].get(i, -1), (name, t)


def test_keeps_each_player_apart():
    people, truth = frames(walking())
    check(follow(people, CAMERA, *SIZE), truth, range(120))


def test_ignores_people_outside_the_court():
    people, truth = frames(walking(), extra=[(-3.0, 8.0), (14.0, 12.0)])
    check(follow(people, CAMERA, *SIZE), truth, range(120))


def test_finds_a_player_again_after_being_hidden():
    hidden = {(0, t) for t in range(40, 52)} | {(2, t) for t in range(60, 100)}
    people, truth = frames(walking(), hidden)
    check(follow(people, CAMERA, *SIZE), truth, [*range(40), *range(55, 60), *range(101, 120)])


def test_knows_the_players_after_they_change_ends():
    paths = walking()
    paths[:, 60:] = paths[[2, 3, 0, 1], 60:]
    people, truth = frames(paths)
    check(follow(people, CAMERA, *SIZE), truth, range(120))


def test_says_nothing_without_four_players():
    people, _ = frames(walking(), hidden={(3, t) for t in range(120)})
    assert follow(people, CAMERA, *SIZE) == {}


def test_places_a_player_by_the_ankles_then_the_box():
    box = np.array([person(3, 4), person(3, 4), person(3, 4)]) / np.tile(SIZE, 2)
    # A box that ends at the net points to a place far behind the court
    box[2, 3] = project((3, 30, 0))[1]
    points = np.zeros((3, 23, 3))
    points[0, 15], points[0, 16] = (*project((2.8, 4, 0.08)), 0.9), (*project((3.4, 4, 0.08)), 0.9)
    places = standing(points, box, CAMERA)
    np.testing.assert_allclose(places[0], (3.1, 4), atol=0.05)
    np.testing.assert_allclose(places[1], (3, 4), atol=0.05)
    assert np.isnan(places[2]).all()
