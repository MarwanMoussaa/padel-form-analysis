"""What the tracker finds in a video, and the file it is kept in.

The tracker in `ml/` writes one file per video. The form checks read it. This module needs only
numpy, so neither side has to install the other's libraries.

- Points in the picture are fractions of the frame from the top left, exactly where they appear in
  the video. Pass them through `Camera.straighten` before measuring, to take out lens distortion.
- Court positions are metres: x from the left wall, y from the near back wall, z up.
- NaN means not found. Body points are never filled in or smoothed. Short gaps in the ball are
  filled, and `ball_filled` marks those frames.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from app.schemas import PlayerPosition

VERSION = 1

# The first 17 are COCO's, in COCO's order. The feet stay NaN when the body model has no feet.
KEYPOINTS = (
    "nose",
    "left_eye",
    "right_eye",
    "left_ear",
    "right_ear",
    "left_shoulder",
    "right_shoulder",
    "left_elbow",
    "right_elbow",
    "left_wrist",
    "right_wrist",
    "left_hip",
    "right_hip",
    "left_knee",
    "right_knee",
    "left_ankle",
    "right_ankle",
    "left_big_toe",
    "left_small_toe",
    "left_heel",
    "right_big_toe",
    "right_small_toe",
    "right_heel",
)

COURT_WIDTH, COURT_LENGTH = 10.0, 20.0
# Near left, near right, far right, far left: the order of `CourtMap.floor`
FLOOR_CORNERS = np.array([(0, 0, 0), (10, 0, 0), (10, 20, 0), (0, 20, 0)], float)


@dataclass(frozen=True)
class Camera:
    """A camera that does not move, linking the picture to the court."""

    matrix: np.ndarray
    """3x4, from court metres to straightened fractions of the frame."""
    aspect: float
    """Frame width divided by height."""
    bend: tuple[float, float] = (0.0, 0.0)
    """Lens distortion. Zero for a lens that keeps straight lines straight."""
    error_px: float | None = None
    """How far the marked court points land from where the camera puts them, on average."""

    def straighten(self, points: np.ndarray) -> np.ndarray:
        """Take lens distortion out of points (..., 2) seen in the picture."""
        away = np.asarray(points, float) - 0.5
        return 0.5 + away * self._stretch(away)[..., None]

    def bend_back(self, points: np.ndarray) -> np.ndarray:
        """Where straightened points (..., 2) appear in the picture."""
        target = np.asarray(points, float) - 0.5
        away = target
        for _ in range(20):
            away = target / self._stretch(away)[..., None]
        return 0.5 + away

    def _stretch(self, away: np.ndarray) -> np.ndarray:
        # Distance from the middle of the picture, in frame widths
        r2 = away[..., 0] ** 2 + (away[..., 1] / self.aspect) ** 2
        return 1 + self.bend[0] * r2 + self.bend[1] * r2**2

    def project(self, places: np.ndarray) -> np.ndarray:
        """Where places on the court (..., 3) land, as straightened fractions of the frame."""
        places = np.asarray(places, float)
        flat = places @ self.matrix[:, :3].T + self.matrix[:, 3]
        with np.errstate(divide="ignore", invalid="ignore"):
            # A place behind the camera has no point in the picture
            return np.where(flat[..., 2:] > 0, flat[..., :2] / flat[..., 2:], np.nan)

    def on_plane(self, points: np.ndarray, axis: int, at: float | np.ndarray) -> np.ndarray:
        """The place (..., 3) seen at a straightened point, once one coordinate is known.

        `on_plane(p, 2, 0)` is a spot on the floor. `on_plane(p, 1, y)` gives the height and the
        sideways position of something as far up the court as `y`.
        """
        points = np.asarray(points, float)
        turn = np.linalg.inv(self.matrix[:, :3])
        rays = np.concatenate([points, np.ones_like(points[..., :1])], axis=-1) @ turn.T
        with np.errstate(divide="ignore", invalid="ignore"):
            steps = (at - self.position[axis]) / rays[..., axis]
        steps = np.where(steps > 0, steps, np.nan)
        return self.position + rays * steps[..., None]

    @property
    def position(self) -> np.ndarray:
        """Where the camera stands, in court metres."""
        return -np.linalg.solve(self.matrix[:, :3], self.matrix[:, 3])


@dataclass
class PlayerTrack:
    """One player through the whole video."""

    position: PlayerPosition
    """Where the player is when the video starts. They keep this name when they change sides."""
    keypoints: np.ndarray
    """(frames, 23, 3): x, y and confidence from 0 to 1, in the order of `KEYPOINTS`."""
    boxes: np.ndarray
    """(frames, 4): left, top, right and bottom."""
    floor: np.ndarray
    """(frames, 2): court x and y between the feet. Wrong by up to a metre during a jump."""


@dataclass
class Tracks:
    fps: float
    width: int
    height: int
    times: np.ndarray
    """(frames,): seconds from the start. Phones vary their frame rate, so use this for speeds."""
    players: list[PlayerTrack]
    ball: np.ndarray
    """(frames, 3): x, y and confidence from 0 to 1."""
    ball_filled: np.ndarray
    """(frames,): true where the ball was not seen and its place was worked out from its path."""
    camera: Camera | None = None
    """Missing when the court was not found. Then nothing can be given in metres."""
    models: dict[str, str] = field(default_factory=dict)
    """The model behind each part."""
    test_only: bool = True
    """True when a model's licence does not allow its results in a released app."""

    def __post_init__(self) -> None:
        n = len(self.times)
        shapes = {"ball": (self.ball, (n, 3)), "ball_filled": (self.ball_filled, (n,))}
        for p in self.players:
            shapes[f"{p.position} keypoints"] = (p.keypoints, (n, len(KEYPOINTS), 3))
            shapes[f"{p.position} boxes"] = (p.boxes, (n, 4))
            shapes[f"{p.position} floor"] = (p.floor, (n, 2))
        for name, (array, shape) in shapes.items():
            if array.shape != shape:
                raise ValueError(f"{name} has shape {array.shape}, expected {shape}")
        if len({p.position for p in self.players}) != len(self.players):
            raise ValueError("two players have the same starting position")

    @property
    def aspect(self) -> float:
        return self.width / self.height

    def player(self, position: PlayerPosition) -> PlayerTrack | None:
        return next((p for p in self.players if p.position == position), None)

    def save(self, path: Path) -> None:
        about = {
            "version": VERSION,
            "fps": self.fps,
            "width": self.width,
            "height": self.height,
            "players": [p.position for p in self.players],
            "models": self.models,
            "test_only": self.test_only,
            "camera": self.camera
            and {
                "matrix": self.camera.matrix.tolist(),
                "bend": list(self.camera.bend),
                "error_px": self.camera.error_px,
            },
        }
        arrays = {"times": self.times, "ball_filled": self.ball_filled}
        arrays["ball"] = self.ball.astype(np.float32)
        for i, p in enumerate(self.players):
            arrays[f"keypoints_{i}"] = p.keypoints.astype(np.float32)
            arrays[f"boxes_{i}"] = p.boxes.astype(np.float32)
            arrays[f"floor_{i}"] = p.floor.astype(np.float32)
        with path.open("wb") as file:
            np.savez_compressed(file, about=np.array(json.dumps(about)), **arrays)

    @classmethod
    def load(cls, path: Path) -> "Tracks":
        with np.load(path, allow_pickle=False) as data:
            about = json.loads(str(data["about"]))
            if about["version"] != VERSION:
                raise ValueError(f"{path} has version {about['version']}, expected {VERSION}")
            camera = about["camera"]
            return cls(
                fps=about["fps"],
                width=about["width"],
                height=about["height"],
                times=data["times"],
                players=[
                    PlayerTrack(
                        PlayerPosition(position),
                        data[f"keypoints_{i}"],
                        data[f"boxes_{i}"],
                        data[f"floor_{i}"],
                    )
                    for i, position in enumerate(about["players"])
                ],
                ball=data["ball"],
                ball_filled=data["ball_filled"],
                camera=camera
                and Camera(
                    np.array(camera["matrix"]),
                    about["width"] / about["height"],
                    tuple(camera["bend"]),
                    camera["error_px"],
                ),
                models=about["models"],
                test_only=about["test_only"],
            )
