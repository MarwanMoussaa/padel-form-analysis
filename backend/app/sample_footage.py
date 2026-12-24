"""Sample sessions that show real players, for a computer that has the footage.

The footage can't be committed: the repository is public, and the video belongs to others. So it
stays in `Settings.sample_dir`, where `backend/reference/sample_footage.py` puts it:

- `samples.json`: a `FilmedSample` for each session.
- `sample-1.mp4` and `sample-1.npz`: the first session's video, and the tracks that go with it.
"""

import datetime as dt
from pathlib import Path

from pydantic import BaseModel, TypeAdapter

from app.form.report import Hit
from app.schemas import Handedness, Movement, PlayerPosition, SessionKind, ShotType
from app.tracks import Tracks


class FilmedHit(BaseModel):
    frame: int
    type: ShotType


class FilmedSample(BaseModel):
    name: str
    """Of the video and the tracks, without the extension."""
    title: str
    day: dt.date
    kind: SessionKind
    position: PlayerPosition
    handedness: Handedness
    movement: Movement
    hits: list[FilmedHit]

    def video(self, folder: Path) -> Path:
        return folder / f"{self.name}.mp4"

    def tracks(self, folder: Path) -> Tracks:
        return Tracks.load(folder / f"{self.name}.npz")

    def shots(self) -> list[Hit]:
        return [Hit(hit.frame, hit.type) for hit in self.hits]


FilmedSamples = TypeAdapter(list[FilmedSample])


def read_samples(folder: Path) -> list[FilmedSample]:
    """The filmed samples on this computer, or none."""
    listed = folder / "samples.json"
    return FilmedSamples.validate_json(listed.read_bytes()) if listed.is_file() else []
