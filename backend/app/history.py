from collections import defaultdict

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db import Db
from app.models import SessionRow
from app.schemas import (
    Certainty,
    History,
    HistoryPoint,
    HistorySession,
    MeasureHistory,
    MeasureKey,
    Measurement,
    ShotType,
    ShotTypeCount,
    Status,
)

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("")
def get_history(db: Db, shot_type: ShotType | None = None) -> History:
    """How each measurement changed over time for one shot type. Without a shot type, uses the one
    seen in most sessions. Sample sessions count only while there are no real results."""
    ready = db.scalars(
        select(SessionRow)
        .where(SessionRow.status == Status.READY)
        .options(selectinload(SessionRow.shots))
        .order_by(SessionRow.recorded_on, SessionRow.created_at)
    ).all()
    real = [session for session in ready if not session.is_sample]
    sessions = real or ready

    shot_types = count_shot_types(sessions)
    if shot_type is None and shot_types:
        shot_type = shot_types[0].type

    seen: list[HistorySession] = []
    points: dict[MeasureKey, list[HistoryPoint]] = defaultdict(list)
    for session in sessions:
        count = sum(shot.type == shot_type for shot in session.shots)
        if count == 0:
            continue
        seen.append(
            HistorySession(
                id=session.id, title=session.title, recorded_on=session.recorded_on, shots=count
            )
        )
        clear: dict[MeasureKey, list[Measurement]] = defaultdict(list)
        for shot in session.shots:
            if shot.type == shot_type and shot.type_certainty == Certainty.SURE:
                for measurement in map(Measurement.model_validate, shot.measurements):
                    if measurement.certainty is Certainty.SURE:
                        clear[measurement.key].append(measurement)
        for key, measurements in clear.items():
            points[key].append(to_point(session, measurements))

    return History(
        is_sample=bool(sessions) and not real,
        shot_types=shot_types,
        shot_type=shot_type,
        sessions=seen,
        measures=[MeasureHistory(key=key, points=points[key]) for key in MeasureKey if points[key]],
    )


def count_shot_types(sessions: list[SessionRow]) -> list[ShotTypeCount]:
    seen: dict[str, list[str]] = defaultdict(list)
    for session in sessions:
        for shot in session.shots:
            seen[shot.type].append(session.id)
    counts = [
        ShotTypeCount(type=type_, sessions=len(set(ids)), shots=len(ids))
        for type_, ids in seen.items()
    ]
    return sorted(counts, key=lambda count: (-count.sessions, -count.shots, count.type))


def to_point(session: SessionRow, measurements: list[Measurement]) -> HistoryPoint:
    low, high = measurements[0].low, measurements[0].high
    ranged = [m for m in measurements if m.low is not None or m.high is not None]
    return HistoryPoint(
        session_id=session.id,
        recorded_on=session.recorded_on,
        average=round(sum(m.value for m in measurements) / len(measurements), 2),
        low=low,
        high=high,
        shots=len(measurements),
        in_range=sum(is_in_range(m) for m in ranged) if ranged else None,
    )


def is_in_range(measurement: Measurement) -> bool:
    above_low = measurement.low is None or measurement.value >= measurement.low
    below_high = measurement.high is None or measurement.value <= measurement.high
    return above_low and below_high
