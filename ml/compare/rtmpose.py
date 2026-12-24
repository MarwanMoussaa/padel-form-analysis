"""RTMPose, for private accuracy comparisons only.

Its weights were trained partly on images that ban commercial use (docs/licences.md), so nothing in
`tracker` may import this. To install it: pip install onnxruntime-gpu, then rtmlib with --no-deps,
because rtmlib would bring a second onnxruntime that can't use the GPU.
"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np

# Where Halpe-26 keeps the points of app.tracks.KEYPOINTS
ORDER = [*range(17), 20, 22, 24, 21, 23, 25]


class RTMPoseBody:
    name = "RTMPose-x, 26 points"
    releasable = False

    def __init__(self, weights: Path, size: tuple[int, int] = (288, 384)) -> None:
        import torch
        from rtmlib import RTMPose

        # Loads the CUDA files that came with PyTorch. Without them it falls back to the processor
        torch.zeros(1).cuda()
        self.model = RTMPose(str(weights), size, backend="onnxruntime", device="cuda")

    def points(self, pictures: Sequence[np.ndarray], boxes: Sequence[np.ndarray]) -> np.ndarray:
        out = np.full((len(boxes), len(ORDER), 3), np.nan)
        for i, (picture, box) in enumerate(zip(pictures, boxes, strict=True)):
            points, scores = self.model(picture[..., ::-1], bboxes=[box])
            out[i] = np.c_[points[0], scores[0]][ORDER]
        return out
