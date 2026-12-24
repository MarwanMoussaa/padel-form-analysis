"""Measures a body model against PadelVic's motion capture and prints the error per joint.

    python -m accuracy.run_bodies points.npz court.json capture.bvh SHIFT TURN

points.npz holds `k` (frames, 23, 3) in pixels, `t` seconds and `b` boxes for the captured player.
SHIFT is the capture's time when the video starts, and TURN its angle to the court in degrees.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from accuracy.bodies import NAMES, STRETCH, Fit, fit_stretch, flat_angle
from accuracy.mocap import read_bvh
from app.tracks import Camera
from tracker.court import calibrate
from tracker.players import feet_on_court

SIZE = np.array([1920.0, 1080.0])


def fit_all(
    k: np.ndarray,
    t: np.ndarray,
    b: np.ndarray,
    capture,
    camera: Camera,
    shift: float,
    turn: float,
    overlap: bool = False,
) -> list[tuple[slice, Fit]]:
    """Fit the capture to each stretch. With `overlap`, they start twice as often."""
    fps, joints = capture
    out, step = [], round(STRETCH * 60)
    feet = feet_on_court(b, camera, *SIZE)
    for first in range(0, len(t) - step, step // 2 if overlap else step):
        part = slice(first, first + step)
        if np.isfinite(k[part, 5, 0]).mean() < 0.9:
            continue
        place = np.nanmedian(feet[part], axis=0)
        guess = (np.radians(turn), *place)
        fit, _ = fit_stretch(k[part, 5:17], t[part], joints, fps, camera, SIZE, shift, guess)
        out.append((part, fit))
    return out


def placed(fits: list[tuple[slice, Fit]], frames: int) -> np.ndarray:
    """(frames, 12, 3): the captured joints in court metres, from overlapping stretches.

    Each stretch is placed by itself, so they disagree by up to 40 cm where they meet. Fading from
    one to the next keeps feet from seeming to jump there.
    """
    total, weights = np.zeros((frames, 12, 3)), np.zeros(frames)
    for part, fit in fits:
        n = len(fit.places)
        fade = 1 - np.abs(np.arange(n) + 0.5 - n / 2) / (n / 2)
        total[part] += fade[:, None, None] * fit.places
        weights[part] += fade
    with np.errstate(invalid="ignore"):
        return total / np.where(weights > 0, weights, np.nan)[:, None, None]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("points", type=Path)
    parser.add_argument("court", type=Path)
    parser.add_argument("capture", type=Path)
    parser.add_argument("shift", type=float)
    parser.add_argument("turn", type=float)
    args = parser.parse_args()
    data = np.load(args.points)
    camera = calibrate(json.loads(args.court.read_text()), *SIZE.astype(int))
    k, capture = data["k"], read_bvh(args.capture)
    fits = fit_all(k, data["t"], data["b"], capture, camera, args.shift, args.turn)
    off = np.concatenate([f.metres for _, f in fits]) * 100
    sure = np.concatenate([k[part, 5:17, 2] for part, _ in fits])
    typical = [round(float(np.nanmedian(f.metres)) * 100, 1) for _, f in fits]
    print(f"{len(fits)} stretches, {len(off)} frames")
    print("time shifts found:", [round(f.shift, 2) for _, f in fits])
    print("typical error of each stretch, cm:", typical)
    print("joint      median   9 in 10 within   sure (over 0.5)   median when sure")
    for i in range(0, 12, 2):
        e, s = off[:, i : i + 2].ravel(), sure[:, i : i + 2].ravel()
        there = np.isfinite(e)
        clear = there & (s > 0.5)
        row = np.median(e[there]), np.percentile(e[there], 90), clear.mean(), np.median(e[clear])
        print(f"{NAMES[i]:10s} {row[0]:5.1f} cm {row[1]:9.1f} cm {row[2]:14.0%} {row[3]:15.1f} cm")
    for joint in ("elbow", "knee"):
        for side, name in enumerate(("left", "right")):
            seen = np.concatenate([flat_angle(k[part, 5:17], side, joint) for part, _ in fits])
            real = np.concatenate([flat_angle(f.ahead, side, joint) for _, f in fits])
            d = seen - real
            line = f"median {np.nanmedian(np.abs(d)):.0f}, leaning {np.nanmedian(d):+.0f}"
            print(f"{name} {joint} angle in the picture, degrees off: {line}")


if __name__ == "__main__":
    main()
