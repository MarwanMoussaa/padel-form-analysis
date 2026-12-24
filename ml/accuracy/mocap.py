"""Reads PadelVic's motion capture (BVH files) as joint positions in metres."""

from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

# BVH joints in the order of COCO's body points 5 to 16
JOINTS = (
    "LeftShoulder",
    "RightShoulder",
    "LeftElbow",
    "RightElbow",
    "LeftWrist",
    "RightWrist",
    "LeftHip",
    "RightHip",
    "LeftKnee",
    "RightKnee",
    "LeftAnkle",
    "RightAnkle",
)


def read_bvh(path: Path) -> tuple[float, dict[str, np.ndarray]]:
    """Frames per second, and (frames, 3) metres per joint: x across, y along the court, z up."""
    head, motion = path.read_text().split("MOTION", 1)
    names, parents, offsets, open_joints = [], [], [], []
    for line in head.splitlines():
        words = line.split()
        if not words:
            continue
        if words[0] in ("ROOT", "JOINT", "End"):
            names.append(words[1] if words[0] != "End" else f"end of {names[open_joints[-1]]}")
            parents.append(open_joints[-1] if open_joints else -1)
        elif words[0] == "{":
            open_joints.append(len(names) - 1)
        elif words[0] == "}":
            open_joints.pop()
        elif words[0] == "OFFSET":
            offsets.append([float(w) for w in words[1:]])
        elif words[0] == "CHANNELS" and words[-3:] != ["Yrotation", "Xrotation", "Zrotation"]:
            raise ValueError(f"unexpected channels: {line}")
    lines = motion.strip().splitlines()
    step = float(lines[1].split(":")[1])
    values = np.array([line.split() for line in lines[2:]], float)
    places: list[np.ndarray] = []
    turns: list[Rotation | None] = []
    column = 3
    for name, parent, offset in zip(names, parents, offsets, strict=True):
        if parent < 0:
            places.append(values[:, :3] + offset)
        else:
            places.append(places[parent] + turns[parent].apply(np.array(offset)))
        if name.startswith("end of"):
            turns.append(None)
            continue
        turn = Rotation.from_euler("YXZ", values[:, column : column + 3], degrees=True)
        turns.append(turn if parent < 0 else turns[parent] * turn)
        column += 3
    if column != values.shape[1]:
        raise ValueError(f"{path} has {values.shape[1]} values per frame, expected {column}")
    # BVH has y up. Turn it so z is up, keeping it right-handed.
    out = {n: p[:, [0, 2, 1]] * (1, -1, 1) for n, p in zip(names, places, strict=True)}
    return 1 / step, out


def angle(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Degrees at b between a and c, in two or three dimensions."""
    u, v = a - b, c - b
    cos = (u * v).sum(-1) / np.linalg.norm(u, axis=-1) / np.linalg.norm(v, axis=-1)
    return np.degrees(np.arccos(np.clip(cos, -1, 1)))
