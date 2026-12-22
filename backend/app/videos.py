"""Saving uploaded videos and reading their basic facts."""

import json
import shutil
import subprocess
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import anyio
from fastapi import HTTPException

from app.config import get_settings
from app.schemas import Video

# Media type per accepted extension
VIDEO_TYPES = {
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".m4v": "video/x-m4v",
    ".mkv": "video/x-matroska",
    ".webm": "video/webm",
}
SPARE_BYTES = 1024**3


def prepare_storage() -> None:
    """Create the folders and clear uploads that a crash left unfinished."""
    video_dir = get_settings().video_dir
    video_dir.mkdir(parents=True, exist_ok=True)
    for part in video_dir.glob("*.part"):
        part.unlink()


def video_path(file_name: str) -> Path:
    return get_settings().video_dir / file_name


def check_upload(name: str, declared_size: int | None) -> str:
    """Refuse what can't be analysed or won't fit, before receiving it. Returns the extension."""
    extension = Path(name).suffix.lower()
    if extension not in VIDEO_TYPES:
        raise HTTPException(415, f"Use one of these video types: {', '.join(VIDEO_TYPES)}")
    free = shutil.disk_usage(get_settings().video_dir).free
    if declared_size is not None and declared_size > free - SPARE_BYTES:
        raise HTTPException(
            507, f"Not enough disk space. The app has {free / 1e9:.1f} GB free and keeps 1 GB spare"
        )
    return extension


async def save_stream(chunks: AsyncIterator[bytes], extension: str) -> tuple[str, int]:
    """Write straight to the data folder, never through the system temp folder. A match can be
    many gigabytes, and the system drive may be nearly full."""
    name = uuid.uuid4().hex
    part = video_path(f"{name}.part")
    size = 0
    try:
        async with await anyio.open_file(part, "wb") as file:
            async for chunk in chunks:
                size += await file.write(chunk)
        if size == 0:
            raise HTTPException(422, "The video is empty")
        part.rename(video_path(name + extension))
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    return name + extension, size


def probe(path: Path, name: str, size: int) -> Video:
    """Read size, frame rate and length with ffprobe. Without ffprobe they stay unknown."""
    video = Video(name=name, size_bytes=size, width=None, height=None, fps=None, duration_s=None)
    if shutil.which("ffprobe") is None:
        return video
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-of", "json"]
        + ["-show_entries", "stream=width,height,avg_frame_rate:format=duration"]
        + ["-show_entries", "stream_side_data=rotation", str(path)],
        capture_output=True,
        text=True,
    )
    info = json.loads(result.stdout or "{}")
    if result.returncode != 0 or not info.get("streams"):
        raise HTTPException(422, "This file could not be read as a video")

    stream = info["streams"][0]
    width, height = stream["width"], stream["height"]
    # Phones store portrait video sideways with a rotation note
    rotation = next((d["rotation"] for d in stream.get("side_data_list", []) if "rotation" in d), 0)
    if abs(rotation) % 180 == 90:
        width, height = height, width
    frames, _, seconds = stream["avg_frame_rate"].partition("/")
    duration = info.get("format", {}).get("duration")
    return video.model_copy(
        update={
            "width": width,
            "height": height,
            "fps": round(int(frames) / int(seconds), 2) if int(seconds or 0) else None,
            "duration_s": float(duration) if duration else None,
        }
    )
