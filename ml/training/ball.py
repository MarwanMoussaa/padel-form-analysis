"""Trains the ball finder on PadelTracker100.

    python -m training.ball frames --match womens   shrink a match video once
    python -m training.ball spots           find balls that the labels miss
    python -m training.ball train NAME      train, starting from the badminton weights
    python -m training.ball train NAME --blank   train from nothing
    python -m training.ball check WEIGHTS   measure on the match it never saw

It learns from the women's final and is checked on the men's. Weights made here come from footage
we have no permission for yet, so they are for testing only (data/footage.md).
"""

import argparse
import json
import re
import shutil
import subprocess
import time
from collections import deque
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from pathlib import Path

import cv2
import numpy as np
import torch

from tracker import room_for_models
from tracker.ball import (
    SIZE,
    WINDOW,
    TrackNet,
    empty_court,
    heat_maps,
    load_ball_model,
    spots,
)

ROOT = Path(__file__).parents[2]
DATA = ROOT / "data" / "padeltracker100"
MATCHES = {"womens": "2022_BCN_FinalF_1", "mens": "2022_BCN_FinalM_1"}
BALL_RADIUS = 2.5  # pixels of the small picture
SURE = 0.5  # how bright a spot must be to count as a ball that the labels missed
CLOSE = 10.0  # pixels of the full 1080p picture that still count as found


def ball_labels(match: str) -> np.ndarray:
    """(frames, 2) pixels at 1920 x 1080, NaN where no ball is marked."""
    data = json.loads((DATA / "labels" / f"{MATCHES[match]}_ball.json").read_text())
    number = {i["id"]: int(re.search(r"(\d+)\.", i["file_name"])[1]) for i in data["images"]}
    out = np.full((max(number.values()) + 1, 2), np.nan)
    for a in data["annotations"]:
        x, y, w, h = a["bbox"]
        out[number[a["image_id"]]] = x + w / 2, y + h / 2
    return out


def shrink_match(match: str, most: int | None = None) -> None:
    """Keep every frame at the network's size, so training doesn't wait for video decoding."""
    video = DATA / f"{match}_final.mp4"
    count = len(ball_labels(match)[:most])
    path = DATA / f"{match}_small.npy"
    small = np.lib.format.open_memmap(path, "w+", np.uint8, (count, SIZE[1], SIZE[0], 3))
    # ffmpeg is six times as fast as reading full frames here and shrinking them
    ffmpeg = shutil.which("ffmpeg") or ROOT / ".tools" / "ffmpeg" / "bin" / "ffmpeg"
    command = [ffmpeg, "-v", "error", "-i", video, "-vf", f"scale={SIZE[0]}:{SIZE[1]}:flags=area"]
    command += ["-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    frame, read = small[0].size, 0
    with subprocess.Popen(command, stdout=subprocess.PIPE, bufsize=frame * 64) as reader:
        while read < count and (raw := reader.stdout.read(frame * 64)):
            some = np.frombuffer(raw, np.uint8).reshape(-1, *small.shape[1:])[: count - read]
            small[read : read + len(some)] = some
            read += len(some)
        # Without a limit, the video must end where the labels do
        extra = 0 if most else len(reader.stdout.read()) // frame
        reader.kill()
    small.flush()
    print(f"{match}: {read} frames for {count} labels, {extra} left over")


def small_frames(match: str) -> np.ndarray:
    return np.load(DATA / f"{match}_small.npy", mmap_mode="r")


def court_of(small: np.ndarray) -> np.ndarray:
    return empty_court(small[i] for i in np.linspace(0, len(small) - 1, 200).astype(int))


def find_unlabelled(match: str, weights: Path) -> None:
    """The labels miss balls that can be seen. Learning from them as they are would teach the
    network to overlook those, so this keeps what the starting weights are sure of."""
    small, found = small_frames(match), []
    heat = heat_maps(
        load_ball_model(weights), (small[i] for i in range(len(small))), court_of(small)
    )
    for t, one in enumerate(heat):
        found.append(spots(one, 1)[0])
        if t % 100 == 0:
            room_for_models()
    np.save(DATA / f"{match}_spots.npy", np.array(found, np.float32))
    unlabelled = np.isnan(ball_labels(match)[:, 0])
    extra = unlabelled & (np.array(found)[:, 2] >= SURE)
    print(f"{match}: {unlabelled.sum()} frames without a label, a sure ball in {extra.sum()}")


class Windows(torch.utils.data.Dataset):
    """Eight frames in a row, changed at random so the network does not learn this one court."""

    def __init__(self, match: str, count: int, seed: int = 0) -> None:
        self.match, self.count, self.seed = match, count, seed
        self.labels = ball_labels(match) * np.array(SIZE) / (1920, 1080)
        found = np.load(DATA / f"{match}_spots.npy")
        extra = np.isnan(self.labels[:, 0]) & (found[:, 2] >= SURE)
        self.labels[extra] = found[extra, :2] * np.array(SIZE)
        self.court = court_of(small_frames(match))
        self.small: np.ndarray | None = None
        self.epoch = 0

    def __len__(self) -> int:
        return self.count

    def __getitem__(self, i: int) -> tuple[torch.Tensor, torch.Tensor]:
        if self.small is None:
            self.small = small_frames(self.match)
        rng = np.random.default_rng((self.seed, self.epoch, i))
        frames = min(len(self.small), len(self.labels))
        # Most frames of this match show the ball, so half the frame rate also gives long moves
        gap = int(rng.choice([1, 2], p=[0.75, 0.25]))
        first = int(rng.integers(0, frames - WINDOW * gap))
        pick = first + gap * np.arange(WINDOW)
        pictures = np.concatenate([self.court[None], self.small[pick]])
        ball = self.labels[pick].copy()
        pictures, ball = self._change(pictures, ball, rng)
        x = torch.from_numpy(pictures).permute(0, 3, 1, 2).reshape(-1, SIZE[1], SIZE[0])
        return x, torch.from_numpy(targets(ball))

    def _change(self, pictures, ball, rng):
        w, h = SIZE
        zoom = float(np.exp(rng.uniform(np.log(0.7), np.log(2.2))))
        # Look where the ball is, so a close-up is not usually empty
        seen = ball[np.isfinite(ball[:, 0])]
        focus = seen[rng.integers(len(seen))] if len(seen) else np.array([w / 2, h / 2])
        centre = np.array([w / 2, h / 2])
        aim = centre if zoom <= 1 else np.clip(focus, centre / zoom, np.array(SIZE) - centre / zoom)
        aim = aim + rng.uniform(-0.2, 0.2, 2) * centre / zoom
        mirror = -1 if rng.random() < 0.5 else 1
        move = np.array(
            [
                [zoom * mirror, 0, w / 2 - zoom * mirror * aim[0]],
                [0, zoom, h / 2 - zoom * aim[1]],
            ]
        )
        colour = rng.uniform(0.7, 1.3) * rng.uniform(0.85, 1.15, 3)
        shift, order = rng.uniform(-25, 25), rng.permutation(3) if rng.random() < 0.5 else [0, 1, 2]
        table = np.clip(np.arange(256)[:, None] * colour + shift, 0, 255).astype(np.uint8)
        out = np.empty_like(pictures)
        for k, picture in enumerate(pictures):
            moved = cv2.warpAffine(picture, move, SIZE, flags=cv2.INTER_LINEAR)
            out[k] = np.stack([table[moved[..., c], c] for c in range(3)], -1)[..., order]
        # Label coordinates count from the corner of a pixel, the picture from its centre
        ball = (ball - 0.5) @ move[:, :2].T + move[:, 2] + 0.5
        outside = ((ball < 0) | (ball >= np.array(SIZE))).any(1)
        ball[outside] = np.nan
        return out, ball


def targets(ball: np.ndarray) -> np.ndarray:
    """One heat map per frame: 1 within the ball's radius, 0 elsewhere."""
    out = np.zeros((len(ball), SIZE[1], SIZE[0]), np.float32)
    reach = int(BALL_RADIUS) + 1
    for heat, (x, y) in zip(out, ball, strict=True):
        if np.isnan(x):
            continue
        rows = np.arange(max(int(y) - reach, 0), min(int(y) + reach + 1, SIZE[1]))
        cols = np.arange(max(int(x) - reach, 0), min(int(x) + reach + 1, SIZE[0]))
        far = (cols[None] + 0.5 - x) ** 2 + (rows[:, None] + 0.5 - y) ** 2
        heat[rows[0] : rows[-1] + 1, cols[0] : cols[-1] + 1] = far <= BALL_RADIUS**2
    return out


def loss_of(raw: torch.Tensor, wanted: torch.Tensor) -> torch.Tensor:
    """TrackNetV2's weighted loss, which keeps the few ball pixels from being drowned out."""
    p = raw.float().sigmoid().clamp(1e-6, 1 - 1e-6)
    hit = (1 - p) ** 2 * wanted * p.log()
    empty = p**2 * (1 - wanted) * (1 - p).log()
    return -(hit + empty).mean()


def batches(data: Windows, size: int, ahead: int = 3) -> Iterator[tuple[torch.Tensor, ...]]:
    """Prepares batches in threads. Separate processes would each take another 0.8 GB."""
    with ThreadPoolExecutor(4) as pool:
        waiting = deque()
        for start in range(0, len(data) - size + 1, size):
            waiting.append([pool.submit(_patiently, data, i) for i in range(start, start + size)])
            if len(waiting) > ahead:
                done = [f.result() for f in waiting.popleft()]
                yield tuple(torch.stack(part) for part in zip(*done, strict=True))
        while waiting:
            done = [f.result() for f in waiting.popleft()]
            yield tuple(torch.stack(part) for part in zip(*done, strict=True))


def _patiently(data: Windows, i: int) -> tuple[torch.Tensor, torch.Tensor]:
    """Waits when other programs have used up the memory, instead of losing hours of training."""
    for _ in range(60):
        try:
            return data[i]
        except MemoryError:
            time.sleep(5)
    return data[i]


def train(name: str, start: Path, blank: bool, steps: int, batch: int, rate: float) -> None:
    """Each step learns from `batch` windows, taken one at a time to need the least memory."""
    model = (TrackNet().cuda() if blank else load_ball_model(start)).train()
    optimizer = torch.optim.AdamW(model.parameters(), rate, weight_decay=1e-4)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, rate, steps, pct_start=0.05)
    windows = batches(Windows("womens", steps * batch), 1)
    scaler, begin, total = torch.amp.GradScaler("cuda"), time.time(), 0.0
    out = ROOT / "models" / "tracknetv3" / f"{name}.pt"
    for step in range(1, steps + 1):
        optimizer.zero_grad(set_to_none=True)
        for x, wanted in islice(windows, batch):
            x = x.cuda(non_blocking=True).float().div_(255)
            with torch.autocast("cuda"):
                raw = model(x)
            loss = loss_of(raw, wanted.cuda(non_blocking=True)) / batch
            scaler.scale(loss).backward()
            total += loss.item()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(optimizer)
        scaler.update()
        schedule.step()
        if step % 200 == 0 or step == steps:
            torch.save({"model": model.state_dict(), "step": step}, out)
        if step % 10 == 0:
            try:
                room_for_models()
            except MemoryError:
                torch.save({"model": model.state_dict(), "step": step}, out)
                raise
        if step % 200 == 0:
            speed = step / (time.time() - begin)
            left = (steps - step) / speed / 60
            print(f"{step} of {steps}, loss {total / 200:.2e}, {left:.0f} min left", flush=True)
            total = 0.0


def score(found: np.ndarray, truth: np.ndarray) -> dict[str, float]:
    """found: (frames, 3), truth: (frames, 2), both in 1080p pixels, NaN where there is no ball."""
    there, said = np.isfinite(truth[:, 0]), np.isfinite(found[:, 0])
    off = np.linalg.norm(found[:, :2] - truth, axis=1)
    right = there & said & (off <= CLOSE)
    return {
        "frames": len(truth),
        "with a ball": int(there.sum()),
        "found, of those with a ball": right.sum() / max(there.sum(), 1),
        "right, of those it marked": right.sum() / max(said.sum(), 1),
        "middle error in pixels": float(np.median(off[right])) if right.any() else np.nan,
    }


def check(weights: Path, match: str, first: int, count: int) -> dict[str, float]:
    small, truth = small_frames(match), ball_labels(match)
    model = load_ball_model(weights)
    part = range(first, min(first + count, len(small), len(truth)))
    heat = heat_maps(model, (small[i] for i in part), court_of(small))
    found = np.array([spots(one) for one in heat]) * (1920, 1080, 1)
    return score(np.where(found[:, 0, 2:] >= 0.5, found[:, 0], np.nan), truth[part])


def main() -> None:
    badminton = ROOT / "models" / "tracknetv3" / "badminton.pt"
    parser = argparse.ArgumentParser(description=__doc__)
    todo = parser.add_subparsers(dest="what", required=True)
    frames = todo.add_parser("frames")
    frames.add_argument("--match", choices=MATCHES, required=True)
    frames.add_argument("--most", type=int, help="stop after this many frames")
    todo.add_parser("spots")
    learn = todo.add_parser("train")
    learn.add_argument("name")
    learn.add_argument("--blank", action="store_true")
    learn.add_argument("--start", type=Path, default=badminton)
    learn.add_argument("--steps", type=int, default=6000)
    learn.add_argument("--batch", type=int, default=4)
    learn.add_argument("--rate", type=float, default=3e-4)
    test = todo.add_parser("check")
    test.add_argument("weights", type=Path)
    test.add_argument("--match", choices=MATCHES, default="mens")
    test.add_argument("--first", type=int, default=0)
    test.add_argument("--count", type=int, default=3000)
    args = parser.parse_args()
    if args.what == "frames":
        shrink_match(args.match, args.most)
    elif args.what == "spots":
        find_unlabelled("womens", badminton)
    elif args.what == "train":
        train(args.name, args.start, args.blank, args.steps, args.batch, args.rate)
    else:
        for name, value in check(args.weights, args.match, args.first, args.count).items():
            print(f"{name}: {value:.3f}" if isinstance(value, float) else f"{name}: {value}")


if __name__ == "__main__":
    main()
