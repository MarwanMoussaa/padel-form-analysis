"""Turns the tracks of one video into the report the pages show."""

from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass

import numpy as np

from app.form.measure import Movie, Reading, find_body, measure_shot
from app.form.ranges import good_range, growth
from app.form.rules import CHECKED, RULES, Fault
from app.schemas import (
    Analysis,
    Certainty,
    CourtMap,
    Fix,
    Handedness,
    MeasureKey,
    Measurement,
    Movement,
    PlayerPosition,
    Shot,
    ShotType,
    Track,
    TrackFrame,
)
from app.tracks import FLOOR_CORNERS, Camera, PlayerTrack, Tracks

# The part of each shot that is shown, in seconds before and after contact
SHOW_BEFORE, SHOW_AFTER = 0.8, 0.5

DECIMALS = {
    MeasureKey.BALL_HEIGHT: 2,
    MeasureKey.BALL_DISTANCE: 2,
    MeasureKey.SET_BEFORE_CONTACT: 2,
    MeasureKey.MOVE_FORWARD: 2,
}


@dataclass(frozen=True)
class Hit:
    """A shot by the analysed player, as found by shot detection."""

    frame: int
    type: ShotType
    type_certainty: Certainty = Certainty.SURE
    bounce: int | None = None
    """The frame in which the ball first lands after this shot, if it was seen."""


def build_analysis(
    tracks: Tracks,
    hits: list[Hit],
    position: PlayerPosition,
    hand: Handedness,
    height_m: float | None = None,
    movement: Movement | None = None,
    checked: Collection[MeasureKey] = CHECKED,
    examples: bool = False,
) -> Analysis:
    """Measure every shot of one player and find what to fix. The video must be filmed from behind
    the court. `checked` lists the measurements whose fixes may be shown as sure. `examples` is for
    samples only: see `find_fixes`."""
    player, movie = tracks.player(position), Movie.of(tracks, position)
    if player is None or movie is None:
        raise ValueError("the player or the court was not found in this video")
    body = find_body(movie, height_m)

    shots = []
    for hit in sorted(hits, key=lambda hit: hit.frame):
        place = _place(player, hit.frame, tracks.fps)
        if place is None:
            continue
        readings = measure_shot(movie, body, hand, hit.type, hit.frame, hit.bounce)
        shots.append(
            Shot(
                number=len(shots) + 1,
                type=hit.type,
                type_certainty=hit.type_certainty,
                # Exact enough to find the same frame again in the video
                contact_time_s=round(float(tracks.times[hit.frame]), 4),
                court_x=round(place[0], 2),
                court_y=round(place[1], 2),
                measurements=judge(hit.type, readings, body.height),
                track=_track(tracks, player, hit.frame),
            )
        )
    return Analysis(
        frame_aspect=tracks.aspect,
        court=court_map(movie.camera),
        movement=movement,
        shots=shots,
        fixes=find_fixes(shots, body.height, checked, examples),
    )


def judge(type_: ShotType, readings: dict[MeasureKey, Reading], height: float) -> list[Measurement]:
    """Put the good range beside each measurement, where the shot has one."""
    ruled = {rule.measure for rule in RULES.get(type_, ())}
    measurements = []
    for key in MeasureKey:
        if key not in readings:
            continue
        reading, decimals = readings[key], DECIMALS.get(key, 0)
        low = high = None
        if key in ruled:
            good = good_range(type_, key, height)
            low = None if good.low is None else round(good.low, decimals)
            high = None if good.high is None else round(good.high, decimals)
        measurements.append(
            Measurement(
                key=key,
                value=round(reading.value, decimals),
                low=low,
                high=high,
                certainty=Certainty.SURE if reading.clear else Certainty.NOT_SURE,
            )
        )
    return measurements


def repeats(missed: int, measured: int) -> bool:
    """Whether a fault is a habit. Even professionals miss a limit now and then. Asking for
    a third of the shots gives a fix in about 1 in 10 sets of 8 professional shots, or fewer."""
    return missed >= 2 and missed >= measured / 3


def find_fixes(
    shots: list[Shot],
    height: float,
    checked: Collection[MeasureKey] = CHECKED,
    examples: bool = False,
) -> list[Fix]:
    """Faults that repeat, ordered by how much each matters and how often it happens.

    With `examples`, one shot outside the good range is enough. The samples show a professional,
    who has no real faults, and their pages would be empty."""
    habit = (lambda missed, measured: missed > 0) if examples else repeats
    by_type: dict[ShotType, list[Shot]] = defaultdict(list)
    for shot in shots:
        by_type[shot.type].append(shot)

    scored: list[tuple[float, Fix]] = []
    for type_, mine in by_type.items():
        rules = RULES.get(type_, ())
        for place, rule in enumerate(rules):
            seen = {
                shot.number: measurement
                for shot in mine
                for measurement in shot.measurements
                if measurement.key is rule.measure
            }
            clear = {
                shot.number
                for shot in mine
                if shot.type_certainty is Certainty.SURE
                and shot.number in seen
                and seen[shot.number].certainty is Certainty.SURE
            }
            size = growth(rule.measure, height)
            for fault, side in ((rule.too_low, -1), (rule.too_high, 1)):
                if fault is None:
                    continue
                missed = {
                    number
                    for number, m in seen.items()
                    if side * (m.value - fault.beyond * size) > 0 or (examples and _off(m, side))
                }
                # The only shot of its type can't show a habit, but is worth a mention
                once = len(seen) == len(missed) == 1
                if not (once or habit(len(missed), len(seen))):
                    continue
                sure = rule.measure in checked and habit(len(missed & clear), len(clear))
                fix = _fix(type_, rule.measure, fault, height, sure, sorted(missed))
                # The first rule counts twice as much as the last one
                weight = 1 - 0.5 * place / (len(rules) - 1)
                how_often = len(missed) / len(seen) * len(missed) ** 0.5
                scored.append((weight * how_often, fix))
    return [fix for _, fix in sorted(scored, key=lambda pair: -pair[0])]


def _off(measurement: Measurement, side: int) -> bool:
    """Whether a measurement is below (-1) or above (1) its good range."""
    end = measurement.low if side < 0 else measurement.high
    return end is not None and side * (measurement.value - end) > 0


def _fix(
    type_: ShotType, key: MeasureKey, fault: Fault, height: float, sure: bool, numbers: list[int]
) -> Fix:
    good = good_range(type_, key, height)
    ends = {
        name: "" if end is None else f"{end:.{DECIMALS.get(key, 0)}f}"
        for name, end in (("low", good.low), ("high", good.high))
    }
    return Fix(
        shot_type=type_,
        measure=key,
        title=fault.title,
        why=fault.why.format(**ends),
        how=fault.how,
        certainty=Certainty.SURE if sure else Certainty.NOT_SURE,
        shot_numbers=numbers,
    )


def court_map(camera: Camera) -> CourtMap | None:
    """The court's lines as they appear in the picture."""

    def line(*places: tuple[float, float, float]) -> list[tuple[float, float]]:
        points = camera.bend_back(camera.project(np.array(places, float)))
        return [(round(float(x), 4), round(float(y), 4)) for x, y in points]

    service = [line((0, y, 0), (10, y, 0)) for y in (3.05, 16.95)]
    floor = line(*FLOOR_CORNERS)
    lines = [*service, line((5, 3.05, 0), (5, 16.95, 0))]
    net = line((0, 10, 0), (10, 10, 0), (10, 10, 0.92), (0, 10, 0.92))
    if not np.isfinite([*floor, *net, *(point for part in lines for point in part)]).all():
        return None  # Part of the court is behind the camera, so it can't be drawn
    return CourtMap(floor=floor, lines=lines, net=net)


def _place(player: PlayerTrack, frame: int, fps: float) -> np.ndarray | None:
    """Where the player hits from. Uses the nearest moment they were seen, within a second."""
    first = max(frame - round(fps), 0)
    floor = player.floor[first : frame + round(fps) + 1]
    seen = np.flatnonzero(np.isfinite(floor).all(axis=1))
    if len(seen) == 0:
        return None
    return floor[seen[np.argmin(np.abs(seen + first - frame))]].astype(float)


def _track(tracks: Tracks, player: PlayerTrack, frame: int) -> Track:
    first = max(frame - round(SHOW_BEFORE * tracks.fps), 0)
    last = min(frame + round(SHOW_AFTER * tracks.fps), len(tracks.times) - 1)
    frames = []
    for i in range(first, last + 1):
        joints, ball = player.keypoints[i, :17].astype(float), tracks.ball[i, :2].astype(float)
        found = np.isfinite(joints).all(axis=1)
        # A joint that was not found has no confidence, so it is not drawn
        joints[~found] = 0
        frames.append(
            TrackFrame(
                pose=joints.round(4).tolist() if found.any() else None,
                ball=tuple(ball.round(4).tolist()) if np.isfinite(ball).all() else None,
            )
        )
    return Track(fps=tracks.fps, contact_frame=frame - first, frames=frames)
