"""How far the tracker may push a form measurement towards a false fix.

Usage: python reference/sensor_check.py tracks.npz sensors.npz [more pairs]

Compares a tracked player with motion sensors worn in the same video. `sensors.npz` holds `times`
and `joints` (frames, 17, 3): the COCO points in court metres, on the axes of `Camera`, or NaN.
Each file of tracks holds one player. The results for PadelVic are in docs/form-rules.md. Its data
is for research only, so it is not in this repository.

There are too few hits in a minute to compare only those. So this takes every tenth of a second in
which the player has just turned to one side, as if a shot of that side were hit then.
"""

import sys

import numpy as np

from app.form.measure import (
    BACKHANDS,
    MOVING_BACK,
    STANDING_HIPS,
    STILL,
    Movie,
    find_body,
    largest,
    mean,
    measure_shot,
)
from app.form.ranges import REFERENCE_HEIGHT, good_range
from app.form.rules import RULES
from app.schemas import Handedness, MeasureKey, ShotType
from app.tracks import Tracks

K = MeasureKey
TURNED = 30  # degrees. Someone turned less than this is not about to hit
HIPS_HIGHER = 9.55  # The sensors place the hips 8 to 10% of their standing height higher


def turns(joints: np.ndarray) -> np.ndarray:
    """How far the shoulders are turned, in degrees. Positive to the right."""
    across = joints[:, 6] - joints[:, 5]
    return np.degrees(np.arctan2(-across[:, 1], across[:, 0]))


def moments(times: np.ndarray, joints: np.ndarray) -> list[tuple[int, ShotType]]:
    turn, seen = turns(joints), np.isfinite(joints[:, 5:]).all(axis=(1, 2))
    found = []
    for frame in range(96, len(times) - 96, 6):
        if seen[frame - 90 : frame + 93].mean() < 0.95:
            continue
        before = turn[frame - 60 : frame + 1]
        right, left = np.nanmax(before), -np.nanmin(before)
        if max(right, left) > TURNED:
            types = (ShotType.FOREHAND, ShotType.BANDEJA) if right > left else (ShotType.BACKHAND,)
            found += [(frame, type_) for type_ in types]
    return found


def truth(
    times: np.ndarray, joints: np.ndarray, frame: int, type_: ShotType, height: float
) -> dict[MeasureKey, float]:
    """The measurements of a right-handed player, from the sensors."""
    now = times - times[frame]
    lag = round(0.1 / np.median(np.diff(times)))

    def during(start: float, end: float) -> np.ndarray:
        return (now > start - 0.001) & (now < end + 0.001)

    def above(joint: int, base: int, start: float, end: float) -> float:
        return 100 * largest((joints[:, joint, 2] - joints[:, base, 2])[during(start, end)])

    def speed(places: np.ndarray) -> np.ndarray:
        moved = np.full_like(places, np.nan)
        moved[lag:] = places[lag:] - places[:-lag]
        return moved / (lag * np.median(np.diff(times)))

    turn = turns(joints) * (-1 if type_ in BACKHANDS else 1)
    feet = joints[:, [15, 16], :2]
    along = mean(feet[..., 1], axis=1)
    hips = -largest(-mean(joints[:, [11, 12], 2], axis=1)[during(-0.4, 0)])
    before = during(-1.2, 0)
    moving = [
        now[before][~(foot < STILL)] for foot in np.linalg.norm(speed(feet), axis=-1)[before].T
    ]
    going_back = during(-4 / 3, -0.1) & (speed(along) < MOVING_BACK)
    return {
        K.SHOULDER_TURN: largest(turn[during(-1, 0)]),
        K.TURN_MOVING_BACK: float(mean(turn[going_back])),
        K.HIP_HEIGHT: 100 * hips / (STANDING_HIPS * height) - HIPS_HIGHER,
        K.SET_BEFORE_CONTACT: max(-ends[-1] if len(ends) else 1.2 for ends in moving),
        K.BACKSWING_HEIGHT: above(10, 6, -1, -1 / 6),
        K.ELBOW_HEIGHT: above(8, 6, -0.8, -1 / 6),
        K.FREE_HAND_HEIGHT: above(9, 5, -1, -1 / 8),
        K.MOVE_FORWARD: along[np.argmin(np.abs(now - 1.5))] - along[frame],
    }


def compare(tracks: Tracks, joints: np.ndarray) -> dict[tuple[ShotType, MeasureKey], np.ndarray]:
    """Pairs of the tracker's reading and the sensors', where the tracker is clear."""
    movie = Movie.of(tracks, tracks.players[0].position)
    body = find_body(movie, None)
    pairs: dict[tuple[ShotType, MeasureKey], list[tuple[float, float]]] = {}
    for frame, type_ in moments(tracks.times, joints):
        found = measure_shot(movie, body, Handedness.RIGHT, type_, frame)
        for key, real in truth(tracks.times, joints, frame, type_, body.height).items():
            # Feet are never clear, but are worth comparing
            if key in found and (found[key].clear or key is K.SET_BEFORE_CONTACT):
                pairs.setdefault((type_, key), []).append((found[key].value, real))
    kept = {key: np.array(values) for key, values in pairs.items()}
    return {key: values[np.isfinite(values).all(axis=1)] for key, values in kept.items()}


def report(pairs: dict[tuple[ShotType, MeasureKey], np.ndarray]) -> None:
    print("shot      measurement          room   push  moments  in range  of those, flagged")
    for (type_, key), values in sorted(pairs.items()):
        rule = next((rule for rule in RULES[type_] if rule.measure is key), None)
        if rule is None or len(values) < 10:
            continue
        good = good_range(type_, key, REFERENCE_HEIGHT)
        for fault, end, side in ((rule.too_low, good.low, -1), (rule.too_high, good.high, 1)):
            if fault is None:
                continue
            read, real = values.T
            push = np.percentile(side * (read - real), 95)
            fine = side * (real - end) <= 0
            wrong = fine & (side * (read - fault.beyond) > 0)
            print(
                f"{type_:9} {key:19}{abs(fault.beyond - end):6.2f} {push:6.2f} {len(values):8}"
                f" {fine.sum():9} {wrong.sum():6}"
            )


if __name__ == "__main__":
    for tracked, sensors in zip(sys.argv[1::2], sys.argv[2::2], strict=True):
        print(f"\n{tracked}")
        report(compare(Tracks.load(tracked), np.load(sensors)["joints"]))
