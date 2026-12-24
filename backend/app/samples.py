"""Sample sessions, so every page can be tried before the tracker is connected.

The shots are made up. The measurements, good ranges and fixes come from the real form checks.
"""

import datetime as dt
import random
from dataclasses import dataclass

from fastapi import APIRouter
from sqlalchemy import select

from app.db import Db
from app.form.report import Hit, build_analysis
from app.models import SessionRow
from app.results import save_analysis
from app.sample_motion import FPS, Faults, SampleShot, camera, film
from app.schemas import (
    Analysis,
    Focus,
    Handedness,
    MeasureKey,
    Movement,
    PlayerPosition,
    SessionKind,
    ShotType,
)

router = APIRouter(prefix="/api/samples", tags=["samples"])

FH, BH, FV, BV = (
    ShotType.FOREHAND,
    ShotType.BACKHAND,
    ShotType.FOREHAND_VOLLEY,
    ShotType.BACKHAND_VOLLEY,
)
BANDEJA, SMASH = ShotType.BANDEJA, ShotType.SMASH

GROUND, VOLLEYS = (FH, BH), (FV, BV)


@dataclass(frozen=True)
class SampleSession:
    title: str
    day: dt.date
    kind: SessionKind
    shots: list[ShotType]
    flaw: float  # 1 is the first session, 0 would be clean technique
    movement: Movement


SESSIONS = [
    SampleSession(
        "Overheads and backhands",
        dt.date(2026, 10, 3),
        SessionKind.TRAINING,
        [BH] * 4 + [BANDEJA] * 6 + [SMASH] * 2,
        1.0,
        Movement(distance_m=410, net_share=0.31),
    ),
    SampleSession(
        "Bandeja practice",
        dt.date(2026, 10, 24),
        SessionKind.TRAINING,
        [BANDEJA] * 7 + [FV] * 2 + [BV] * 3,
        0.75,
        Movement(distance_m=460, net_share=0.52),
    ),
    SampleSession(
        "Drills from the back",
        dt.date(2026, 11, 21),
        SessionKind.TRAINING,
        [FH] * 4 + [BH] * 5 + [BANDEJA] * 4,
        0.5,
        Movement(distance_m=520, net_share=0.28),
    ),
    SampleSession(
        "Friendly match, first set",
        dt.date(2026, 12, 12),
        SessionKind.MATCH,
        [FH, BH, FV, BANDEJA, BV, BH, BANDEJA, SMASH, FH, BANDEJA, BV, BH, BANDEJA, FV, SMASH, FH],
        0.3,
        Movement(distance_m=1380, net_share=0.44),
    ),
]


def shot_faults(type_: ShotType, flaw: float, rng: random.Random) -> Faults:
    """Bandejas improve from session to session. Low legs and a short backswing improve less."""

    def amount(most: float, improving: float = 1.0) -> float:
        level = flaw * improving + (1 - improving)
        return most * max(0, level + rng.gauss(0, 0.28))

    if type_ in GROUND:
        return Faults(
            straight_legs=amount(0.17, 0.25),
            less_turn=amount(0.6),
            late=amount(0.3, 0.4),
            high_backswing=amount(0.45, 0.5),
        )
    if type_ in VOLLEYS:
        return Faults(straight_legs=amount(0.045, 0.6), bent_arm=amount(20), late=amount(0.14, 0.5))
    return Faults(
        bent_arm=amount(30),
        low_contact=amount(0.75),
        less_turn=amount(0.45),
        stays_back=amount(1.0),
    )


def court_place(type_: ShotType, rng: random.Random) -> tuple[float, float]:
    depth = {FH: (1.2, 3), BH: (1.2, 3), FV: (6.6, 7.8), BV: (6.6, 7.8)}.get(type_, (4.6, 6.2))
    return (rng.uniform(5.8, 8.8), rng.uniform(*depth))


def build_sample(sample: SampleSession, seed: int) -> Analysis:
    rng = random.Random(seed)
    shots, hits, clock = [], [], 6.0
    for type_ in sample.shots:
        place, direction = court_place(type_, rng), rng.uniform(-24, 10)
        shot = SampleShot(type_, place, direction, shot_faults(type_, sample.flaw, rng))
        contact = round(clock * FPS)
        hits.append(Hit(contact, type_, bounce=contact + round(shot.lands_after * FPS)))
        shots.append((clock, shot))
        clock += rng.uniform(5, 9) if sample.kind is SessionKind.TRAINING else rng.uniform(4, 22)
    return build_analysis(
        film(shots, camera()),
        hits,
        PlayerPosition.NEAR_RIGHT,
        Handedness.RIGHT,
        movement=sample.movement,
        checked=set(MeasureKey),  # as if every limit had been checked, to show both lists
    )


@router.post("", status_code=204)
def load_samples(db: Db) -> None:
    """Add the sample sessions, replacing any that are already there."""
    clear_samples(db)
    for seed, sample in enumerate(SESSIONS, start=1):
        session = SessionRow(
            title=sample.title,
            recorded_on=sample.day,
            kind=sample.kind,
            camera_angle="back",
            player_position=PlayerPosition.NEAR_RIGHT,
            handedness=Handedness.RIGHT,
            focus=Focus.EVERYTHING,
            shot_types=[],
            is_sample=True,
        )
        db.add(session)
        db.flush()
        save_analysis(db, session, build_sample(sample, seed))


@router.delete("", status_code=204)
def clear_samples(db: Db) -> None:
    """Remove the sample sessions. Real sessions are never touched."""
    for session in db.scalars(select(SessionRow).where(SessionRow.is_sample)):
        db.delete(session)
    db.commit()
