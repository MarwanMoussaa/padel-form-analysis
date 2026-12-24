"""The shapes the API speaks, including the result the analysis engine must produce."""

import datetime as dt
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class ShotType(StrEnum):
    SERVE = "serve"
    FOREHAND = "forehand"
    BACKHAND = "backhand"
    FOREHAND_LOB = "forehand_lob"
    BACKHAND_LOB = "backhand_lob"
    CHIQUITA = "chiquita"
    FOREHAND_OFF_GLASS = "forehand_off_glass"
    BACKHAND_OFF_GLASS = "backhand_off_glass"
    BAJADA = "bajada"
    CONTRAPARED = "contrapared"
    FOREHAND_VOLLEY = "forehand_volley"
    BACKHAND_VOLLEY = "backhand_volley"
    DROP_SHOT = "drop_shot"
    BANDEJA = "bandeja"
    VIBORA = "vibora"
    SMASH = "smash"


class SessionKind(StrEnum):
    TRAINING = "training"
    MATCH = "match"


class CameraAngle(StrEnum):
    BACK = "back"
    FRONT = "front"
    SIDE = "side"


class PlayerPosition(StrEnum):
    """Where the player is when the video starts, as the camera sees it."""

    NEAR_LEFT = "near_left"
    NEAR_RIGHT = "near_right"
    FAR_LEFT = "far_left"
    FAR_RIGHT = "far_right"


class Handedness(StrEnum):
    RIGHT = "right"
    LEFT = "left"


class Focus(StrEnum):
    EVERYTHING = "everything"
    SHOTS = "shots"
    MOVEMENT = "movement"


class Status(StrEnum):
    AWAITING_VIDEO = "awaiting_video"
    QUEUED = "queued"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class Certainty(StrEnum):
    """Whether the camera saw enough to be sure."""

    SURE = "sure"
    NOT_SURE = "not_sure"


class MeasureKey(StrEnum):
    # Body, all at contact unless the name says otherwise
    CONTACT_HEIGHT = "contact_height"  # cm above the hitting shoulder, negative is below
    ELBOW_ANGLE = "elbow_angle"  # degrees, 180 is a straight arm
    KNEE_ANGLE = "knee_angle"  # degrees at the more bent knee, from the side
    SHOULDER_TURN = "shoulder_turn"  # most degrees turned from the net before contact, 90 side-on
    TURN_MOVING_BACK = "turn_moving_back"  # average degrees turned while moving back
    HIP_HEIGHT = "hip_height"  # lowest just before contact, as % of standing hip height
    SET_BEFORE_CONTACT = "set_before_contact"  # seconds that at least one foot has been still
    BACKSWING_HEIGHT = "backswing_height"  # cm the racket hand gets above the shoulder
    ELBOW_HEIGHT = "elbow_height"  # cm the hitting elbow gets above the shoulder before the swing
    FREE_HAND_HEIGHT = "free_hand_height"  # cm the free hand gets above the shoulder beforehand
    MOVE_FORWARD = "move_forward"  # metres towards the net in the 1.5 s after contact
    CONTACT_IN_FRONT = "contact_in_front"  # cm the ball is in front of the chest, from the side
    # Ball
    BALL_HEIGHT = "ball_height"  # metres above the ground
    BALL_DISTANCE = "ball_distance"  # metres from the hips to the ball, to the side
    BALL_DIRECTION = "ball_direction"  # degrees off straight ahead, positive is to the right


# --- What the analysis engine produces ---

Point = tuple[float, float]
"""x and y as fractions of the frame, from the top left."""

Keypoint = tuple[float, float, float]
"""x, y and confidence from 0 to 1."""


class Measurement(BaseModel):
    key: MeasureKey
    value: float
    # The good range. Missing where there is no right answer, such as ball direction.
    low: float | None = None
    high: float | None = None
    certainty: Certainty = Certainty.SURE


class TrackFrame(BaseModel):
    # 17 COCO keypoints, or null when the player was not found in this frame
    pose: Annotated[list[Keypoint], Field(min_length=17, max_length=17)] | None
    ball: Point | None


class Track(BaseModel):
    """Body and ball around one shot. Frame `contact_frame` is the moment of contact."""

    fps: float = Field(gt=0)
    contact_frame: int = Field(ge=0)
    frames: list[TrackFrame] = Field(min_length=1)

    @model_validator(mode="after")
    def contact_is_inside(self) -> Self:
        if self.contact_frame >= len(self.frames):
            raise ValueError("contact_frame is past the last frame")
        return self


class ShotSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: int = Field(ge=1, description="Position in the session, from 1")
    type: ShotType
    type_certainty: Certainty = Certainty.SURE
    contact_time_s: float = Field(ge=0)
    court_x: float = Field(description="Metres from the left wall, 0 to 10")
    court_y: float = Field(description="Metres from the near back wall, 0 to 20")
    measurements: list[Measurement]


class Shot(ShotSummary):
    track: Track


class Fix(BaseModel):
    """One thing to correct, repeated across shots of one type."""

    model_config = ConfigDict(from_attributes=True)

    shot_type: ShotType
    measure: MeasureKey
    title: str
    why: str
    how: str
    certainty: Certainty
    shot_numbers: list[int] = Field(min_length=1)


class Movement(BaseModel):
    distance_m: float
    net_share: float = Field(ge=0, le=1, description="Share of the time spent at the net")


class CourtMap(BaseModel):
    """The court as found in the frame."""

    floor: list[Point] = Field(min_length=4, max_length=4)
    lines: list[list[Point]]
    net: list[Point] = Field(min_length=4, max_length=4)


class Analysis(BaseModel):
    """Everything the engine hands over for one video. Fixes run from most to least important."""

    frame_aspect: float = Field(gt=0, description="Frame width divided by height")
    court: CourtMap | None
    movement: Movement | None
    shots: list[Shot]
    fixes: list[Fix]

    @model_validator(mode="after")
    def fixes_point_at_shots(self) -> Self:
        numbers = {shot.number for shot in self.shots}
        if len(numbers) != len(self.shots):
            raise ValueError("two shots have the same number")
        if any(not numbers.issuperset(fix.shot_numbers) for fix in self.fixes):
            raise ValueError("a fix points at a shot that does not exist")
        return self


# --- What the apps send and receive ---


class SessionCreate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    recorded_on: dt.date
    kind: SessionKind
    camera_angle: CameraAngle = CameraAngle.BACK
    player_position: PlayerPosition
    handedness: Handedness
    height_cm: int | None = Field(default=None, ge=100, le=230)
    focus: Focus = Focus.EVERYTHING
    shot_types: list[ShotType] = []

    @model_validator(mode="after")
    def shot_types_match_focus(self) -> Self:
        if self.focus is Focus.SHOTS and not self.shot_types:
            raise ValueError("choose at least one shot to analyse")
        if self.focus is not Focus.SHOTS and self.shot_types:
            raise ValueError("shot_types only applies when focus is shots")
        return self


class Video(BaseModel):
    name: str
    size_bytes: int
    # Null when ffprobe is not installed
    width: int | None
    height: int | None
    fps: float | None
    duration_s: float | None


class SessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    recorded_on: dt.date
    kind: SessionKind
    camera_angle: CameraAngle
    player_position: PlayerPosition
    handedness: Handedness
    height_cm: int | None
    focus: Focus
    shot_types: list[ShotType]
    status: Status
    is_sample: bool
    video: Video | None
    shot_count: int
    fix_count: int


class SessionDetail(SessionSummary):
    frame_aspect: float | None
    court: CourtMap | None
    movement: Movement | None
    shots: list[ShotSummary]
    fixes: list[Fix]


class HistorySession(BaseModel):
    id: str
    title: str
    recorded_on: dt.date
    shots: int = Field(description="Shots of the chosen type")


class HistoryPoint(BaseModel):
    session_id: str
    recorded_on: dt.date
    average: float
    low: float | None
    high: float | None
    shots: int = Field(description="Shots with a clear measurement")
    in_range: int | None = Field(description="How many were in the good range, if there is one")


class MeasureHistory(BaseModel):
    key: MeasureKey
    points: list[HistoryPoint]


class ShotTypeCount(BaseModel):
    type: ShotType
    sessions: int
    shots: int


class History(BaseModel):
    is_sample: bool
    shot_types: list[ShotTypeCount]
    shot_type: ShotType | None
    sessions: list[HistorySession] = Field(description="Those with the chosen type, oldest first")
    measures: list[MeasureHistory]
