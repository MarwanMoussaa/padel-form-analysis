"""Puts left and right back where the body model mixed them up.

Seen from behind, the body model calls a player's left side right in about a quarter of the frames.
It does so for a few frames at a time, and nobody turns around in a sixtieth of a second. So this
looks for the most believable order over the whole video: arms and legs should move little from one
frame to the next, and the model should be right more often than wrong. The upper and the lower half
of the body are judged apart, because sometimes only one of them is swapped.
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
APART = 0.005  # the same, for swapping only the upper or only the lower half
FAR_APART = 0.35  # seconds after which the last seen position says nothing

# Which halves are swapped: neither, the upper, the lower, both
CHOICES = np.array([(0, 0), (1, 0), (0, 1), (1, 1)], bool)
OWN_COST = np.array([0, TRUST + APART, TRUST + APART, 2 * TRUST])


def untangle(points: np.ndarray, times: np.ndarray, tall: np.ndarray) -> np.ndarray:
    """points: (frames, 23, 3) of one player. tall: the player's height in the same units."""
    halves = UPPER, LOWER
    seen = np.flatnonzero(np.isfinite(points[:, UPPER + LOWER, 0]).any(axis=1))
    if len(seen) < 2:
        return points
    sure = np.nan_to_num(points[..., 2])
    cost = OWN_COST.copy()
    came_from = np.zeros((len(seen), 4), int)
    # A half that is swapped in one frame and not in the other
    changes = CHOICES[:, None] != CHOICES[None]
    for n in range(1, len(seen)):
        a, b = seen[n - 1], seen[n]
        step = np.zeros((4, 4))
        if times[b] - times[a] <= FAR_APART:
            for h, joints in enumerate(halves):
                here = points[b, joints, :2]
                kept, turned = points[a][joints, :2], points[a][FLIP][joints, :2]
                weight = np.minimum(sure[a][joints], sure[b][joints])
                other = np.minimum(sure[a][FLIP][joints], sure[b][joints])
                stay = _moved(kept, here, weight, tall[b])
                change = _moved(turned, here, other, tall[b])
                step += np.where(changes[..., h], change, stay)
        total = cost[:, None] + step
        came_from[n] = total.argmin(axis=0)
        cost = total.min(axis=0) + OWN_COST
    choice = int(cost.argmin())
    out = points.copy()
    upper_points = [i for i in range(23) if i < 11]
    lower_points = [i for i in range(23) if i >= 11]
    for n in range(len(seen) - 1, -1, -1):
        for swapped, part in zip(CHOICES[choice], (upper_points, lower_points), strict=True):
            if swapped:
                out[seen[n]][part] = points[seen[n]][FLIP][part]
        choice = came_from[n, choice]
    return out


def _moved(a: np.ndarray, b: np.ndarray, weight: np.ndarray, tall: float) -> float:
    """How far the joints moved, in body heights, held down so one wild joint can't decide."""
    far = np.minimum(np.linalg.norm(a - b, axis=1) / tall, 0.15)
    there = np.isfinite(far)
    if not there.any() or weight[there].sum() < 0.1:
        return 0.0
    return float((far[there] * weight[there]).sum() / weight[there].sum())
