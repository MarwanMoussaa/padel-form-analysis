import shutil
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.routing import APIRoute

from app import history, samples, sessions
from app.db import upgrade_database
from app.videos import prepare_storage


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    prepare_storage()
    upgrade_database()
    yield


def operation_id(route: APIRoute) -> str:
    return route.name


app = FastAPI(
    title="Padel Form Analysis", lifespan=lifespan, generate_unique_id_function=operation_id
)
app.include_router(sessions.router)
app.include_router(history.router)
app.include_router(samples.router)


@app.get("/api/health")
def health() -> dict[str, str | bool]:
    """Report that the API is up and whether it can find ffmpeg."""
    return {"status": "ok", "ffmpeg": shutil.which("ffmpeg") is not None}
