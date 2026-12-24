from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload, undefer

from app import videos
from app.config import get_settings
from app.db import Db
from app.models import SessionRow, ShotRow
from app.results import to_detail, to_summary
from app.schemas import SessionCreate, SessionDetail, SessionSummary, Shot, Status

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def find_session(session_id: str, db: Db) -> SessionRow:
    session = db.get(SessionRow, session_id)
    if session is None:
        raise HTTPException(404, "This session does not exist")
    return session


Found = Annotated[SessionRow, Depends(find_session)]


@router.get("")
def list_sessions(db: Db) -> list[SessionSummary]:
    """All sessions, newest recording first."""
    rows = db.scalars(
        select(SessionRow)
        .options(selectinload(SessionRow.shots), selectinload(SessionRow.fixes))
        .order_by(SessionRow.recorded_on.desc(), SessionRow.created_at.desc())
    )
    return [to_summary(row) for row in rows]


@router.post("", status_code=201)
def create_session(body: SessionCreate, db: Db) -> SessionDetail:
    """Describe a video. Send the video itself to /video next."""
    session = SessionRow(**body.model_dump(mode="json", exclude={"recorded_on"}))
    session.recorded_on = body.recorded_on
    db.add(session)
    db.commit()
    return to_detail(session)


@router.get("/{session_id}")
def get_session(session: Found) -> SessionDetail:
    return to_detail(session)


@router.delete("/{session_id}", status_code=204)
def delete_session(session: Found, db: Db) -> None:
    """Delete the session, its results and the app's copy of the video. Sample videos stay, so the
    samples can be loaded again."""
    video_file = None if session.is_sample else session.video_file
    db.delete(session)
    db.commit()
    if video_file is not None:
        videos.video_path(video_file).unlink(missing_ok=True)


@router.put("/{session_id}/video")
async def upload_video(
    session: Found,
    db: Db,
    request: Request,
    name: Annotated[str, Query(min_length=1, max_length=255, description="Original file name")],
) -> SessionDetail:
    """Receive the video as the raw request body and queue it for analysis."""
    if session.status != Status.AWAITING_VIDEO:
        raise HTTPException(409, "This session already has a video")
    declared = request.headers.get("content-length")
    extension = videos.check_upload(name, int(declared) if declared else None)
    file_name, size = await videos.save_stream(request.stream(), extension)
    path = videos.video_path(file_name)

    def finish() -> SessionDetail:
        video = videos.probe(path, name, size)
        session.video_file = file_name
        session.video_name = video.name
        session.video_size = video.size_bytes
        session.video_width = video.width
        session.video_height = video.height
        session.video_fps = video.fps
        session.video_duration_s = video.duration_s
        session.status = Status.QUEUED
        db.commit()
        return to_detail(session)

    try:
        return await run_in_threadpool(finish)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


@router.get("/{session_id}/video", response_class=FileResponse)
def get_video(session: Found) -> FileResponse:
    """The video. Supports range requests, so players can jump around in it."""
    if session.video_file is None:
        raise HTTPException(404, "This session has no video")
    folder = get_settings().sample_dir if session.is_sample else get_settings().video_dir
    path = folder / session.video_file
    if not path.is_file():
        raise HTTPException(404, "The video file is missing from the data folder")
    return FileResponse(path, media_type=videos.VIDEO_TYPES[path.suffix])


@router.get("/{session_id}/shots/{number}")
def get_shot(session_id: str, number: int, db: Db) -> Shot:
    """One shot with its body and ball track."""
    shot = db.get(ShotRow, (session_id, number), options=[undefer(ShotRow.track)])
    if shot is None:
        raise HTTPException(404, "This shot does not exist")
    return Shot.model_validate(shot)
