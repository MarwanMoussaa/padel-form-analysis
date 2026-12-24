import datetime as dt
import uuid
from typing import Any

from sqlalchemy import JSON, BigInteger, ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.schemas import Status


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON, list[Any]: JSON}


def new_id() -> str:
    return uuid.uuid4().hex


def now() -> dt.datetime:
    return dt.datetime.now(dt.UTC).replace(tzinfo=None)


class SessionRow(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    created_at: Mapped[dt.datetime] = mapped_column(default=now)
    title: Mapped[str] = mapped_column(String(120))
    recorded_on: Mapped[dt.date] = mapped_column(index=True)
    kind: Mapped[str] = mapped_column(String(20))
    camera_angle: Mapped[str] = mapped_column(String(20))
    player_position: Mapped[str] = mapped_column(String(20))
    handedness: Mapped[str] = mapped_column(String(20))
    height_cm: Mapped[int | None]
    focus: Mapped[str] = mapped_column(String(20))
    shot_types: Mapped[list[Any]] = mapped_column(default=list)
    status: Mapped[str] = mapped_column(String(20), default=Status.AWAITING_VIDEO.value)
    is_sample: Mapped[bool] = mapped_column(default=False)

    video_file: Mapped[str | None] = mapped_column(String(50))
    video_name: Mapped[str | None] = mapped_column(String(255))
    video_size: Mapped[int | None] = mapped_column(BigInteger)
    video_width: Mapped[int | None]
    video_height: Mapped[int | None]
    video_fps: Mapped[float | None]
    video_duration_s: Mapped[float | None]

    frame_aspect: Mapped[float | None]
    court: Mapped[dict[str, Any] | None]
    movement: Mapped[dict[str, Any] | None]

    shots: Mapped[list["ShotRow"]] = relationship(
        order_by="ShotRow.number", cascade="all, delete-orphan"
    )
    fixes: Mapped[list["FixRow"]] = relationship(
        order_by="FixRow.position", cascade="all, delete-orphan"
    )


class ShotRow(Base):
    __tablename__ = "shots"

    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"), primary_key=True)
    number: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(30), index=True)
    type_certainty: Mapped[str] = mapped_column(String(20))
    contact_time_s: Mapped[float]
    court_x: Mapped[float]
    court_y: Mapped[float]
    measurements: Mapped[list[Any]]
    # Large, so it is only read when one shot is opened
    track: Mapped[dict[str, Any]] = mapped_column(deferred=True)


class FixRow(Base):
    __tablename__ = "fixes"

    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"), primary_key=True)
    # 0 is the most important
    position: Mapped[int] = mapped_column(primary_key=True)
    shot_type: Mapped[str] = mapped_column(String(30))
    measure: Mapped[str] = mapped_column(String(30))
    title: Mapped[str]
    why: Mapped[str]
    how: Mapped[str]
    certainty: Mapped[str] = mapped_column(String(20))
    shot_numbers: Mapped[list[Any]]
