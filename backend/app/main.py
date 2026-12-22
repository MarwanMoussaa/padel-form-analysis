import shutil

from fastapi import FastAPI

app = FastAPI(title="Padel Form Analysis")


@app.get("/api/health")
def health() -> dict[str, str | bool]:
    """Report that the API is up and whether it can find ffmpeg."""
    return {"status": "ok", "ffmpeg": shutil.which("ffmpeg") is not None}
