"""Finds the players, their bodies and the ball in a padel video."""

import os
from pathlib import Path

_ROOT = Path(__file__).parents[2]
# These would otherwise go to the user folder on C:, which is nearly full on the laptop
os.environ.setdefault("RF_HOME", str(_ROOT / "models" / "rfdetr"))
os.environ.setdefault("CUDA_CACHE_PATH", str(_ROOT / ".tools" / "cache" / "cuda"))
# numpy sets half a gigabyte aside, one part per thread, and Windows counts that against the GPU
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
# Each thread that decodes video holds full pictures
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "threads;2")


def room_for_models() -> None:
    """Stop before Windows fills the system drive to make room for a model.

    When memory runs out, Windows grows its page file there. Letting that go on would harm the
    whole computer, not just this run.
    """
    if os.name != "nt":
        return
    import shutil

    free = shutil.disk_usage(Path.home().anchor).free
    if free < 2.5e9:
        raise MemoryError(f"only {free / 1e9:.1f} GB left on the system drive")
