"""Reads video frames with the time each one was filmed."""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass(frozen=True)
class VideoInfo:
    width: int
    height: int
    fps: float
    frames: int
    """What the file claims. Reading to the end gives the true number."""


def video_info(path: Path) -> VideoInfo:
    video = _open(path)
    try:
        return VideoInfo(
            int(video.get(cv2.CAP_PROP_FRAME_WIDTH)),
            int(video.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            video.get(cv2.CAP_PROP_FPS),
            int(video.get(cv2.CAP_PROP_FRAME_COUNT)),
        )
    finally:
        video.release()


def read_frames(path: Path) -> Iterator[tuple[float, np.ndarray]]:
    """Every frame in order, as (seconds, RGB picture), turned upright like the app shows it."""
    video = _open(path)
    try:
        while True:
            ok, picture = video.read()
            if not ok:
                return
            seconds = video.get(cv2.CAP_PROP_POS_MSEC) / 1000
            yield seconds, cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)
    finally:
        video.release()


def _open(path: Path) -> cv2.VideoCapture:
    video = cv2.VideoCapture(str(path))
    if not video.isOpened():
        raise ValueError(f"can't read {path}")
    return video


def read_some(path: Path, count: int) -> Iterator[np.ndarray]:
    """`count` frames spread evenly over the video, or all of them if there are fewer."""
    total = video_info(path).frames
    video = _open(path)
    try:
        for i in np.unique(np.linspace(0, max(total - 1, 0), count).astype(int)):
            video.set(cv2.CAP_PROP_POS_FRAMES, int(i))
            ok, picture = video.read()
            if ok:
                yield cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)
    finally:
        video.release()
