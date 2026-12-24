"""Finds the ball in every frame.

The network is TrackNetV3's tracking half (https://github.com/qaz812345/TrackNetV3, MIT). It sees
eight frames in a row together with the empty court, because one frame alone rarely tells a small
blurred ball from a white line or a lamp. It draws one heat map per frame, bright where the ball is.
"""

from collections.abc import Iterable, Iterator
from itertools import islice
from pathlib import Path

import cv2
import numpy as np
import torch
from torch import nn

WINDOW = 8
SIZE = (512, 288)  # width and height the network was first trained at
FAINT = 0.05  # where a blob ends. tracker.path decides which blobs are the ball
LONGEST_GAP = 0.2  # seconds: longer than this, the ball may have bounced or been hit unseen


def _convs(channels_in: int, channels: int, count: int) -> nn.Module:
    block = nn.Module()
    for i in range(count):
        conv = nn.Module()
        conv.conv = nn.Conv2d(channels_in if i == 0 else channels, channels, 3, 1, 1, bias=False)
        conv.bn = nn.BatchNorm2d(channels)
        block.add_module(f"conv_{i + 1}", conv)
    return block


def _run(block: nn.Module, x: torch.Tensor) -> torch.Tensor:
    for conv in block.children():
        x = torch.relu(conv.bn(conv.conv(x)))
    return x


class TrackNet(nn.Module):
    """Same layer names as the published weights, so they load as they are."""

    def __init__(self, window: int = WINDOW) -> None:
        super().__init__()
        self.down_block_1 = _convs(3 * (window + 1), 64, 2)
        self.down_block_2 = _convs(64, 128, 2)
        self.down_block_3 = _convs(128, 256, 3)
        self.bottleneck = _convs(256, 512, 3)
        self.up_block_1 = _convs(768, 256, 3)
        self.up_block_2 = _convs(384, 128, 2)
        self.up_block_3 = _convs(192, 64, 2)
        self.predictor = nn.Conv2d(64, window, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """(batch, 3 * (1 + window), height, width) to heat maps before the sigmoid."""
        half, double = nn.functional.max_pool2d, nn.functional.interpolate
        a = _run(self.down_block_1, x)
        b = _run(self.down_block_2, half(a, 2))
        c = _run(self.down_block_3, half(b, 2))
        x = _run(self.bottleneck, half(c, 2))
        x = _run(self.up_block_1, torch.cat([double(x, scale_factor=2), c], 1))
        x = _run(self.up_block_2, torch.cat([double(x, scale_factor=2), b], 1))
        x = _run(self.up_block_3, torch.cat([double(x, scale_factor=2), a], 1))
        return self.predictor(x)


def load_ball_model(weights: Path, device: str = "cuda") -> TrackNet:
    kept = torch.load(weights, map_location="cpu", weights_only=True)
    model = TrackNet()
    model.load_state_dict(kept.get("model", kept))
    return model.to(device).eval()


def shrink(picture: np.ndarray, size: tuple[int, int] = SIZE) -> np.ndarray:
    return cv2.resize(picture, size, interpolation=cv2.INTER_AREA)


def empty_court(small: Iterable[np.ndarray]) -> np.ndarray:
    """The middle value of each pixel over many frames, which leaves out whatever moves."""
    return np.median(np.stack(list(small)), axis=0).astype(np.uint8)


def spots(heat: np.ndarray, most: int = 5) -> np.ndarray:
    """(most, 3): the brightest blobs as x, y as fractions of the picture, and how bright.

    Brightest first, and NaN where there are fewer.
    """
    found = []
    count, labels, boxes, _ = cv2.connectedComponentsWithStats((heat >= FAINT).astype(np.uint8))
    for i in range(1, count):
        left, top, width, height, _ = boxes[i]
        part = np.s_[top : top + height, left : left + width]
        blob = np.where(labels[part] == i, heat[part], 0)
        rows, cols = np.nonzero(blob)
        weights = blob[rows, cols]
        # Pixel centres sit at half values
        x = left + (cols * weights).sum() / weights.sum() + 0.5
        y = top + (rows * weights).sum() / weights.sum() + 0.5
        found.append((x / heat.shape[1], y / heat.shape[0], blob.max()))
    out = np.full((most, 3), np.nan)
    found = sorted(found, key=lambda one: -one[2])[:most]
    out[: len(found)] = np.array(found).reshape(-1, 3)
    return out


@torch.inference_mode()
def heat_maps(
    model: TrackNet, small: Iterable[np.ndarray], court: np.ndarray, batch: int = 1
) -> Iterator[np.ndarray]:
    """One heat map per frame, averaged over the two windows that see it."""
    device = next(model.parameters()).device
    step = WINDOW // 2
    background = torch.from_numpy(court).to(device).permute(2, 0, 1)[None]
    frames: list[torch.Tensor] = []
    waiting: list[torch.Tensor] = []
    left_over: torch.Tensor | None = None

    def run() -> Iterator[np.ndarray]:
        nonlocal left_over
        x = torch.stack(waiting).float().div_(255)
        with torch.autocast(device.type, enabled=device.type == "cuda"):
            heat = model(x).sigmoid().float()
        for window in heat:
            first = window[:step] if left_over is None else (window[:step] + left_over) / 2
            left_over = window[step:]
            yield from first.cpu().numpy()
        waiting.clear()

    count = given = 0
    for picture in small:
        frames.append(torch.from_numpy(picture).to(device).permute(2, 0, 1))
        count += 1
        if len(frames) == WINDOW:
            waiting.append(torch.cat([background[0], *frames]))
            frames = frames[step:]
            if len(waiting) == batch:
                given += step * batch
                yield from run()
    if not count:
        return
    # Repeat the last frame until every real one has been the first half of a window
    done = (count - WINDOW) // step * step + step if count >= WINDOW else 0
    while done < count:
        frames += [frames[-1]] * (WINDOW - len(frames))
        waiting.append(torch.cat([background[0], *frames]))
        frames = frames[step:]
        done += step
        if len(waiting) == batch and done < count:
            given += step * batch
            yield from run()
    # The last window reaches past the end of the video
    yield from islice(run(), count - given)


def fill_gaps(ball: np.ndarray, times: np.ndarray) -> np.ndarray:
    """Fill short gaps in place along a smooth path. Returns which frames were filled."""
    filled = np.zeros(len(ball), bool)
    seen = np.flatnonzero(np.isfinite(ball[:, 0]))
    for a, b in zip(seen[:-1], seen[1:], strict=True):
        if b - a == 1 or times[b] - times[a] > LONGEST_GAP:
            continue
        # A curve through two points on each side follows gravity better than a straight line
        near = [i for i in (a - 1, a, b, b + 1) if 0 <= i < len(ball) and np.isfinite(ball[i, 0])]
        inside = np.arange(a + 1, b)
        fit = np.polyfit(times[near] - times[a], ball[near, :2], min(2, len(near) - 1))
        path = np.stack([np.polyval(fit[:, c], times[inside] - times[a]) for c in (0, 1)], 1)
        low, high = ball[[a, b], :2].min(0), ball[[a, b], :2].max(0)
        room = (high - low).max() * 0.5
        ball[inside, :2] = np.clip(path, low - room, high + room)
        ball[inside, 2] = 0
        filled[inside] = True
    return filled
