"""The form rules for each shot, from most to least important.

A rule compares one measurement with a good range. The numbers come from two places:

- **Calculated.** A `Percentile` is worked out from the measured professional shots, and the result
  is kept in `ranges.json`. Run `python -m app.form.ranges` after adding shots.
- **Estimated.** `Fault.beyond`, where a fix is suggested, is a judgement. It lies outside the good
  range, and `ranges.json` shows the share of professional shots it would flag.

The rules and their order come from written coaching guides. Their sources, and what is still
uncertain, are in `docs/form-rules.md`.
"""

from dataclasses import dataclass

from app.schemas import MeasureKey, ShotType

K = MeasureKey

CHECKED: dict[MeasureKey, float] = {
    K.SHOULDER_TURN: 10,
    K.HIP_HEIGHT: 6.5,
    K.ELBOW_HEIGHT: 9,
}
"""Measurements that can make a fix sure, with how far the tracker may push one towards a false fix
(19 times in 20). Each limit must lie at least that far outside the good range. A fix based on any
other measurement is shown as "not sure". How this was measured is in `docs/form-rules.md`."""


@dataclass(frozen=True)
class Percentile:
    """The point that this percentage of professional shots stay under."""

    percent: int
    step: float
    """Rounded to a multiple of this."""
    correct: float = 0
    """Added first, to allow for a known error in the professional shots."""


@dataclass(frozen=True)
class Fault:
    beyond: float
    title: str
    why: str
    """May use {low} and {high}, the good range for this player."""
    how: str


@dataclass(frozen=True)
class Rule:
    measure: MeasureKey
    low: Percentile | float | None = None
    high: Percentile | float | None = None
    too_low: Fault | None = None
    too_high: Fault | None = None


def low_legs() -> Rule:
    return Rule(
        K.HIP_HEIGHT,
        high=Percentile(90, step=5),
        too_high=Fault(
            92,
            "Get lower with your legs",
            "Your hips stay close to standing height. Most professionals drop theirs to {high}% "
            "of it or lower.",
            "Bend your knees before the ball arrives, instead of reaching down with the racket.",
        ),
    )


def turn(percent: int, beyond: float) -> Rule:
    return Rule(
        K.SHOULDER_TURN,
        low=Percentile(percent, step=5),
        too_low=Fault(
            beyond,
            "Turn your shoulders more",
            "Your chest stays towards the net. Most professionals turn at least {low}° before "
            "they hit, where 90° is side-on.",
            "Turn your shoulders as soon as you see which side the ball is going to.",
        ),
    )


PLANT = Rule(
    K.SET_BEFORE_CONTACT,
    low=Percentile(25, step=0.05),
    too_low=Fault(
        0.02,  # Less than any two frames, so no foot was still
        "Plant a foot before you hit",
        "Both feet are still moving at contact. Most professionals have a foot still for at least "
        "{low} seconds.",
        "Take small quick steps early, then plant a foot and hit.",
    ),
)
ROOM = Rule(
    K.BALL_DISTANCE,
    low=Percentile(25, step=0.05),
    high=Percentile(90, step=0.05),
    too_low=Fault(
        0.2,
        "Give yourself more room",
        "The ball is almost in line with your body. Most professionals meet it {low} to {high} m "
        "to the side of their hips.",
        "Move your feet away from the path of the ball, so your arm can reach out comfortably.",
    ),
)
SHORT_BACKSWING = Rule(
    K.BACKSWING_HEIGHT,
    high=0,
    too_high=Fault(
        5,
        "Keep your backswing short",
        "Your racket hand goes above your shoulder on the way back. Professionals nearly always "
        "keep it lower.",
        "Take the racket back without lifting your hand above your shoulder.",
    ),
)

GROUNDSTROKE = (low_legs(), PLANT, ROOM, SHORT_BACKSWING)
FOREHAND = (turn(25, 40), *GROUNDSTROKE)
BACKHAND = (turn(25, 55), *GROUNDSTROKE)
OFF_GLASS = (turn(25, 70), *GROUNDSTROKE)

BANDEJA = (
    Rule(
        K.SHOULDER_TURN,
        low=Percentile(10, step=5),
        too_low=Fault(
            55,
            "Turn side-on before you hit",
            "Your chest is still partly towards the net. Most professionals turn at least {low}°, "
            "where 90° is side-on.",
            "Turn as soon as you see the lob.",
        ),
    ),
    Rule(
        K.TURN_MOVING_BACK,
        low=Percentile(10, step=5),
        too_low=Fault(
            65,
            "Stay side-on as you move back",
            "Your chest is partly towards the net while you go back. Most professionals stay "
            "turned by {low}° or more, where 90° is side-on.",
            "Go back with side steps, so you are already turned when the ball comes down.",
        ),
    ),
    Rule(
        K.CONTACT_HEIGHT,
        # Heights in the professional shots read about 10 cm too high, judging by the serves
        low=Percentile(10, step=5, correct=-10),
        high=Percentile(90, step=5),
        too_low=Fault(
            20,
            "Meet the ball higher",
            "The ball drops too far before you hit it. Most professionals meet it {low} to {high} "
            "cm above the hitting shoulder.",
            "Get behind the ball sooner, and meet it just above your head.",
        ),
        too_high=Fault(
            90,
            "Let the ball come down a little",
            "You reach up as you would for a smash. Most professionals meet the ball {low} to "
            "{high} cm above the hitting shoulder.",
            "Keep your hand level with your eyes, so the racket meets the ball just above your "
            "head.",
        ),
    ),
    Rule(
        K.ELBOW_ANGLE,
        low=Percentile(10, step=5),
        too_low=Fault(
            135,
            "Hit with a longer arm",
            "Your elbow is bent at contact. Most professionals open it to {low}° or more, where "
            "180° is straight.",
            "Reach out to the side instead of hitting with your elbow tucked in.",
        ),
    ),
    Rule(
        K.BALL_DISTANCE,
        low=Percentile(10, step=0.05),
        high=Percentile(90, step=0.05),
        too_low=Fault(
            0.35,
            "Hit the ball beside you",
            "The ball is almost above your head. Most professionals meet it {low} to {high} m to "
            "the side of their hips.",
            "Move so the ball comes down on your racket side, never over your head.",
        ),
    ),
    Rule(
        K.ELBOW_HEIGHT,
        low=Percentile(10, step=5),
        too_low=Fault(
            -25,
            "Get your elbow up early",
            "Your elbow hangs well below your shoulder before the swing. Professionals bring it "
            "close to shoulder height.",
            "Lift your elbow to shoulder height as you turn, before you start the swing.",
        ),
    ),
    Rule(
        K.FREE_HAND_HEIGHT,
        low=0,
        too_low=Fault(
            -5,
            "Point your free hand at the ball",
            "Your free hand stays below your shoulder. Every professional we measured lifted it "
            "higher.",
            "Point at the ball with your free hand, and keep pointing until you start the swing.",
        ),
    ),
    Rule(
        K.MOVE_FORWARD,
        low=Percentile(25, step=0.05),
        too_low=Fault(
            0,
            "Go back to the net",
            "You stay back after the shot. Most professionals move at least {low} m forward in the "
            "next 1.5 seconds.",
            "Use the end of the swing to step forward, and keep going.",
        ),
    ),
)

RULES: dict[ShotType, tuple[Rule, ...]] = {
    ShotType.FOREHAND: FOREHAND,
    ShotType.FOREHAND_LOB: FOREHAND,
    ShotType.FOREHAND_OFF_GLASS: OFF_GLASS,
    ShotType.BACKHAND: BACKHAND,
    ShotType.BACKHAND_LOB: BACKHAND,
    ShotType.BACKHAND_OFF_GLASS: OFF_GLASS,
    ShotType.BANDEJA: BANDEJA,
}

LENGTHS = {
    K.BALL_DISTANCE,
    K.CONTACT_HEIGHT,
    K.BACKSWING_HEIGHT,
    K.ELBOW_HEIGHT,
    K.FREE_HAND_HEIGHT,
}
"""Measurements that grow with the player, so their ranges do too."""
