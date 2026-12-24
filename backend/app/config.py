from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Settings, each overridable with an environment variable such as PADEL_DATA_DIR."""

    model_config = SettingsConfigDict(env_prefix="PADEL_")

    # Inside the repository folder, and ignored by git.
    data_dir: Path = REPO_ROOT / "data" / "app"
    # Real footage for the sample sessions. Optional, and never committed either.
    sample_dir: Path = REPO_ROOT / "data" / "samples"
    # Empty means a SQLite file in data_dir. Set a PostgreSQL URL here when the app is hosted.
    database_url: str = ""

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{(self.data_dir / 'padel.db').as_posix()}"

    @property
    def video_dir(self) -> Path:
        return self.data_dir / "videos"


@lru_cache
def get_settings() -> Settings:
    return Settings()
