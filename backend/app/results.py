"""Store an analysis and turn database rows into API shapes."""

from sqlalchemy.orm import Session

from app.models import FixRow, SessionRow, ShotRow
from app.schemas import Analysis, SessionDetail, SessionSummary, Status, Video


def save_analysis(db: Session, session: SessionRow, analysis: Analysis) -> None:
    """Store the engine's result and mark the session ready. Replaces any earlier result."""
    result = analysis.model_dump(mode="json")
    session.shots.clear()
    session.fixes.clear()
    db.flush()
    session.frame_aspect = result["frame_aspect"]
    session.court = result["court"]
    session.movement = result["movement"]
    session.shots = [ShotRow(**shot) for shot in result["shots"]]
    session.fixes = [FixRow(position=i, **fix) for i, fix in enumerate(result["fixes"])]
    session.status = Status.READY
    db.commit()


def to_summary(session: SessionRow) -> SessionSummary:
    return SessionSummary.model_validate(_fields(session))


def to_detail(session: SessionRow) -> SessionDetail:
    return SessionDetail.model_validate(_fields(session))


def _fields(session: SessionRow) -> dict[str, object]:
    fields = {column.key: getattr(session, column.key) for column in SessionRow.__table__.columns}
    video = None
    if session.video_file is not None:
        video = Video(
            name=session.video_name,
            size_bytes=session.video_size,
            width=session.video_width,
            height=session.video_height,
            fps=session.video_fps,
            duration_s=session.video_duration_s,
        )
    return fields | {
        "video": video,
        "shot_count": len(session.shots),
        "fix_count": len(session.fixes),
        "shots": session.shots,
        "fixes": session.fixes,
    }
