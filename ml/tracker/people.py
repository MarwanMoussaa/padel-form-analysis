"""Finds people and their body points with models that may be released.

Both come from RF-DETR (https://github.com/roboflow/rf-detr, Apache 2.0). The body model sees one
player at a time, cut out and enlarged, because a player fills too little of the whole frame.
"""

from collections.abc import Sequence
from typing import Protocol

import cv2
import numpy as np

COCO_PERSON = 1
MARGIN = 1.25  # how much wider and taller than the player the cut-out is


class BodyModel(Protocol):
    name: str
    releasable: bool

    def points(self, pictures: Sequence[np.ndarray], boxes: Sequence[np.ndarray]) -> np.ndarray:
        """(players, points, 3): x and y in pixels of the picture, and confidence."""


def _fast(model):
    """The half-precision version of a model. Compiling it as well would save another tenth of the
    time, but takes 1.5 GB more memory to start."""
    import torch

    # This library is for convolutions, which these models hardly use, and takes 0.2 GB
    torch.backends.cudnn.enabled = False
    return model.inference(compile=False, dtype="float16")


class PeopleFinder:
    def __init__(self, threshold: float = 0.3) -> None:
        from rfdetr import RFDETRLarge

        self.name = "RF-DETR Large"
        self.threshold = threshold
        self.model = _fast(RFDETRLarge())

    def find(self, pictures: Sequence[np.ndarray]) -> list[tuple[np.ndarray, np.ndarray]]:
        """For each picture, boxes in pixels (left, top, right, bottom) and scores."""
        out = []
        for found in self.model.predict(list(pictures), threshold=self.threshold):
            people = found.class_id == COCO_PERSON
            out.append((found.xyxy[people], found.confidence[people]))
        return out


def cut_out(picture: np.ndarray, box: np.ndarray, side: int) -> tuple[np.ndarray, np.ndarray]:
    """A square cut-out around a box, enlarged to `side` pixels, and the 2x3 matrix that made it."""
    middle = (box[:2] + box[2:]) / 2
    reach = max(box[2] - box[0], box[3] - box[1]) * MARGIN
    zoom = side / reach
    to_cut = np.array(
        [[zoom, 0, side / 2 - zoom * middle[0]], [0, zoom, side / 2 - zoom * middle[1]]]
    )
    cut = cv2.warpAffine(picture, to_cut, (side, side), flags=cv2.INTER_LINEAR)
    return cut, to_cut


class RFDETRBody:
    """17 COCO points. A preview model, meant to be trained further on padel."""

    name = "RF-DETR Keypoint preview"
    releasable = True

    def __init__(self) -> None:
        from rfdetr import RFDETRKeypointPreview

        model = RFDETRKeypointPreview()
        self.side = model.model.resolution
        self.model = _fast(model)

    def points(self, pictures: Sequence[np.ndarray], boxes: Sequence[np.ndarray]) -> np.ndarray:
        cuts, moves = zip(
            *(cut_out(p, b, self.side) for p, b in zip(pictures, boxes, strict=True)), strict=True
        )
        answers = self.model.predict(list(cuts), threshold=0.1)
        out = np.full((len(boxes), 17, 3), np.nan)
        for i, (found, move, box) in enumerate(zip(answers, moves, boxes, strict=True)):
            if not len(found):
                continue
            zoom, shift = move[0, 0], move[:, 2]
            # The cut-out may show a partner too: take the person who fills the box best
            best = max(
                range(len(found)),
                key=lambda k: _overlap(found.data["xyxy"][k], box * zoom + np.tile(shift, 2)),
            )
            out[i, :, :2] = (found.xy[best] - shift) / zoom
            out[i, :, 2] = found.keypoint_confidence[best]
        return out


def _overlap(a: np.ndarray, b: np.ndarray) -> float:
    both = np.clip(np.minimum(a[2:], b[2:]) - np.maximum(a[:2], b[:2]), 0, None).prod()
    return both / ((a[2:] - a[:2]).prod() + (b[2:] - b[:2]).prod() - both)
