"""Puts left and right back where the body model mixed them up.

Seen from behind, the body model calls a player's left side right in about a quarter of the frames.
It does so for a few frames at a time, and nobody turns around in a sixtieth of a second. So this
looks for the most believable order over the whole video: arms and legs should move little from one
frame to the next, and the model should be right more often than wrong.
"""

import numpy as np

# Pairs of app.tracks.KEYPOINTS, left then right
PAIRS = [(1, 2), (3, 4), (5, 6), (7, 8), (9, 10), (11, 12), (13, 14), (15, 16)]
PAIRS += [(17, 20), (18, 21), (19, 22)]
FLIP = np.arange(23)
for left, right in PAIRS:
    FLIP[left], FLIP[right] = right, left
UPPER = [5, 6, 7, 8, 9, 10]
LOWER = [11, 12, 13, 14, 15, 16]

TRUST = 0.005  # how much one frame's own answer counts, in body heights of movement
FAR_APART = 0.35  # seconds after which the last seen position says nothing


def untangle(points: np.ndarray, times: np.ndarray, tall: np.ndarray) -> np.ndarray:
    """points: (frames, 23, 3) of one player. tall: the player's height in the same units.

    Arms and legs are put right together, because the model swaps the whole body at once.
    """
    joints = UPPER + LOWER
    seen = np.flatnonzero(np.isfinite(points[:, joints, 0]).any(axis=1))
    if len(seen) < 2:
        return points
    sure = np.nan_to_num(points[..., 2])
    # What each choice has cost so far: 0 keeps the model's sides, 1 swaps them
    cost = np.array([0.0, TRUST])
    came_from = np.zeros((len(seen), 2), int)
    for n in range(1, len(seen)):
        a, b = seen[n - 1], seen[n]
        gap = times[b] - times[a]
        if gap > FAR_APART:
            keep = change = 0.0
        else:
            weight = np.minimum(sure[a][joints], sure[b][joints])
            swapped = np.minimum(sure[a][FLIP][joints], sure[b][joints])
            here = points[b, joints, :2]
            keep = _moved(points[a, joints, :2], here, weight, tall[b])
            change = _moved(points[a][FLIP][joints, :2], here, swapped, tall[b])
        step = np.array([[keep, change], [change, keep]])
        total = cost[:, None] + step
        came_from[n] = total.argmin(axis=0)
        cost = total.min(axis=0) + (0.0, TRUST)
    choice = int(cost.argmin())
    out = points.copy()
    for n in range(len(seen) - 1, -1, -1):
        if choice:
            out[seen[n]] = points[seen[n]][FLIP]
        choice = came_from[n, choice]
    return out


def _moved(a: np.ndarray, b: np.ndarray, weight: np.ndarray, tall: float) -> float:
    """How far the joints moved, in body heights, held down so one wild joint can't decide."""
    far = np.minimum(np.linalg.norm(a - b, axis=1) / tall, 0.15)
    there = np.isfinite(far)
    if not there.any() or weight[there].sum() < 0.1:
        return 0.0
    return float((far[there] * weight[there]).sum() / weight[there].sum())
