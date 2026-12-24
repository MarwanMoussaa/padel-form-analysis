"""Measure the professional shots in PadelTracker100 with the app's own form code.

Usage: python reference/padeltracker100.py path/to/labels

Writes pro_shots.csv beside this file. Then run `python -m app.form.ranges` to recalculate the good
ranges. The labels are the six pose, ball and shot files of https://zenodo.org/records/14653706
(CC BY 4.0), named F_pose.json, F_ball.json, F_shots.csv, and M_ for the men's final. The match
videos in the same download are not needed, and their rights are unclear.
"""

import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from app.form.measure import (
    ANKLE_HEIGHT,
    ANKLES,
    HIPS,
    WRISTS,
    Body,
    Moment,
    Movie,
    measure_shot,
)
from app.schemas import Handedness, MeasureKey, ShotType
from app.tracks import Camera

FPS, WIDTH, HEIGHT = 30, 1920, 1080
FILMED = 25  # pictures a second. The videos hold 30, so every sixth frame repeats the one before
EYES = (1, 2)
BALL = 0.03  # metres from the floor to the middle of a ball that touches it
REACH = 0.6  # metres from the wrist to a ball that is hit low
# Found frame and real one. The ball flies past the racket in front of the player, long before it
BY_EYE = {("M", 20050): 20061}

# The paper gives the camera's place: 7.6 m high and 15.5 m behind the glass. Its tilt and zoom
# were fitted so that players who serve stand just behind the service lines.
CAMERA_PLACE, TILT, FOCAL = np.array([5, -15.5, 7.6]), math.radians(16.72), 2904.3
SIN, COS = math.sin(TILT), math.cos(TILT)
TURN = np.array([[1, 0, 0], [0, -SIN, -COS], [0, COS, -SIN]])
LENS = np.array([[FOCAL / WIDTH, 0, 0.5], [0, FOCAL / HEIGHT, 0.5], [0, 0, 1]])
CAMERA = Camera(LENS @ np.c_[TURN, -TURN @ CAMERA_PLACE], WIDTH / HEIGHT)

# All shots are scaled to a player 1.80 m tall. Women look 1.57 m tall here, and men 1.69 m
BODIES = {"F": Body(1.8, 0.322, 1.8 / 1.565), "M": Body(1.8, 0.340, 1.8 / 1.693)}


def frame_of(name: str) -> int:
    return int(re.search(r"(\d+)", name.split("_")[-1]).group(1))


def load(folder: Path, final: str) -> tuple[list[list[np.ndarray]], np.ndarray, list[str]]:
    """The people, the ball and the shot label in every frame."""
    poses = json.loads((folder / f"{final}_pose.json").read_text())
    frames = {image["id"]: frame_of(image["file_name"]) for image in poses["images"]}
    people = [[] for _ in range(max(frames.values()) + 1)]
    for person in poses["annotations"]:
        pose = np.array(person["keypoints"], float).reshape(17, 3) / [WIDTH, HEIGHT, 1]
        pose[:, 2] = 1  # Checked by the dataset's authors, so there is no confidence
        people[frames[person["image_id"]]].append(pose)

    balls = json.loads((folder / f"{final}_ball.json").read_text())
    frames = {image["id"]: frame_of(image["file_name"]) for image in balls["images"]}
    ball = np.full((len(people), 2), np.nan)
    for box in balls["annotations"]:
        x, y, w, h = box["bbox"]
        if frames[box["image_id"]] < len(ball):
            ball[frames[box["image_id"]]] = (x + w / 2) / WIDTH, (y + h / 2) / HEIGHT

    labels = [""] * len(people)
    with (folder / f"{final}_shots.csv").open(newline="") as file:
        for row in csv.DictReader(file, delimiter=";"):
            if frame_of(row["file_name"]) < len(labels):
                labels[frame_of(row["file_name"])] = row["category"]
    return people, ball, labels


def follow(people: list[list[np.ndarray]]) -> list[dict[int, np.ndarray]]:
    """Link each person to the nearest one in the next frame. Returns {person: pose} per frame."""
    followed: list[dict[int, np.ndarray]] = []
    last: dict[int, np.ndarray] = {}
    count = 0
    for poses in people:
        now, places = {}, {}
        for pose in poses:
            feet = pose[ANKLES, :2].mean(axis=0) * [WIDTH, HEIGHT]
            near = [(np.linalg.norm(feet - last[i]), i) for i in last if i not in now]
            distance, person = min(near, default=(np.inf, -1))
            if distance > 60:
                person, count = count, count + 1
            now[person], places[person] = pose, feet
        followed.append(now)
        last = places
    return followed


def segments(labels: list[str]) -> list[tuple[str, int, int]]:
    """Each labelled shot with its first and last frame."""
    edges = [i for i in range(1, len(labels)) if labels[i] != labels[i - 1]]
    parts = zip([0, *edges], [*edges, len(labels)], strict=True)
    return [(labels[a], a, b - 1) for a, b in parts if labels[a] not in ("", ".", "0")]


def closest(
    people: list[dict[int, np.ndarray]],
    ball: np.ndarray,
    frames: range,
    racket: tuple[int, int] | None = None,
) -> tuple[float, int, int, int] | None:
    """Where the ball is closest to a wrist: metres, frame, person and wrist. Give the person and
    wrist of the `racket` once known, as the free hand points at the ball before a forehand."""
    found = None
    for frame in frames[slice(*np.searchsorted(frames, (1, len(ball) - 1)))]:
        for person, pose in people[frame].items():
            depth = floor_depth(pose)
            wrists, place = (
                CAMERA.on_plane(points, 1, depth) for points in (pose[WRISTS, :2], ball[frame])
            )
            for wrist, distance in enumerate(np.linalg.norm(wrists - place, axis=1)):
                if racket in (None, (person, wrist)) and distance < (found or (0.75,))[0]:
                    found = (float(distance), frame, person, wrist)
    return found


def contact(
    people: list[dict[int, np.ndarray]],
    ball: np.ndarray,
    segment: tuple[str, int, int],
    racket: tuple[int, int],
) -> int | None:
    """The frame of the hit, given the person and wrist of the racket. Compared with the videos by
    eye, it was within 2 frames in 132 of 133 hits. BY_EYE corrects the other one."""
    label, first, last = segment
    hit = closest(people, ball, range(first - 2, last + 11), racket)
    if not hit or hit[0] > REACH:  # Some labels end long before the hit
        hit = closest(people, ball, range(first - 2, last + 21), racket)
    if not hit or label == "Smash":
        return hit and hit[1]
    # A low ball can pass the hand just before or after the hit. The hit is where it turns sharply
    turns = {hit[1]: turn(ball, hit[1])}
    for frame in range(hit[1] - 4, hit[1] + 5):
        near = closest(people, ball, range(frame, frame + 1), racket)
        if near and near[0] < REACH:
            turns[frame] = turn(ball, frame)
    sharpest = max(turns, key=turns.get)
    return sharpest if turns[sharpest] >= 2 * turns[hit[1]] > 0 else hit[1]


def turn(ball: np.ndarray, frame: int) -> float:
    """How sharply the ball turns, in pixels per frame. 0 if too little of it was seen."""
    speeds = []
    for part in (np.arange(frame - 3, frame + 1), np.arange(frame, frame + 4)):
        part = part[(part >= 0) & (part < len(ball))]
        part = part[np.isfinite(ball[part, 0])]
        if len(part) < 3:
            return 0
        speeds.append(np.polyfit(part - frame, ball[part] * [WIDTH, HEIGHT], 1)[0])
    return float(np.linalg.norm(speeds[1] - speeds[0]))


def new_pictures(people: list[dict[int, np.ndarray]], ball: np.ndarray) -> np.ndarray:
    """The frames that do not repeat the one before. Which of six frames is the repeat shifts at a
    cut in the video, so it is the one with the least movement in the 49 frames around it."""
    moved = np.ones(len(ball))
    pixels = np.array([WIDTH, HEIGHT])
    for frame in range(1, len(ball)):
        now, last = people[frame], people[frame - 1]
        steps = [np.abs(now[i] - last[i])[:, :2] @ pixels / 2 for i in now.keys() & last.keys()]
        # As a share of a clear movement: 3 pixels for the body, 6 for the ball
        shares = [np.median([step.mean() for step in steps]) / 3] if steps else []
        if np.isfinite(ball[frame - 1 : frame + 1]).all():
            shares.append(np.linalg.norm((ball[frame] - ball[frame - 1]) * pixels) / 6)
        if shares:
            moved[frame] = np.mean(np.minimum(shares, 1))
    new = np.ones(len(ball), bool)
    for frame in range(1, len(ball)):
        around = np.arange(max(frame - 24, 1), min(frame + 25, len(ball)))
        movement = [moved[around[around % 6 == place]].mean() for place in range(6)]
        new[frame] = np.argmin(movement) != frame % 6
    return np.flatnonzero(new)


def arrival(ball: np.ndarray, last_hit: int, hit: int, depth: float) -> str:
    """How the ball came: as a volley, direct after one bounce, or off the side or back glass.
    Empty if too little of it was seen. `ball` has only new pictures, `depth` is the player's.

    The path of the ball turns sharply at each touch of the floor or the glass. The side glass
    mostly turns it sideways. After a high lob the touch of the back glass is hard to see, so one
    deep bounce long before the hit counts as off the back glass."""
    if not 4 < hit - last_hit < 130 or np.isfinite(ball[last_hit:hit, 0]).mean() < 0.75:
        return ""
    turns: dict[int, np.ndarray] = {}  # Change of speed, sideways and up
    for frame in range(max(last_hit + 4, hit - 69), hit - 2):
        parts = np.arange(frame - 3, frame + 1), np.arange(frame, frame + 4)
        before, after = (speed(ball, part, frame, depth) for part in parts)
        floor = CAMERA.on_plane(ball[frame], 2, BALL)
        if before is not None and after is not None and floor[1] < 10:  # On the player's own half
            turns[frame] = after - before + [0, 9.81 * 3 / FILMED]
    size = {frame: float(np.linalg.norm(change)) for frame, change in turns.items()}
    # No bounce is this sharp. It is a hit that the labels missed, or a wrong mark of the ball
    start = max((frame + 4 for frame in size if size[frame] > 20), default=0)
    if start > hit - 4:
        return ""
    just_before = size.pop(hit - 3, 0)  # Can be the hit itself, so it only counts on its own
    touches: list[int] = []
    for frame in sorted(size, key=size.get, reverse=True):
        if frame >= start and size[frame] > 4.5 and all(abs(frame - t) > 3 for t in touches):
            touches.append(frame)
    if not touches:
        return "direct" if just_before > 4.5 else "volley"
    first, *others = sorted(touches)
    bounce = CAMERA.on_plane(ball[first], 2, BALL)[1]
    if bounce < depth - 0.8 or (bounce < 3 and (hit - first) / FILMED > 0.6):
        return "back_glass"
    if any(abs(sideways) < 2 * abs(up) for sideways, up in (turns[t] for t in others)):
        return "back_glass"
    return "side_glass" if others else "direct"


def speed(ball: np.ndarray, part: np.ndarray, frame: int, depth: float) -> np.ndarray | None:
    """Metres per second sideways and up, for a ball this far up the court."""
    part = part[(part >= 0) & (part < len(ball))]
    part = part[np.isfinite(ball[part, 0])]
    if len(part) < 3:
        return None
    places = CAMERA.on_plane(ball[part], 1, depth)[:, [0, 2]]
    return np.polyfit(part - frame, places, 1)[0] * FILMED


def flight(ball: np.ndarray, hit: int, next_hit: int) -> str:
    """Lob or drive, by how high the ball climbs in the picture in the first second. Heights are
    read above the middle of the far half. Drives stay below 1.7 m there and lobs pass 2 m. On 92
    shots whose whole flight could be measured, this always matched the height over the net."""
    path = ball[hit + 3 : min(hit + FILMED, next_hit)]
    path = path[np.isfinite(path[:, 0])]
    if len(path) < 5:
        return ""
    highest = CAMERA.on_plane(path, 1, 15)[:, 2].max()
    return "drive" if highest < 1.7 else "lob" if highest >= 2 else ""


def floor_depth(pose: np.ndarray) -> float:
    return CAMERA.on_plane(pose[ANKLES, :2].mean(axis=0), 2, ANKLE_HEIGHT)[1]


def shots_in(folder: Path, final: str) -> list[dict[str, object]]:
    boxes, ball, labels = load(folder, final)
    people = follow(boxes)
    shown = new_pictures(people, ball)
    repeats = np.setdiff1d(np.arange(1, len(ball)), shown)
    marks = ball.copy()  # Sometimes the ball is only marked in the repeat
    marks[repeats - 1] = np.where(np.isnan(ball[repeats - 1]), ball[repeats], ball[repeats - 1])
    found, hits = [], []
    for label, first, last in segments(labels):
        hit = closest(people, ball, range(first - 2, last + 3))
        hits.append(picture(shown, hit[1] if hit else last))
        named = label in ("Forehand", "Backhand", "Smash")
        if named and hit and floor_depth(people[hit[1]][hit[2]]) < 9.5:
            found.append(((label, first, last), *hit[1:], len(hits) - 1))

    # Each player's hand: the one near the ball in overheads, or the side the ball was on
    votes: dict[int, int] = defaultdict(int)
    for (label, _, _), frame, person, wrist, _ in found:
        right = ball[frame, 0] > people[frame][person][HIPS, 0].mean()
        if label == "Smash":
            right = wrist == 1
        votes[person] += 1 if right == (label != "Backhand") else -1

    rows = {}
    for segment, _, person, _, number in found:
        # Everyone in the men's final is right-handed
        hand = Handedness.RIGHT if final == "M" or votes[person] >= 0 else Handedness.LEFT
        frame = contact(people, ball, segment, (person, 1 if hand is Handedness.RIGHT else 0))
        if frame is None:
            continue
        frame = BY_EYE.get((final, frame), frame)
        here = picture(shown, frame)
        frames = shown[max(here - 50, 0) : here + 51]
        missing = np.full((17, 3), np.nan)
        pose = np.array([people[f].get(person, missing) for f in frames])
        seen = np.isfinite(marks[frames, 0])
        times = np.arange(len(frames)) / FILMED
        movie = Movie(times, pose, marks[frames], seen, CAMERA)
        now = min(here, 50)
        kind = shot_type(segment[0], Moment(movie, BODIES[final], now), hand)
        if kind is None:
            continue
        values = measure_shot(movie, BODIES[final], hand, kind, now)
        if MeasureKey.BALL_DISTANCE not in values:
            continue  # The ball is on the far side of the hips for this label. Not checked on video
        before = hits[number - 1] if number else 0
        after = hits[number + 1] if number + 1 < len(hits) else len(shown)
        came = arrival(marks[shown], before, here, floor_depth(people[frame][person]))
        # By frame, as two labels can lead to the same hit
        rows[frame] = {
            "source": f"PadelTracker100 {final}",
            "frame": frame,
            "shot": kind,
            "hand": hand,
            "arrival": came,
            "flight": flight(marks[shown], here, after) if came not in ("", "volley") else "",
        } | {key: round(values[key].value, 3) if key in values else "" for key in MeasureKey}
    return list(rows.values())


def picture(shown: np.ndarray, frame: int) -> int:
    """Which of the new pictures this frame shows."""
    return int(np.searchsorted(shown, frame, side="right")) - 1


def shot_type(label: str, shot: Moment, hand: Handedness) -> ShotType | None:
    """Keep groundstrokes from the back, and overheads hit beside the head and not too high. The
    dataset does not separate bandejas from viboras."""
    if label != "Smash":
        return ShotType(label.lower()) if shot.y[shot.now] < 5 else None
    eyes = shot.joints[shot.now, EYES].mean(axis=0)
    beside, above = shot.ball[shot.now] - eyes
    beside *= 1 if hand is Handedness.RIGHT else -1
    return ShotType.BANDEJA if beside > 0.35 and 0.05 < above < 0.75 else None


if __name__ == "__main__":
    rows = [row for final in BODIES for row in shots_in(Path(sys.argv[1]), final)]
    keys = [key for key in MeasureKey if any(row[key] != "" for row in rows)]
    with (Path(__file__).parent / "pro_shots.csv").open("w", newline="") as file:
        fields = ["source", "frame", "shot", "hand", "arrival", "flight", *keys]
        writer = csv.DictWriter(file, fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Measured {len(rows)} shots")
