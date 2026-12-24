"""Works out where the camera stands from points marked on the court.

All a mark needs is a spot whose place on a standard court is known. Marks off the floor, such as
the tops of the net posts and the glass, are what make heights reliable.
"""

import itertools
from collections.abc import Mapping

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from app.tracks import Camera

SERVICE = 6.95  # metres from the net to a service line
GLASS, MESH = 3.0, 4.0  # heights of the back walls: glass, then mesh on top

COURT_POINTS: dict[str, tuple[float, float, float]] = {
    "near_left": (0, 0, 0),
    "near_right": (10, 0, 0),
    "far_right": (10, 20, 0),
    "far_left": (0, 20, 0),
    "near_service_left": (0, 10 - SERVICE, 0),
    "near_service_middle": (5, 10 - SERVICE, 0),
    "near_service_right": (10, 10 - SERVICE, 0),
    "far_service_left": (0, 10 + SERVICE, 0),
    "far_service_middle": (5, 10 + SERVICE, 0),
    "far_service_right": (10, 10 + SERVICE, 0),
    "net_left_floor": (0, 10, 0),
    "net_right_floor": (10, 10, 0),
    "net_left_top": (0, 10, 0.92),
    "net_middle_top": (5, 10, 0.88),
    "net_right_top": (10, 10, 0.92),
    "near_glass_left": (0, 0, GLASS),
    "near_glass_right": (10, 0, GLASS),
    "near_mesh_left": (0, 0, MESH),
    "near_mesh_right": (10, 0, MESH),
    "far_glass_left": (0, 20, GLASS),
    "far_glass_right": (10, 20, GLASS),
    "far_mesh_left": (0, 20, MESH),
    "far_mesh_right": (10, 20, MESH),
}

FEWEST_MARKS = 6
MARKS_FOR_LENS = 8  # below this, lens distortion can't be told from a wrong camera position


def _camera(p: np.ndarray, aspect: float) -> Camera:
    """p: log of the focal length in frame widths, rotation vector, position, lens distortion."""
    f, turn = np.exp(p[0]), Rotation.from_rotvec(p[1:4]).as_matrix()
    lens = np.array([[f, 0, 0.5], [0, f * aspect, 0.5], [0, 0, 1]])
    return Camera(lens @ np.c_[turn, -turn @ p[4:7]], aspect, (float(p[7]), 0.0))


def _looking_at(position: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Rotation vector of a level camera at `position` that points at `target`."""
    ahead = (target - position) / np.linalg.norm(target - position)
    right = np.cross(ahead, (0, 0, 1))
    right /= np.linalg.norm(right)
    return Rotation.from_matrix(np.array([right, np.cross(ahead, right), ahead])).as_rotvec()


def calibrate(marks: Mapping[str, tuple[float, float]], width: int, height: int) -> Camera:
    """Find the camera from marks: a name in COURT_POINTS to its pixel in the picture."""
    if len(marks) < FEWEST_MARKS:
        raise ValueError(f"needs at least {FEWEST_MARKS} marks, got {len(marks)}")
    places = np.array([COURT_POINTS[name] for name in marks], float)
    size = np.array([width, height], float)
    seen = np.array(list(marks.values()), float) / size
    fit_lens = len(marks) >= MARKS_FOR_LENS
    free = 8 if fit_lens else 7

    def off(p: np.ndarray) -> np.ndarray:
        camera = _camera(np.append(p, [0.0] * (8 - len(p))), width / height)
        miss = (camera.project(places) - camera.straighten(seen)) * size
        # A mark behind a trial camera counts as a whole frame off
        miss = np.where(np.isfinite(miss), miss, width).ravel()
        # A weak pull towards a plain lens, for marks that say little about it
        return np.append(miss, p[7] * 5) if fit_lens else miss

    starts = []
    middle = np.array([5.0, 10.0, 0.5])
    for side, away, up, f in itertools.product(range(4), (13, 20, 30), (1.5, 4, 8), (0.6, 1, 2)):
        angle = -np.pi / 2 + side * np.pi / 2
        position = middle + (away * np.cos(angle), away * np.sin(angle), up)
        p = np.r_[np.log(f), _looking_at(position, middle), position, 0.0][:free]
        starts.append((np.abs(off(p)).sum(), len(starts), p))
    fits = [
        least_squares(off, p, loss="soft_l1", f_scale=3.0, x_scale="jac", max_nfev=300)
        for _, _, p in sorted(starts)[:6]
    ]
    best = min(fits, key=lambda fit: fit.cost).x
    miss = off(best)[: 2 * len(places)].reshape(-1, 2)
    found = _camera(np.append(best, [0.0] * (8 - len(best))), width / height)
    error = float(np.linalg.norm(miss, axis=1).mean())
    return Camera(found.matrix, found.aspect, found.bend, error)


def misses(camera: Camera, marks: Mapping[str, tuple[float, float]], width: int) -> dict:
    """How many pixels each mark is from where the camera puts it."""
    size = np.array([width, width / camera.aspect])
    out = {}
    for name, pixel in marks.items():
        there = camera.bend_back(camera.project(np.array(COURT_POINTS[name], float))) * size
        out[name] = float(np.linalg.norm(there - pixel))
    return out
