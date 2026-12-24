import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db import get_engine
from app.main import app


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """The app with its own empty data folder and database, and no sample videos."""
    monkeypatch.setenv("PADEL_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("PADEL_SAMPLE_DIR", str(tmp_path / "samples"))
    monkeypatch.delenv("PADEL_DATABASE_URL", raising=False)
    get_settings.cache_clear()
    get_engine.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
    # Windows cannot delete the folder while the database file is open
    get_engine().dispose()
    get_settings.cache_clear()
    get_engine.cache_clear()


@pytest.fixture(scope="session")
def clip(tmp_path_factory: pytest.TempPathFactory) -> bytes:
    """A one second 320x180 video at 60 frames per second."""
    path = tmp_path_factory.mktemp("clip") / "clip.mp4"
    source = "testsrc=size=320x180:rate=60:duration=1"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path.read_bytes()
