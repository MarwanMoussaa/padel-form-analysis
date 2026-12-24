"""Measures one shot, seen from behind the court.

This camera is good at anything that moves across or up the picture, and poor at anything that
moves towards the net. So the body and the ball are measured in the upright plane through the
player's feet. Knee angle and contact in front of the body are left out until there is a side view.
"""

import math
from dataclasses import dataclass
from typing import Self

import numpy as np

from app.schemas import Handedness, MeasureKey, PlayerPosition, ShotType
from app.tracks import COURT_LENGTH, Camera, Tracks

K = MeasureKey
NET = COURT_LENGTH / 2
ALONG, UP = 1, 2  # court axes

# COCO keypoints, left then right
SHOULDERS, ELBOWS, WRISTS, HIPS, ANKLES = (5, 6), (7, 8), (9, 10), (11, 12), (15, 16)
ANKLE_HEIGHT, BALL_RADIUS = 0.09, 0.03

# Body proportions as shares of height, from the finals in PadelTracker100
SHOULDER_WIDTH, STANDING_HIPS, STANDING_SHOULDERS = 0.184, 0.517, 0.81
AVERAGE_HEIGHT = 1.75

DROP_BELOW = 0.3  # keypoint confidence that is no better than a guess
CLEAR_FROM = 0.5  # keypoint confidence needed to be sure
CLEAR_WRIST = 0.9  # wrists are often far off below this
CLEAR_SHARE = 0.8  # share of the frames that need it
FAST_FPS = 49  # below this, the swing moves too far between two frames
STILL = 1.0  # metres per second. A foot slower than this counts as planted
MOVING_BACK = -0.8  # metres per second
WRONG_SIDE = -0.25  # metres. Past this, the shot type or the moment of contact must be wrong
REACH = 0.7  # metres from wrist to ball. Past this, the hand, the ball or the moment is in doubt
OUT_OF_REACH = 1.2  # metres. Past this, the mark can't be the ball that was hit
SWAPPED = 0.25  # metres that the ball is nearer to the free hand, if the arms were mixed up
STEEP = 0.45  # metres down per metre ahead. From higher up, depth and height get mixed up
ASIDE = math.radians(20)  # with the camera further to the side, no turn can look like a good one
SIDEWAYS_ERROR, HEIGHT_ERROR = 0.15, 0.1  # metres that a ball in front of the body may cause

BACKHANDS = {
    ShotType.BACKHAND,
    ShotType.BACKHAND_LOB,
    ShotType.BACKHAND_OFF_GLASS,
    ShotType.BACKHAND_VOLLEY,
}
OVERHEADS = {ShotType.BANDEJA, ShotType.VIBORA, ShotType.SMASH}


@dataclass(frozen=True)
class Reading:
    value: float
    clear: bool
    """Whether the camera saw enough to be sure."""


@dataclass(frozen=True)
class Movie:
    """The analysed player and the ball in every frame of a video. What was not found is NaN."""

    times: np.ndarray  # seconds, as phones vary their frame rate
    pose: np.ndarray  # frames x 17 x (x, y, confidence), without lens distortion
    ball: np.ndarray  # frames x (x, y), without lens distortion
    ball_seen: np.ndarray  # frames, false where the ball is missing or was filled in
    camera: Camera

    @classmethod
    def of(cls, tracks: Tracks, position: PlayerPosition) -> Self | None:
        """Nothing can be measured without the player and the court."""
        player, camera = tracks.player(position), tracks.camera
        if player is None or camera is None:
            return None
        pose = player.keypoints[:, :17].astype(float)
        pose[..., :2] = camera.straighten(pose[..., :2])
        ball = camera.straighten(tracks.ball[:, :2])
        seen = np.isfinite(ball[:, 0]) & ~tracks.ball_filled
        return cls(tracks.times, pose, ball, seen, camera)

    @property
    def fps(self) -> float:
        return float(1 / np.median(np.diff(self.times)))

    def cut(self, start: float, end: float) -> "Movie":
        part = slice(*np.searchsorted(self.times, (start, end)))
        arrays = (self.times, self.pose, self.ball, self.ball_seen)
        return Movie(*(array[part] for array in arrays), self.camera)


@dataclass(frozen=True)
class Body:
    height: float
    shoulder_width: float
    scale: float = 1.0
    """Real metres per metre in this video. Corrects small errors in how the court was found."""

    @property
    def fits(self) -> bool:
        """False when the given height or the court must be wrong, as they disagree too much."""
        return 0.85 < self.scale < 1.15


def find_body(movie: Movie, height: float | None) -> Body:
    """Learn the player's size from the whole video. A given height sets the scale."""
    joints = _joints(movie, CLEAR_FROM)
    y = depth(movie, joints)
    left, right = (
        movie.camera.on_plane(joints[:, side], ALONG, np.where(y < NET, y, np.nan))
        for side in SHOULDERS
    )
    tops = (left[:, UP] + right[:, UP]) / 2
    # Seen from the side, shoulders can look wider than they are
    offset = sideways(movie.camera, (left[:, 0] + right[:, 0]) / 2, y)
    widths = np.abs(right[:, 0] - left[:, 0]) * np.cos(offset)
    seen = np.isfinite(tops)
    if seen.sum() < 10 * movie.fps:
        height = height or AVERAGE_HEIGHT
        return Body(height, SHOULDER_WIDTH * height)
    looks = float(np.percentile(tops[seen], 95)) / STANDING_SHOULDERS
    scale = height / looks if height else 1.0
    return Body(height or looks, float(np.percentile(widths[seen], 90)) * scale, scale)


def depth(movie: Movie, joints: np.ndarray) -> np.ndarray:
    """Metres from the near back wall in each frame, from the feet."""
    feet = mean(joints[:, ANKLES], axis=1)
    return smooth(movie.camera.on_plane(feet, UP, ANKLE_HEIGHT)[:, ALONG], movie.times)


def sideways(camera: Camera, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """The angle at which the camera looks across to a place, positive to its right."""
    return np.arctan2(x - camera.position[0], y - camera.position[ALONG])


def _joints(movie: Movie, confidence: float) -> np.ndarray:
    return np.where(movie.pose[..., 2:] >= confidence, movie.pose[..., :2], np.nan)


class Moment:
    """One shot in metres, with times in seconds from contact."""

    def __init__(self, movie: Movie, body: Body, contact: int) -> None:
        self.fps = movie.fps
        start = movie.times[contact]
        near = movie.cut(start - 1.6, start + 1.6)
        self.times = near.times - start
        self.now = int(np.argmin(np.abs(self.times)))
        self.confidence = np.nan_to_num(near.pose[..., 2])
        self.ball_seen = near.ball_seen
        joints = _joints(near, DROP_BELOW)
        self.y = depth(near, joints)

        def upright(points: np.ndarray, y: np.ndarray | float) -> np.ndarray:
            return near.camera.on_plane(points, ALONG, y)[..., [0, UP]] * body.scale

        self.joints = upright(joints, self.y[:, None])
        self.ball = upright(near.ball, self.y)
        self.from_wrists = np.linalg.norm(self.joints[:, WRISTS] - self.ball[:, None], axis=2)
        self.sideways = sideways(
            near.camera, mean(self.joints[:, SHOULDERS, 0], axis=1) / body.scale, self.y
        )
        height = mean(self.joints[self.now, SHOULDERS, 1]) / body.scale
        reach = self.y[self.now] - near.camera.position[ALONG]
        self.slope = (near.camera.position[UP] - height) / reach
        # In one fixed plane, so that a foot does not seem to move when the hips do
        self.feet = upright(joints[:, ANKLES], self.y[self.now])

    def between(self, start: float, end: float) -> np.ndarray:
        """Which frames are from `start` to `end` seconds after contact."""
        half_a_frame = 0.5 / self.fps
        return (self.times > start - half_a_frame) & (self.times < end + half_a_frame)

    def sees(self, *joints: int, start: float = 0, end: float = 0) -> bool:
        needed = [CLEAR_WRIST if joint in WRISTS else CLEAR_FROM for joint in joints]
        clear = (self.confidence[self.between(start, end)][:, joints] >= needed).all(axis=1)
        # Counts frames that should exist, as the video may start or stop in between
        return clear.sum() >= CLEAR_SHARE * round((end - start) * self.fps + 1)

    def at_other_hand(self, racket: Handedness, around: float = 0) -> bool:
        """Whether the ball is clearly nearer to the hand without the racket, which can't be. Looks
        at contact, or at the middle value within this many seconds around it."""
        left, right = self.from_wrists[self.between(-around, around)].T
        nearer = right - left if racket is Handedness.RIGHT else left - right
        nearer = nearer[np.isfinite(nearer)]
        return len(nearer) > 0 and bool(np.median(nearer) > SWAPPED)

    def speed(self, places: np.ndarray) -> np.ndarray:
        """Movement per second over the last tenth of a second."""
        earlier = np.searchsorted(self.times, self.times - 0.1 - 0.5 / self.fps)
        passed = self.times - self.times[earlier]
        passed = np.where(passed > 0.05, passed, np.nan)
        return (places - places[earlier]) / passed.reshape(-1, *[1] * (places.ndim - 1))


def measure_shot(
    movie: Movie,
    body: Body,
    hand: Handedness,
    type_: ShotType,
    contact: int,
    bounce: int | None = None,
) -> dict[MeasureKey, Reading]:
    """Everything the back camera can measure about a shot. `contact` is its frame, and `bounce`
    the one in which the ball first lands after it. Leaves out what was not seen, and everything
    for a player on the far side."""
    shot = Moment(movie, body, contact)
    now = shot.now
    if not shot.y[now] < NET:
        return {}

    racket = 1 if hand is Handedness.RIGHT else 0
    shoulder, elbow, wrist = SHOULDERS[racket], ELBOWS[racket], WRISTS[racket]
    free_shoulder, free_wrist = SHOULDERS[1 - racket], WRISTS[1 - racket]
    up = shot.joints[..., 1]
    fast, level = shot.fps >= FAST_FPS, shot.slope < STEEP
    found: dict[MeasureKey, Reading] = {}

    def add(key: MeasureKey, value: float, clear: bool) -> None:
        if math.isfinite(value):
            found[key] = Reading(float(value), bool(clear) and body.fits)

    # The ball. It is measured level with the body, but may be hit in front of it
    ball = shot.ball[now]
    arms_known = not shot.at_other_hand(hand)
    reach = np.fmin(*shot.from_wrists[now])
    if reach > OUT_OF_REACH:
        ball, bounce = np.full(2, np.nan), None
    ball_seen = shot.ball_seen[now] and reach < REACH
    # In a backhand the body can hide the ball. A wrong mark on the head or belt is within reach
    in_view = ball_seen and type_ not in BACKHANDS
    ahead = 0.3 if type_ in OVERHEADS else 0.5
    side_known = ahead * abs(math.tan(shot.sideways[now])) < SIDEWAYS_ERROR
    drop = (movie.camera.position[UP] - ball[1]) / (shot.y[now] - movie.camera.position[ALONG])
    height_known = fast and ahead * abs(drop) < HEIGHT_ERROR
    hips = mean(shot.joints[now, HIPS])
    racket_side = (1 if racket else -1) * (-1 if type_ in BACKHANDS else 1)
    beside = (ball[0] - hips[0]) * racket_side
    if beside > WRONG_SIDE:
        add(K.BALL_DISTANCE, beside, in_view and side_known and shot.sees(*HIPS))
    above_shoulder = (ball[1] - up[now, shoulder]) * 100
    add(K.CONTACT_HEIGHT, above_shoulder, in_view and height_known and shot.sees(shoulder))
    add(K.BALL_HEIGHT, ball[1], in_view and height_known)
    if bounce is not None:
        # In flight its depth is a guess from here. Where it lands is not
        start = movie.camera.on_plane(movie.ball[contact], ALONG, shot.y[now])
        x, y, _ = movie.camera.on_plane(movie.ball[bounce], UP, BALL_RADIUS) - start
        add(K.BALL_DIRECTION, math.degrees(math.atan2(x, y)), ball_seen and movie.ball_seen[bounce])

    # The arms
    bend = angle(shot.joints[now, shoulder], shot.joints[now, elbow], shot.joints[now, wrist])
    # An elbow bent towards the camera looks straight, so this is never clear from behind
    add(K.ELBOW_ANGLE, bend, False)
    for key, joint, base, start, end in (
        (K.BACKSWING_HEIGHT, wrist, shoulder, -1, -1 / 6),
        (K.ELBOW_HEIGHT, elbow, shoulder, -0.8, -1 / 6),
        (K.FREE_HAND_HEIGHT, free_wrist, free_shoulder, -1, -1 / 8),
    ):
        above = largest((up[:, joint] - up[:, base])[shot.between(start, end)])
        clear = arms_known and level and shot.sees(joint, base, start=start, end=end)
        add(key, above * 100, clear)

    # The shoulders look narrower the further they are turned. A camera on the side they turn to
    # sees them widen first. Clear depends on where the player is and never on the turn itself, or
    # the history would only count the good ones
    across = shot.joints[:, SHOULDERS[1], 0] - shot.joints[:, SHOULDERS[0], 0]
    width = smooth(across, shot.times) / body.shoulder_width
    offset = shot.sideways * racket_side
    turn = np.degrees(offset + np.arccos(np.clip(width * np.cos(offset), -1, 1)))
    behind = offset[now] < ASIDE
    most = largest(turn[shot.between(-1, 0)])
    add(K.SHOULDER_TURN, most, behind and shot.sees(*SHOULDERS, start=-1))
    going_back = shot.between(-4 / 3, -1 / 10) & (shot.speed(shot.y) < MOVING_BACK)
    if going_back.sum() > shot.fps / 5 - 0.5:
        clear = behind and shot.sees(*SHOULDERS, start=-4 / 3)
        add(K.TURN_MOVING_BACK, float(mean(turn[going_back])), clear)

    # The legs and feet
    lowest = -largest(-mean(up[:, HIPS], axis=1)[shot.between(-0.4, 0)])
    clear = level and shot.sees(*HIPS, *ANKLES, start=-0.4)
    add(K.HIP_HEIGHT, lowest / (STANDING_HIPS * body.height) * 100, clear)
    if np.isfinite(shot.feet[now]).any():
        speeds = np.linalg.norm(shot.speed(shot.feet), axis=-1)
        before = shot.between(-1.2, 0)
        # Each foot counts back to the last frame in which it moved, or was not seen
        moving = [shot.times[before][~(foot[before] < STILL)] for foot in speeds.T]
        planted = max(-times[-1] if len(times) else 1.2 for times in moving)
        # Tracked feet jitter, and one jump restarts the count
        add(K.SET_BEFORE_CONTACT, planted, False)
    if shot.times[-1] > 1.5:
        ahead = shot.y[np.argmin(np.abs(shot.times - 1.5))] - shot.y[now]
        add(K.MOVE_FORWARD, ahead, shot.sees(*ANKLES, start=1.4, end=1.6))
    return found


def angle(a: np.ndarray, joint: np.ndarray, b: np.ndarray) -> float:
    u, v = a - joint, b - joint
    cosine = u @ v / (np.linalg.norm(u) * np.linalg.norm(v))
    return math.degrees(math.acos(min(max(cosine, -1), 1)))


def mean(values: np.ndarray, axis: int = 0) -> np.ndarray:
    """The average of what was seen, or NaN."""
    seen = np.isfinite(values)
    with np.errstate(invalid="ignore"):
        return np.where(seen, values, 0).sum(axis) / seen.sum(axis)


def largest(values: np.ndarray) -> float:
    """The largest of what was seen, or NaN."""
    seen = values[np.isfinite(values)]
    return float(seen.max()) if len(seen) else math.nan


def smooth(values: np.ndarray, times: np.ndarray) -> np.ndarray:
    """Average over a sixth of a second around each frame, which also bridges short gaps."""
    seen = np.isfinite(values)
    totals = np.insert(np.where(seen, values, 0).cumsum(), 0, 0)
    counts = np.insert(seen.cumsum(), 0, 0)
    first, last = np.searchsorted(times, times - 1 / 12), np.searchsorted(times, times + 1 / 12)
    with np.errstate(invalid="ignore"):
        return (totals[last] - totals[first]) / (counts[last] - counts[first])
