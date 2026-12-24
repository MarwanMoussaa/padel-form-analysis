"""Checks body points against PadelVic's motion capture.

The capture says where every joint was in metres, but not where on the court or at which second of
the video. So each short stretch is slid, turned and shifted in time until the captured body lies
over the found one as well as it can. What is left over is the error, of the body model and the
capture together, so the model alone is at least this good.
"""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares

from accuracy.mocap import JOINTS, angle
from app.tracks import Camera

NAMES = [n.replace("Left", "").replace("Right", "").lower() for n in JOINTS]
STRETCH = 2.0  # seconds. The capture drifts slowly, so long stretches would blame the model for it


@dataclass
class Fit:
    start: float
    shift: float  # seconds from video time to capture time
    ahead: np.ndarray  # (frames, 12, 2) captured joints as pixels of the picture
    metres: np.ndarray  # (frames, 12) error in metres at the player's distance
    places: np.ndarray  # (frames, 12, 3) captured joints in court metres


def body_at(joints: dict[str, np.ndarray], fps: float, seconds: np.ndarray) -> np.ndarray:
    """(times, 12, 3) captured joints, read between two captured frames."""
    stack = np.stack([joints[n] for n in JOINTS], axis=1)
    at = np.clip(seconds * fps, 0, len(stack) - 1.001)
    low = at.astype(int)
    part = (at - low)[:, None, None]
    return stack[low] * (1 - part) + stack[low + 1] * part


def fit_stretch(
    points: np.ndarray,
    times: np.ndarray,
    joints: dict[str, np.ndarray],
    fps: float,
    camera: Camera,
    size: np.ndarray,
    shift: float,
    start: tuple[float, float, float],
    slack: float = 0.15,
) -> tuple[Fit, np.ndarray]:
    """points: (frames, 12, 3) in pixels. start: a first guess of the turn and court position."""
    seen = camera.straighten(points[..., :2] / size) * size
    clear = np.isfinite(seen).all(-1) & (points[..., 2] > 0.3)
    weight = clear[..., None].astype(float)

    def place(p: np.ndarray) -> np.ndarray:
        body = body_at(joints, fps, times + p[3])
        body = body - np.r_[body[:, 6:8, :2].mean((0, 1)), 0]
        c, s = np.cos(p[0]), np.sin(p[0])
        turned = body @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        return turned + (p[1], p[2], p[4])

    def miss(p: np.ndarray) -> np.ndarray:
        off = (camera.project(place(p)) * size - np.nan_to_num(seen)) * weight
        held = [(p[3] - shift) / slack * 20, p[4] / 0.05 * 20]
        return np.append(np.nan_to_num(off, nan=500.0).ravel(), held)

    fits = [
        least_squares(miss, [start[0] + turn, *start[1:], shift, 0.0], loss="soft_l1", f_scale=8.0)
        for turn in (0, np.pi / 2, np.pi, -np.pi / 2)
    ]
    best = min(fits, key=lambda f: f.cost)
    body = place(best.x)
    pixels = camera.project(body) * size
    # Pixels per metre across the picture where the player stands
    aside = camera.project(body + (0.1, 0, 0)) * size
    per_metre = np.linalg.norm(aside - pixels, axis=-1).mean(1, keepdims=True) * 10
    error = np.where(clear, np.linalg.norm(pixels - seen, axis=-1) / per_metre, np.nan)
    return Fit(float(times[0]), float(best.x[3]), pixels, error, body), best.x


def flat_angle(points: np.ndarray, side: int, joint: str) -> np.ndarray:
    """The elbow or knee angle as it looks in the picture. side: 0 left, 1 right."""
    first = {"elbow": 0, "knee": 6}[joint] + side
    return angle(points[:, first, :2], points[:, first + 2, :2], points[:, first + 4, :2])
