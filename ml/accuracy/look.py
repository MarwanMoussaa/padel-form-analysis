"""Draws tracks over the video, to check them by eye.

python -m accuracy.look video.mp4 tracks.npz out.mp4 [--start seconds] [--length seconds]
"""

import argparse
import subprocess
from itertools import islice
from pathlib import Path

import cv2
import numpy as np

from app.tracks import FLOOR_CORNERS, Tracks
from tracker.video import read_frames

COLOURS = [(255, 209, 0), (0, 229, 255), (255, 92, 168), (124, 255, 107)]
BONES = [(5, 7), (7, 9), (6, 8), (8, 10), (5, 6), (5, 11), (6, 12), (11, 12)]
BONES += [(11, 13), (13, 15), (12, 14), (14, 16), (0, 5), (0, 6)]


def draw(picture: np.ndarray, tracks: Tracks, t: int, tail: int = 12) -> np.ndarray:
    size = np.array([tracks.width, tracks.height])
    if tracks.camera:
        edge = np.linspace(FLOOR_CORNERS, np.roll(FLOOR_CORNERS, -1, axis=0), 30, axis=1)
        line = tracks.camera.bend_back(tracks.camera.project(edge.reshape(-1, 3))) * size
        for a, b in zip(line[:-1], line[1:], strict=True):
            if np.isfinite([a, b]).all():
                cv2.line(picture, _dot(a), _dot(b), (255, 255, 255), 1, cv2.LINE_AA)
    for player, colour in zip(tracks.players, COLOURS, strict=False):
        points = player.keypoints[t, :, :2] * size
        sure = player.keypoints[t, :, 2]
        for a, b in BONES:
            if np.isfinite(points[[a, b]]).all() and min(sure[a], sure[b]) > 0.3:
                cv2.line(picture, _dot(points[a]), _dot(points[b]), colour, 2, cv2.LINE_AA)
        box = player.boxes[t] * np.tile(size, 2)
        if np.isfinite(box).all():
            text = f"{player.position} {player.floor[t, 0]:.1f}, {player.floor[t, 1]:.1f} m"
            where = (int(box[0]), int(box[1]) - 6)
            cv2.putText(picture, text, where, cv2.FONT_HERSHEY_SIMPLEX, 0.5, colour, 1, cv2.LINE_AA)
    for k in range(max(0, t - tail), t + 1):
        spot = tracks.ball[k, :2] * size
        if np.isfinite(spot).all():
            colour = (255, 140, 0) if tracks.ball_filled[k] else (255, 255, 0)
            cv2.circle(picture, _dot(spot), 9 if k == t else 3, colour, 2, cv2.LINE_AA)
    return picture


def _dot(point: np.ndarray) -> tuple[int, int]:
    return int(round(point[0])), int(round(point[1]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("tracks", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--length", type=float, default=15)
    args = parser.parse_args()
    tracks = Tracks.load(args.tracks)
    first, last = np.searchsorted(tracks.times, [args.start, args.start + args.length])
    command = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24"]
    command += ["-s", f"{tracks.width}x{tracks.height}", "-r", str(tracks.fps), "-i", "-"]
    command += ["-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", str(args.out)]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as writer:
        frames = islice(read_frames(args.video), int(first), int(last))
        for t, (_, picture) in enumerate(frames, int(first)):
            writer.stdin.write(draw(picture, tracks, t).tobytes())
        writer.stdin.close()


if __name__ == "__main__":
    main()
