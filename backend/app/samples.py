"""Sample sessions, so every page can be tried before the real analysis exists.

The shots, target ranges and advice here are made up to exercise the app. They are not coaching.
"""

import datetime as dt
import random
from collections import defaultdict
from dataclasses import dataclass

from fastapi import APIRouter
from sqlalchemy import select

from app.db import Db
from app.history import is_in_range
from app.models import SessionRow
from app.results import save_analysis
from app.sample_motion import ASPECT, Faults, build_shot, court_map
from app.schemas import (
    Analysis,
    Certainty,
    Fix,
    Focus,
    MeasureKey,
    Measurement,
    Movement,
    SessionKind,
    Shot,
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
K = MeasureKey

RANGES: dict[ShotType, dict[MeasureKey, tuple[float, float]]] = {
    FH: {
        K.CONTACT_HEIGHT: (-50, -15),
        K.ELBOW_ANGLE: (130, 165),
        K.KNEE_ANGLE: (105, 135),
        K.SHOULDER_TURN: (55, 90),
        K.CONTACT_IN_FRONT: (30, 65),
        K.SET_BEFORE_CONTACT: (0.3, 0.8),
        K.BALL_HEIGHT: (0.7, 1.2),
        K.BALL_DISTANCE: (0.8, 1.15),
    },
    BH: {
        K.CONTACT_HEIGHT: (-50, -15),
        K.ELBOW_ANGLE: (140, 172),
        K.KNEE_ANGLE: (105, 135),
        K.SHOULDER_TURN: (65, 100),
        K.CONTACT_IN_FRONT: (35, 75),
        K.SET_BEFORE_CONTACT: (0.3, 0.8),
        K.BALL_HEIGHT: (0.7, 1.2),
        K.BALL_DISTANCE: (0.7, 1.05),
    },
    FV: {
        K.CONTACT_HEIGHT: (-15, 25),
        K.ELBOW_ANGLE: (120, 155),
        K.KNEE_ANGLE: (105, 135),
        K.SHOULDER_TURN: (20, 45),
        K.CONTACT_IN_FRONT: (45, 80),
        K.SET_BEFORE_CONTACT: (0.25, 0.8),
        K.BALL_HEIGHT: (1.0, 1.6),
        K.BALL_DISTANCE: (0.75, 1.15),
    },
    BV: {
        K.CONTACT_HEIGHT: (-15, 25),
        K.ELBOW_ANGLE: (130, 165),
        K.KNEE_ANGLE: (105, 135),
        K.SHOULDER_TURN: (30, 60),
        K.CONTACT_IN_FRONT: (50, 95),
        K.SET_BEFORE_CONTACT: (0.25, 0.8),
        K.BALL_HEIGHT: (1.0, 1.6),
        K.BALL_DISTANCE: (0.7, 1.1),
    },
    BANDEJA: {
        K.CONTACT_HEIGHT: (42, 65),
        K.ELBOW_ANGLE: (142, 172),
        K.KNEE_ANGLE: (130, 165),
        K.SHOULDER_TURN: (65, 95),
        K.CONTACT_IN_FRONT: (20, 50),
        K.SET_BEFORE_CONTACT: (0.3, 0.8),
        K.BALL_HEIGHT: (1.75, 2.15),
        K.BALL_DISTANCE: (0.6, 1.0),
    },
    SMASH: {
        K.CONTACT_HEIGHT: (74, 95),
        K.ELBOW_ANGLE: (155, 178),
        K.KNEE_ANGLE: (140, 178),
        K.SHOULDER_TURN: (65, 95),
        K.CONTACT_IN_FRONT: (15, 45),
        K.SET_BEFORE_CONTACT: (0.3, 0.8),
        K.BALL_HEIGHT: (2.1, 2.5),
        K.BALL_DISTANCE: (0.3, 0.75),
    },
}


@dataclass(frozen=True)
class Advice:
    importance: float
    title: str
    why: str
    how: str


OVERHEADS, GROUND, VOLLEYS = (BANDEJA, SMASH), (FH, BH), (FV, BV)

# What to say when a measurement falls below or above its range
ADVICE: dict[tuple[tuple[ShotType, ...], MeasureKey, str], Advice] = {
    (OVERHEADS, K.CONTACT_HEIGHT, "low"): Advice(
        0.95,
        "Meet the ball higher",
        "The ball drops before you hit it, so you lift it instead of hitting through it.",
        "Move back sooner and point your free hand at the ball until you start the swing.",
    ),
    (OVERHEADS, K.ELBOW_ANGLE, "low"): Advice(
        0.8,
        "Extend your arm more at contact",
        "A bent elbow shortens the swing and leaves the shoulder doing the work.",
        "Hit slow overheads and hold the finish, checking that your arm is long at contact.",
    ),
    (OVERHEADS, K.SHOULDER_TURN, "low"): Advice(
        0.75,
        "Turn side-on before you swing",
        "Your chest faces the net too early, so the power comes from the arm alone.",
        "Start the shot by taking your hitting shoulder back, before you raise the racket.",
    ),
    (GROUND, K.KNEE_ANGLE, "high"): Advice(
        0.7,
        "Bend your knees more",
        "Your legs are nearly straight at contact, so you reach down with the racket.",
        "Lower your hips before the bounce and keep your head level through the shot.",
    ),
    (GROUND, K.SHOULDER_TURN, "low"): Advice(
        0.65,
        "Turn your shoulders earlier",
        "With little turn there is not much room to swing, and the hit gets rushed.",
        "Turn as soon as you read the side, then wait for the ball with the racket ready.",
    ),
    (VOLLEYS, K.KNEE_ANGLE, "high"): Advice(
        0.6,
        "Stay lower at the net",
        "You stand tall when you volley, which makes low balls hard to control.",
        "Widen your stance and keep your knees soft between volleys.",
    ),
    (VOLLEYS, K.ELBOW_ANGLE, "low"): Advice(
        0.55,
        "Keep the volley away from your body",
        "Your elbow is tucked in, so the ball gets too close to you.",
        "Step towards the ball and meet it with your arm in front.",
    ),
    (GROUND + VOLLEYS + OVERHEADS, K.SET_BEFORE_CONTACT, "low"): Advice(
        0.85,
        "Set your feet sooner",
        "You are still moving when you hit, which makes the contact less steady.",
        "Take small quick steps early, and stop before the ball reaches you.",
    ),
    (GROUND + VOLLEYS, K.CONTACT_IN_FRONT, "low"): Advice(
        0.6,
        "Hit the ball further in front",
        "The contact looks late, but depth is hard to judge from behind the court.",
        "Film a few shots from the side to check this one.",
    ),
}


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
    """Overheads improve from session to session. Bent knees and early feet improve less."""

    def amount(most: float, improving: float = 1.0) -> float:
        level = flaw * improving + (1 - improving)
        return most * max(0, level + rng.gauss(0, 0.28))

    if type_ in OVERHEADS:
        return Faults(bent_arm=amount(26), low_contact=amount(0.55), less_turn=amount(0.42))
    if type_ in GROUND:
        return Faults(
            straight_legs=amount(0.045, 0.25),
            less_turn=amount(0.4),
            late=amount(0.24, 0.4),
            behind=amount(0.4, 0.2),
        )
    return Faults(straight_legs=amount(0.045, 0.6), bent_arm=amount(20), late=amount(0.14, 0.5))


def court_place(type_: ShotType, rng: random.Random) -> tuple[float, float]:
    depth = {FH: (1.2, 3), BH: (1.2, 3), FV: (6.6, 7.8), BV: (6.6, 7.8)}.get(type_, (4.6, 6.2))
    return (rng.uniform(5.8, 8.8), rng.uniform(*depth))


def build_analysis(sample: SampleSession, seed: int) -> Analysis:
    rng = random.Random(seed)
    shots, clock = [], 6.0
    for number, type_ in enumerate(sample.shots, start=1):
        x, y = court_place(type_, rng)
        direction = rng.uniform(-24, 10)
        built = build_shot(type_, (x, y), direction, shot_faults(type_, sample.flaw, rng))
        measurements = []
        for key in MeasureKey:
            low, high = RANGES[type_].get(key, (None, None))
            # From behind the court, how far in front the contact is stays a guess
            clear = key is not K.CONTACT_IN_FRONT
            measurements.append(
                Measurement(
                    key=key,
                    value=built.values[key],
                    low=low,
                    high=high,
                    certainty=Certainty.SURE if clear else Certainty.NOT_SURE,
                )
            )
        shots.append(
            Shot(
                number=number,
                type=type_,
                contact_time_s=round(clock, 2),
                court_x=round(x, 2),
                court_y=round(y, 2),
                measurements=measurements,
                track=built.track,
            )
        )
        clock += rng.uniform(5, 9) if sample.kind is SessionKind.TRAINING else rng.uniform(4, 22)
    return Analysis(
        frame_aspect=ASPECT,
        court=court_map(),
        movement=sample.movement,
        shots=shots,
        fixes=find_fixes(shots),
    )


def find_fixes(shots: list[Shot]) -> list[Fix]:
    """Problems that repeat, ordered by how much each matters and how often it happens."""
    by_type: dict[ShotType, list[Shot]] = defaultdict(list)
    for shot in shots:
        by_type[shot.type].append(shot)

    scored: list[tuple[float, Fix]] = []
    for (types, key, side), advice in ADVICE.items():
        for type_ in types:
            missed: list[int] = []
            certainty = Certainty.SURE
            for shot in by_type[type_]:
                measurement = next(m for m in shot.measurements if m.key is key)
                below = measurement.low is not None and measurement.value < measurement.low
                if not is_in_range(measurement) and below == (side == "low"):
                    missed.append(shot.number)
                    certainty = measurement.certainty
            if len(missed) < 2:
                continue
            fix = Fix(
                shot_type=type_,
                measure=key,
                title=advice.title,
                why=advice.why,
                how=advice.how,
                certainty=certainty,
                shot_numbers=missed,
            )
            how_often = len(missed) / len(by_type[type_]) * len(missed) ** 0.5
            scored.append((advice.importance * how_often, fix))
    return [fix for _, fix in sorted(scored, key=lambda pair: -pair[0])]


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
            player_position="near_right",
            handedness="right",
            focus=Focus.EVERYTHING,
            shot_types=[],
            is_sample=True,
        )
        db.add(session)
        db.flush()
        save_analysis(db, session, build_analysis(sample, seed))


@router.delete("", status_code=204)
def clear_samples(db: Db) -> None:
    """Remove the sample sessions. Real sessions are never touched."""
    for session in db.scalars(select(SessionRow).where(SessionRow.is_sample)):
        db.delete(session)
    db.commit()
