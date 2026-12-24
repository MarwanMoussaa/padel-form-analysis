"""Turns a video into the file the form checks read.

    python -m tracker.run video.mp4 court.json tracks.npz

`court.json` holds the marked court points: a name in `tracker.court.COURT_POINTS` to [x, y] pixels.
"""

import argparse
import json
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from itertools import batched, islice
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from app.tracks import KEYPOINTS, PlayerTrack, Tracks
from tracker import room_for_models
from tracker.court import calibrate
from tracker.path import drop_bodies, fill_gaps, follow_ball
from tracker.players import People, follow, looks_of, standing
from tracker.sides import untangle
from tracker.video import read_frames, read_some, video_info

if TYPE_CHECKING:
    from tracker.people import BodyModel

BATCH = 4  # pictures at a time
BODY_BATCH = 2  # players at a time. Four would be no faster, and take 0.2 GB more


def releasable_body() -> "BodyModel":
    from tracker.people import RFDETRBody

    return RFDETRBody()


def find_people(video: Path) -> tuple[str, list[People], np.ndarray]:
    """The model's name, the people in each frame, and when each frame was filmed."""
    from tracker.people import PeopleFinder

    finder = PeopleFinder()
    people, times = [], []
    for part in batched(read_frames(video), BATCH, strict=False):
        room_for_models()
        seconds, pictures = zip(*part, strict=True)
        for picture, (boxes, scores) in zip(pictures, finder.find(pictures), strict=True):
            people.append(People(boxes, scores, looks_of(picture, boxes)))
        times += seconds
    return finder.name, people, np.array(times)


def find_ball(video: Path, weights: Path) -> np.ndarray:
    """(frames, spots, 3): where the ball may be, as fractions of the frame, and how bright."""
    from tracker.ball import empty_court, heat_maps, load_ball_model, shrink, spots

    room_for_models()
    court = empty_court(shrink(p) for p in read_some(video, 150))
    small = (shrink(p) for _, p in read_frames(video))
    return np.array([spots(heat) for heat in heat_maps(load_ball_model(weights), small, court)])


def find_bodies(
    video: Path, make_body: "Callable[[], BodyModel]", boxes: np.ndarray
) -> tuple[str, np.ndarray]:
    """The model's name, and (players, frames, 23, 3) in pixels.

    boxes: (players, frames, 4), with NaN where a player was not seen.
    """
    body = make_body()
    players, frames = boxes.shape[:2]
    out = np.full((players, frames, len(KEYPOINTS), 3), np.nan, np.float32)
    waiting: list[tuple[int, int, np.ndarray]] = []

    def run() -> None:
        room_for_models()
        found = body.points([w[2] for w in waiting], [boxes[p, t] for p, t, _ in waiting])
        for (p, t, _), points in zip(waiting, found, strict=True):
            out[p, t, : len(points)] = points
        waiting.clear()

    for t, (_, picture) in enumerate(islice(read_frames(video), frames)):
        waiting += [(p, t, picture) for p in range(players) if np.isfinite(boxes[p, t, 0])]
        if len(waiting) >= BODY_BATCH:
            run()
    if waiting:
        run()
    return body.name, out


def alone(step: Callable, *given):
    """Run a step in a process of its own, so that all its memory is free again for the next one."""
    with ProcessPoolExecutor(1, max_tasks_per_child=1) as process:
        return process.submit(step, *given).result()


def track(
    video: Path,
    marks: dict,
    ball_weights: Path,
    make_body: "Callable[[], BodyModel]" = releasable_body,
) -> Tracks:
    info = video_info(video)
    camera = calibrate(marks, info.width, info.height)
    models = {"ball": ball_weights.stem}
    models["players"], people, times = alone(find_people, video)
    index = follow(people, camera, info.width, info.height)
    if not index:
        raise ValueError("no frame shows two players on each side of the net")
    boxes = np.full((len(index), len(times), 4), np.nan)
    for p, picked in enumerate(index.values()):
        for t in np.flatnonzero(picked >= 0):
            boxes[p, t] = people[t].boxes[picked[t]]
    models["body"], points = alone(find_bodies, video, make_body, boxes)
    tall = np.nan_to_num(boxes[..., 3] - boxes[..., 1], nan=np.inf)
    points = np.stack([untangle(q, times, h) for q, h in zip(points, tall, strict=True)])
    size = np.array([info.width, info.height], float)
    points[..., :2] /= size
    boxes /= np.tile(size, 2)
    aspect = info.width / info.height
    found = drop_bodies(alone(find_ball, video, ball_weights), points, aspect)
    path = follow_ball(found, times, aspect)
    filled = fill_gaps(path, times)
    return Tracks(
        fps=info.fps,
        width=info.width,
        height=info.height,
        times=times,
        players=[
            PlayerTrack(name, points[p], boxes[p], standing(points[p], boxes[p], camera))
            for p, name in enumerate(index)
        ],
        ball=path,
        ball_filled=filled,
        camera=camera,
        models=models,
        # The ball weights learnt from footage we have no licence for
        test_only=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("court", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--ball", type=Path, required=True, help="weights of the ball finder")
    args = parser.parse_args()
    marks = json.loads(args.court.read_text())
    track(args.video, marks, args.ball).save(args.out)


if __name__ == "__main__":
    main()
