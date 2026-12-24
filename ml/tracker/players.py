"""Follows the four players through a video.

A padel court always holds the same four people, two on each side of the net. So instead of
opening and closing tracks as a general tracker does, this keeps four places and decides which
person found in each frame fills which place.
"""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import linear_sum_assignment

from app.schemas import PlayerPosition
from app.tracks import COURT_LENGTH, COURT_WIDTH, Camera

NET = COURT_LENGTH / 2
NET_HEIGHT = 0.92
ANKLE = 0.08  # metres an ankle is above the floor
AT_NET = 1.5  # metres from the net within which the feet may seem to be on the other side
OUTSIDE = 1.0  # metres a player's feet may seem to be outside the walls
STEP_FAR = 0.9  # largest move between two frames, in body heights, growing while unseen
LOST = 20  # frames after which a player may turn up anywhere, and is known by their clothes
LOOKS_WEIGHT = 0.6
OTHER_LOOKS = 0.5  # share of the colours that differ, from which it must be someone else


@dataclass
class People:
    """The people found in one frame."""

    boxes: np.ndarray  # (people, 4) pixels: left, top, right, bottom
    scores: np.ndarray  # (people,)
    looks: np.ndarray  # (people, bins) colour of the clothes, each row adding up to 1


def looks_of(picture: np.ndarray, boxes: np.ndarray) -> np.ndarray:
    """A coarse colour histogram of each person's shirt and shorts."""
    out = np.zeros((len(boxes), 64), np.float32)
    for i, (left, top, right, bottom) in enumerate(boxes):
        w, h = right - left, bottom - top
        rows = slice(max(0, int(top + 0.18 * h)), max(1, int(top + 0.6 * h)))
        cols = slice(max(0, int(left + 0.25 * w)), max(1, int(right - 0.25 * w)))
        colours = picture[rows, cols].reshape(-1, 3) // 64
        if len(colours):
            bins = colours @ np.array([16, 4, 1])
            out[i] = np.bincount(bins, minlength=64) / len(colours)
    return out


def feet_on_court(boxes: np.ndarray, camera: Camera, width: int, height: int) -> np.ndarray:
    """Court x and y under the bottom middle of each box, or NaN when that is not on the floor."""
    feet = np.c_[(boxes[:, 0] + boxes[:, 2]) / 2 / width, boxes[:, 3] / height]
    return camera.on_plane(camera.straighten(feet), 2, 0)[:, :2]


def places_of(boxes: np.ndarray, camera: Camera, width: int, height: int) -> np.ndarray:
    """Like `feet_on_court`, with a rough place for players whose feet the net hides.

    From a low camera the net covers the legs of the far players, so their boxes end at the net.
    They are put in the middle of the far half, which is enough to know who is on the court.
    """
    places = feet_on_court(boxes, camera, width, height)
    ends = camera.straighten(np.c_[(boxes[:, 0] + boxes[:, 2]) / 2 / width, boxes[:, 3] / height])
    at_net = camera.on_plane(ends, 1, NET)
    beyond = ~(places[:, 1] < COURT_LENGTH + OUTSIDE)
    cut = beyond & (at_net[:, 0] > 0) & (at_net[:, 0] < COURT_WIDTH)
    cut &= (at_net[:, 2] > 0) & (at_net[:, 2] < NET_HEIGHT + 0.1)
    places[cut] = camera.on_plane(ends[cut], 1, 1.5 * NET)[:, :2]
    return places


def on_court(places: np.ndarray) -> np.ndarray:
    x, y = places[:, 0], places[:, 1]
    inside_x = (x > -OUTSIDE) & (x < COURT_WIDTH + OUTSIDE)
    return inside_x & (y > -OUTSIDE) & (y < COURT_LENGTH + OUTSIDE)


def standing(points: np.ndarray, boxes: np.ndarray, camera: Camera) -> np.ndarray:
    """Court x and y between the ankles, or under the box when the ankles are unclear.

    points (frames, 23, 3) and boxes (frames, 4) are fractions of the frame. NaN when the feet are
    hidden, which shows as a place outside the court.
    """
    ankles = points[:, 15:17]
    clear = (ankles[..., 2] > 0.3).all(axis=1)
    from_ankles = camera.on_plane(camera.straighten(ankles[..., :2].mean(axis=1)), 2, ANKLE)
    places = np.where(clear[:, None], from_ankles[:, :2], feet_on_court(boxes, camera, 1, 1))
    return np.where(on_court(places)[:, None], places, np.nan)


def follow(frames: list[People], camera: Camera, width: int, height: int) -> dict:
    """Which person in each frame is which player.

    Returns the starting position of each player, with the index of the person per frame, or -1.
    """
    places = [places_of(f.boxes, camera, width, height) for f in frames]
    kept = [np.flatnonzero(on_court(p)) for p in places]
    start = _first_full_frame(frames, places, kept)
    if start is None:
        return {}
    near = sorted(start[1], key=lambda i: places[start[0]][i, 0])
    far = sorted(start[2], key=lambda i: places[start[0]][i, 0])
    names = [
        PlayerPosition.NEAR_LEFT,
        PlayerPosition.NEAR_RIGHT,
        PlayerPosition.FAR_LEFT,
        PlayerPosition.FAR_RIGHT,
    ]
    first = [*near, *far]
    index = np.full((len(names), len(frames)), -1)
    for order in (range(start[0], len(frames)), range(start[0], -1, -1)):
        _walk(order, first, index, frames, places, kept)
    return dict(zip(names, index, strict=True))


def _first_full_frame(frames, places, kept) -> tuple[int, np.ndarray, np.ndarray] | None:
    """The first frame that shows two clear people on each side of the net."""
    for t, people in enumerate(frames):
        sure = kept[t][people.scores[kept[t]] > 0.5]
        near = sure[places[t][sure, 1] < NET]
        far = sure[places[t][sure, 1] >= NET]
        if len(near) == 2 and len(far) == 2:
            return t, near, far
    return None


def _walk(order: range, first: list[int], index: np.ndarray, frames, places, kept) -> None:
    """Follow the players from one frame to the next, forwards or backwards."""
    t0 = order[0]
    boxes = frames[t0].boxes[first].astype(float)
    looks = frames[t0].looks[first].astype(float)
    near = places[t0][first, 1] < NET
    speed = np.zeros((len(first), 2))
    unseen = np.zeros(len(first), int)
    index[:, t0] = first
    for t in order[1:]:
        found = kept[t]
        new = frames[t].boxes[found]
        middle, new_middle = _middle(boxes), _middle(new)
        tall = boxes[:, 3] - boxes[:, 1]
        # Expect the same speed as before, trusted less the longer the player is out of sight
        expected = middle + speed * np.minimum(unseen + 1, 5)[:, None]
        apart = np.linalg.norm(expected[:, None] - new_middle[None], axis=2) / tall[:, None]
        size = np.abs(np.log((new[:, 3] - new[:, 1])[None] / tall[:, None]))
        colour = 0.5 * np.abs(looks[:, None] - frames[t].looks[found][None]).sum(2)
        cost = apart + size + LOOKS_WEIGHT * colour
        reach = STEP_FAR * (1 + 0.15 * np.minimum(unseen, LOST))
        # Nobody crosses the net during a rally, so a lost player is looked for on their own side
        depth = places[t][found, 1]
        side = (near[:, None] == (depth < NET)[None]) | (np.abs(depth - NET) < AT_NET)[None]
        allowed = (apart < reach[:, None]) & (side | (unseen[:, None] < 3)) & (colour < OTHER_LOOKS)
        rows, cols = linear_sum_assignment(np.where(allowed, cost, 1e3))
        good = allowed[rows, cols]
        rows, cols = rows[good], cols[good]
        # Two or more gone at once is a cut in the video. Then, and after a long absence, such as
        # a change of ends, only the clothes can tell who is who.
        gone = np.setdiff1d(np.arange(len(first)), rows)
        if len(gone) < 2 or len(found) < len(first):
            gone = gone[unseen[gone] >= LOST]
        free = np.setdiff1d(np.arange(len(found)), cols)
        free = free[frames[t].scores[found[free]] > 0.5]
        if len(gone) and len(free):
            back, there = linear_sum_assignment(colour[np.ix_(gone, free)])
            rows, cols = np.r_[rows, gone[back]], np.r_[cols, free[there]]
            speed[gone[back]] = 0
            middle[gone[back]] = new_middle[free[there]]
        seen = np.zeros(len(first), bool)
        for i, j in zip(rows, cols, strict=True):
            index[i, t] = found[j]
            moved = (new_middle[j] - middle[i]) / (unseen[i] + 1)
            speed[i] = 0.6 * speed[i] + 0.4 * moved
            boxes[i] = new[j]
            looks[i] = 0.97 * looks[i] + 0.03 * frames[t].looks[found[j]]
            if abs(depth[j] - NET) > AT_NET:
                near[i] = depth[j] < NET
            seen[i] = True
        unseen = np.where(seen, 0, unseen + 1)


def _middle(boxes: np.ndarray) -> np.ndarray:
    return np.c_[(boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2]
