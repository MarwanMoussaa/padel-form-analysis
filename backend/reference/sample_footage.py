"""Make the sample sessions with real players, from the women's final in PadelTracker100.

Usage: python reference/sample_footage.py path/to/labels path/to/2022_BCN_FinalF_1.mp4 [folder]

Writes one video and one file of tracks per session, and `samples.json`, to the folder that the app
reads samples from (see `app/sample_footage.py`). Needs ffmpeg. The labels are the same files that
`padeltracker100.py` takes, and the video is in the same download.

Never commit or publish the result: the labels are CC BY 4.0, but the video is not licensed. It is
for trying the app in private until its owner gives permission.

All four sessions follow the same right-handed player, whenever they are on the near side. The
body and ball positions and the shot types are the dataset's. The split into sessions and the dates
are made up.
"""

import datetime as dt
import subprocess
import sys
from pathlib import Path

import numpy as np
from padeltracker100 import CAMERA, FPS, HEIGHT, WIDTH, floor_depth, load

from app import videos
from app.config import get_settings
from app.form.measure import ANKLE_HEIGHT, ANKLES, smooth
from app.sample_footage import FilmedHit, FilmedSample, FilmedSamples
from app.schemas import Handedness, Movement, PlayerPosition, SessionKind, ShotType
from app.tracks import KEYPOINTS, PlayerTrack, Tracks

FH, BH, BANDEJA = ShotType.FOREHAND, ShotType.BACKHAND, ShotType.BANDEJA
FV, BV = ShotType.FOREHAND_VOLLEY, ShotType.BACKHAND_VOLLEY

# The frame of each contact, checked by eye on the video. Where the ball is closest to a hand is not
# enough: before a forehand, the free hand points at the ball. Left out: shots by the other player,
# unclear ones, and those that the dataset seems to have labelled wrong
SESSIONS: list[tuple[dt.date, dict[int, ShotType]]] = [
    (
        dt.date(2026, 10, 3),
        {160: BH, 257: BH, 552: BH, 602: FH, 648: BH, 704: FH, 1215: BH, 1446: FV, 1602: BV}
        | {1700: BANDEJA, 1757: FV, 2342: BH, 2480: BANDEJA, 2504: BV, 2814: BH, 3122: BH},
    ),
    (
        dt.date(2026, 10, 24),
        {9172: BV, 9570: FH, 9792: BANDEJA, 10103: BV, 10181: BH, 10273: BH, 10848: BANDEJA}
        | {10968: FH},
    ),
    (
        dt.date(2026, 11, 21),
        {12082: BV, 12310: FH, 12588: FH, 12629: BH, 12708: FH, 12942: BH, 13268: BH, 13437: FH}
        | {13676: BV, 14018: BH, 14167: BH, 14392: FH, 14608: BV},
    ),
    (
        dt.date(2026, 12, 12),
        {14910: FH, 15048: FH, 15125: FH, 15748: BH, 16385: FH, 16485: BH, 16717: FH}
        | {16971: BANDEJA, 17029: FV, 17119: BANDEJA, 17180: FV},
    ),
]

# What is kept around each shot. The form checks look 1.6 seconds either way
BEFORE, AFTER = round(2.4 * FPS), round(2.2 * FPS)
STEP = 80  # pixels that the feet may move from one frame to the next
AT_NET = 6  # metres from the back wall


def parts_of(contacts: list[int], length: int) -> list[tuple[int, int]]:
    """The first and last frame of each stretch to keep. Shots close together share one."""
    parts: list[tuple[int, int]] = []
    for contact in sorted(contacts):
        first, last = max(contact - BEFORE, 0), min(contact + AFTER, length - 1)
        if parts and first <= parts[-1][1] + FPS:
            parts[-1] = (parts[-1][0], last)
        else:
            parts.append((first, last))
    return parts


def feet(pose: np.ndarray) -> np.ndarray:
    return pose[ANKLES, :2].mean(axis=0) * [WIDTH, HEIGHT]


def follow_player(people: list[list[np.ndarray]], part: tuple[int, int], contact: int):
    """The player's pose in each frame, starting from the near left player at contact."""
    near = [pose for pose in people[contact] if floor_depth(pose) < 9.7]
    start = min(near, key=lambda pose: feet(pose)[0])
    found = {contact: start}
    for frames in (range(contact + 1, part[1] + 1), range(contact - 1, part[0] - 1, -1)):
        last = feet(start)
        for frame in frames:
            closest = min(people[frame], key=lambda p: np.linalg.norm(feet(p) - last), default=None)
            if closest is not None and np.linalg.norm(feet(closest) - last) < STEP:
                found[frame], last = closest, feet(closest)
    return found


def tracks_of(people, ball, parts, contacts) -> Tracks:
    poses = {}
    for part in parts:
        inside = [contact for contact in contacts if part[0] <= contact <= part[1]]
        followed = [follow_player(people, part, contact) for contact in inside]
        # Starting from another shot must lead to the same player
        for other in followed[1:]:
            assert all(np.array_equal(followed[0][f], pose) for f, pose in other.items()), part
        poses |= followed[0]

    kept = [frame for first, last in parts for frame in range(first, last + 1)]
    keypoints = np.full((len(kept), len(KEYPOINTS), 3), np.nan)
    for i, frame in enumerate(kept):
        if frame in poses:
            keypoints[i, :17] = poses[frame]
    joints = keypoints[:, :17, :2]
    floor = CAMERA.on_plane(joints[:, ANKLES].mean(axis=1), 2, ANKLE_HEIGHT)[:, :2]
    seen = np.isfinite(ball[kept, 0])
    return Tracks(
        fps=FPS,
        width=WIDTH,
        height=HEIGHT,
        times=np.arange(len(kept)) / FPS,
        players=[
            PlayerTrack(
                PlayerPosition.NEAR_LEFT,
                keypoints,
                np.concatenate([joints.min(axis=1), joints.max(axis=1)], axis=1),
                floor,
            )
        ],
        ball=np.c_[ball[kept], np.where(seen, 1, np.nan)],
        ball_filled=np.zeros(len(kept), bool),
        camera=CAMERA,
        models={"all": "PadelTracker100 labels"},
    )


def movement_of(tracks: Tracks, parts: list[tuple[int, int]]) -> Movement:
    """How far the player ran in these parts, and how much of the time was spent at the net."""
    floor = tracks.players[0].floor
    distance, start = 0.0, 0
    for first, last in parts:
        part = slice(start, start + last - first + 1)
        path = np.c_[[smooth(axis, tracks.times[part]) for axis in floor[part].T]].T
        # Every fifth frame, so that a trembling point does not add up to a run
        distance += np.nansum(np.linalg.norm(np.diff(path[::5], axis=0), axis=1))
        start = part.stop
    return Movement(distance_m=round(distance), net_share=round(np.mean(floor[:, 1] > AT_NET), 2))


def cut_video(source: Path, parts: list[tuple[int, int]], target: Path) -> None:
    inputs, streams = [], ""
    for i, (first, last) in enumerate(parts):
        # Half a frame early, so that rounding can't skip the first one
        start, count = max(first - 0.5, 0) / FPS, last - first + 1
        inputs += ["-ss", f"{start:.4f}", "-t", f"{(count + 2) / FPS:.4f}", "-i", str(source)]
        # Counted, as one frame too many would leave the body behind from there on
        streams += f"[{i}:v]trim=end_frame={count},setpts=PTS-STARTPTS[v{i}];"
    joined = "".join(f"[v{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}[v]"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", streams + joined]
        # A full picture every half second, as the player jumps around in the video
        + ["-map", "[v]", "-an", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium"]
        + ["-crf", "28", "-g", "15", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target)],
        check=True,
    )


def main(labels: Path, source: Path, folder: Path) -> None:
    people, ball, _ = load(labels, "F")
    folder.mkdir(parents=True, exist_ok=True)
    samples = []
    for number, (day, shots) in enumerate(SESSIONS, start=1):
        contacts = sorted(shots)
        parts = parts_of(contacts, len(people))
        kept = [frame for first, last in parts for frame in range(first, last + 1)]
        tracks = tracks_of(people, ball, parts, contacts)
        sample = FilmedSample(
            name=f"sample-{number}",
            title=f"Sample match {number}",
            day=day,
            kind=SessionKind.MATCH,
            position=PlayerPosition.NEAR_LEFT,
            handedness=Handedness.RIGHT,
            movement=movement_of(tracks, parts),
            hits=[FilmedHit(frame=kept.index(c), type=shots[c]) for c in contacts],
        )
        tracks.save(folder / f"{sample.name}.npz")
        cut_video(source, parts, sample.video(folder))
        path = sample.video(folder)
        video = videos.probe(path, path.name, path.stat().st_size)
        assert round(video.duration_s * FPS) == len(kept), "the video and the tracks differ"
        samples.append(sample)
        megabytes = video.size_bytes / 1e6
        print(f"{sample.name}: {len(shots)} shots, {len(kept) / FPS:.0f} s, {megabytes:.1f} MB")
    (folder / "samples.json").write_bytes(FilmedSamples.dump_json(samples, indent=1))


if __name__ == "__main__":
    labels, source, *folder = map(Path, sys.argv[1:])
    main(labels, source, folder[0] if folder else get_settings().sample_dir)
