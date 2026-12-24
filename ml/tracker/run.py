"""Turns a video into the file the form checks read.

    python -m tracker.run video.mp4 court.json tracks.npz

`court.json` holds the marked court points: a name in `tracker.court.COURT_POINTS` to [x, y] pixels.
"""

import argparse
import json
from collections.abc import Callable
from itertools import batched, islice
from pathlib import Path

import numpy as np
import torch

from app.tracks import KEYPOINTS, Camera, PlayerTrack, Tracks
from tracker.ball import TrackNet, empty_court, fill_gaps, heat_maps, load_ball_model, shrink, spot
from tracker.court import calibrate
from tracker.people import BATCH, BodyModel, PeopleFinder, RFDETRBody
from tracker.players import People, follow, looks_of
from tracker.sides import untangle
from tracker.video import read_frames, read_some, video_info

BODY_BATCH = 2 * BATCH


def find_people(video: Path, finder: PeopleFinder) -> tuple[list[People], np.ndarray]:
    people, times = [], []
    for part in batched(read_frames(video), BATCH, strict=False):
        seconds, pictures = zip(*part, strict=True)
        for picture, (boxes, scores) in zip(pictures, finder.find(pictures), strict=True):
            people.append(People(boxes, scores, looks_of(picture, boxes)))
        times += seconds
    return people, np.array(times)


def find_ball(video: Path, model: TrackNet, frames: int) -> np.ndarray:
    """(frames, 3): x and y as fractions of the frame, and how sure the network is."""
    court = empty_court(shrink(p) for p in read_some(video, 150))
    ball = np.full((frames, 3), np.nan)
    heat = heat_maps(model, (shrink(p) for _, p in read_frames(video)), court)
    for t, one in enumerate(islice(heat, frames)):
        if found := spot(one):
            x, y, peak = found
            ball[t] = x / one.shape[1], y / one.shape[0], peak
    return ball


def find_bodies(video: Path, body: BodyModel, boxes: np.ndarray) -> np.ndarray:
    """(players, frames, 23, 3) in pixels, for boxes (players, frames, 4) with NaN where unseen."""
    players, frames = boxes.shape[:2]
    out = np.full((players, frames, len(KEYPOINTS), 3), np.nan, np.float32)
    waiting: list[tuple[int, int, np.ndarray]] = []

    def run() -> None:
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
    return out


def track(
    video: Path, marks: dict, ball_weights: Path, make_body: Callable[[], BodyModel] = RFDETRBody
) -> Tracks:
    """Each model is loaded only for its own step, because the GPU can't hold them all."""
    info = video_info(video)
    camera = calibrate(marks, info.width, info.height)
    models = {}
    finder = PeopleFinder()
    models["players"] = finder.name
    people, times = find_people(video, finder)
    del finder
    torch.cuda.empty_cache()
    index = follow(people, camera, info.width, info.height)
    boxes = np.full((len(index), len(times), 4), np.nan)
    for p, picked in enumerate(index.values()):
        for t in np.flatnonzero(picked >= 0):
            boxes[p, t] = people[t].boxes[picked[t]]
    body = make_body()
    models["body"] = body.name
    points = find_bodies(video, body, boxes)
    tall = np.nan_to_num(boxes[..., 3] - boxes[..., 1], nan=np.inf)
    points = np.stack([untangle(q, times, h) for q, h in zip(points, tall, strict=True)])
    del body
    torch.cuda.empty_cache()
    size = np.array([info.width, info.height], float)
    points[..., :2] /= size
    boxes /= np.tile(size, 2)
    models["ball"] = ball_weights.stem
    path = find_ball(video, load_ball_model(ball_weights), len(times))
    filled = fill_gaps(path, times)
    return Tracks(
        fps=info.fps,
        width=info.width,
        height=info.height,
        times=times,
        players=[
            PlayerTrack(name, points[p], boxes[p], feet(points[p], boxes[p], camera))
            for p, name in enumerate(index)
        ],
        ball=path,
        ball_filled=filled,
        camera=camera,
        models=models,
        # The ball weights learnt from footage we have no licence for
        test_only=True,
    )


def feet(points: np.ndarray, boxes: np.ndarray, camera: Camera) -> np.ndarray:
    """Court x and y between the ankles, or under the box when the ankles are unclear."""
    ankles = points[:, 15:17]
    middle = ankles[..., :2].mean(axis=1)
    under = np.c_[(boxes[:, 0] + boxes[:, 2]) / 2, boxes[:, 3]]
    clear = (ankles[..., 2] > 0.3).all(axis=1)
    # An ankle is about 8 cm above the floor
    from_ankles = camera.on_plane(camera.straighten(middle), 2, 0.08)[:, :2]
    from_box = camera.on_plane(camera.straighten(under), 2, 0)[:, :2]
    return np.where(clear[:, None], from_ankles, from_box)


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
