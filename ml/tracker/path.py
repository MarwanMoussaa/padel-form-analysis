"""Follows the ball from frame to frame through several possible spots.

The network marks many real balls only faintly. A faint spot alone means little, but five in a row
along a smooth line are a ball. So this links spots into paths, and where no spot is bright enough
to trust alone, it takes the one on a path that moves like a ball. A hit or a bounce ends one path
and starts the next.
"""

from dataclasses import dataclass, field

import numpy as np

FAINTEST = 0.1  # spots below this are ignored
BRIGHT = 0.5  # a spot above this is the ball, whatever the paths say
FASTEST = 2.5  # frame widths a second
GAP = 0.09  # seconds a path may go without a spot
WANDER = 0.012  # frame widths a spot may be from where the path was heading, plus
TURNS = 0.35  # this share of the distance the ball moves between two spots

FEWEST = 5  # spots in a path
SUREST = 1.5  # what the spots of a path must add up to
TYPICAL = 0.3  # how bright they must be on average
MOVES = 0.015  # frame widths a path must cover. Lamps and logos stay where they are

LONGEST_GAP = 0.2  # seconds: longer than this, the ball may have bounced or been hit unseen


@dataclass
class Path:
    frames: list[int] = field(default_factory=list)
    picks: list[int] = field(default_factory=list)
    places: list[np.ndarray] = field(default_factory=list)
    time: float = 0.0
    speed: np.ndarray | None = None
    sure: float = 0.0

    def add(self, frame: int, pick: int, place: np.ndarray, time: float, sure: float) -> None:
        if self.places:
            new = (place - self.places[-1]) / (time - self.time)
            self.speed = new if self.speed is None else 0.3 * self.speed + 0.7 * new
        self.frames.append(frame)
        self.picks.append(pick)
        self.places.append(place)
        self.time, self.sure = time, self.sure + sure

    def is_ball(self) -> bool:
        if len(self.frames) < FEWEST or self.sure < max(SUREST, TYPICAL * len(self.frames)):
            return False
        places = np.array(self.places)
        return bool(np.linalg.norm(places.max(axis=0) - places.min(axis=0)) >= MOVES)


def drop_bodies(spots: np.ndarray, points: np.ndarray, aspect: float) -> np.ndarray:
    """Leave out spots on a player's head, and faint ones on the trunk.

    When a player hides the ball, the network tends to mark a face, a logo or a belt instead.
    points: (players, frames, 23, 3) body points as fractions of the frame.
    """
    shape = np.array([1, 1 / aspect])
    places = spots[..., :2] * shape
    on_head, on_trunk = np.zeros(spots.shape[:2], bool), np.zeros(spots.shape[:2], bool)
    for player in points:
        joints = player[..., :2] * shape
        shoulders, hips = joints[:, 5:7].mean(axis=1), joints[:, 11:13].mean(axis=1)
        up = shoulders - hips
        length = np.linalg.norm(up, axis=1)
        wide = np.linalg.norm(joints[:, 5] - joints[:, 6], axis=1)
        half = np.maximum(wide, 0.4 * length) * 0.55
        with np.errstate(invalid="ignore", divide="ignore"):
            up = up / length[:, None]
            away = places - hips[:, None]
            # Along the spine, 0 at the hips and 1 at the shoulders, and to its side
            along = (away * up[:, None]).sum(axis=2) / length[:, None]
            aside = np.abs(away[..., 0] * up[:, None, 1] - away[..., 1] * up[:, None, 0])
            on_trunk |= (along > -0.25) & (along <= 1.1) & (aside < half[:, None])
            on_head |= (along > 1.1) & (along < 1.75) & (aside < 0.3 * length[:, None])
    out = spots.copy()
    out[on_head | (on_trunk & (spots[..., 2] < BRIGHT))] = np.nan
    # Keep the brightest first
    order = np.argsort(-np.nan_to_num(out[..., 2]), axis=1, kind="stable")
    return np.take_along_axis(out, order[..., None], axis=1)


def follow_ball(spots: np.ndarray, times: np.ndarray, aspect: float) -> np.ndarray:
    """spots: (frames, spots, 3), x and y as fractions of the frame and how bright each one is.

    Returns (frames, 3): the ball in each frame, or NaN. Bright spots must come first.
    """
    done, open_paths = [], []
    for t, now in enumerate(times):
        still_open = []
        for path in open_paths:
            (still_open if now - path.time <= GAP else done).append(path)
        open_paths = still_open
        seen = [k for k in range(spots.shape[1]) if spots[t, k, 2] >= FAINTEST]
        # In frame widths both ways, so that distances mean the same in every direction
        places = {k: spots[t, k, :2] * (1, 1 / aspect) for k in seen}
        links = []
        for p, path in enumerate(open_paths):
            passed = now - path.time
            for k in seen:
                if path.speed is None:
                    off, room = np.linalg.norm(places[k] - path.places[-1]), FASTEST * passed
                else:
                    ahead = path.speed * passed
                    off = np.linalg.norm(places[k] - path.places[-1] - ahead)
                    room = WANDER + TURNS * np.linalg.norm(ahead)
                if off < room:
                    # Longer paths choose first, then nearer and brighter spots
                    links.append((path.speed is None, off / room - 0.5 * spots[t, k, 2], p, k))
        taken_paths, taken_spots = set(), set()
        for _, _, p, k in sorted(links):
            if p not in taken_paths and k not in taken_spots:
                open_paths[p].add(t, k, places[k], now, spots[t, k, 2])
                taken_paths.add(p)
                taken_spots.add(k)
        for k in seen:
            if k not in taken_spots:
                path = Path()
                path.add(t, k, places[k], now, spots[t, k, 2])
                open_paths.append(path)
    out = np.full((len(times), 3), np.nan)
    owner = np.zeros(len(times))
    for path in done + open_paths:
        if path.is_ball():
            for t, k in zip(path.frames, path.picks, strict=True):
                if path.sure > owner[t]:
                    owner[t], out[t] = path.sure, spots[t, k]
    bright = spots[:, 0, 2] >= BRIGHT
    out[bright] = spots[bright, 0]
    return out


def fill_gaps(ball: np.ndarray, times: np.ndarray) -> np.ndarray:
    """Fill short gaps in place along a smooth path. Returns which frames were filled."""
    filled = np.zeros(len(ball), bool)
    seen = np.flatnonzero(np.isfinite(ball[:, 0]))
    for a, b in zip(seen[:-1], seen[1:], strict=True):
        if b - a == 1 or times[b] - times[a] > LONGEST_GAP:
            continue
        # A curve through two points on each side follows gravity better than a straight line
        near = [i for i in (a - 1, a, b, b + 1) if 0 <= i < len(ball) and np.isfinite(ball[i, 0])]
        inside = np.arange(a + 1, b)
        fit = np.polyfit(times[near] - times[a], ball[near, :2], min(2, len(near) - 1))
        path = np.stack([np.polyval(fit[:, c], times[inside] - times[a]) for c in (0, 1)], 1)
        low, high = ball[[a, b], :2].min(0), ball[[a, b], :2].max(0)
        room = (high - low).max() * 0.5
        ball[inside, :2] = np.clip(path, low - room, high + room)
        ball[inside, 2] = 0
        filled[inside] = True
    return filled
