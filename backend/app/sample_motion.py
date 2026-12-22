"""Made-up padel shots for the sample sessions.

Builds a simple right-handed 3D player and a ball for each shot, measures them, and projects both
through a camera behind the back glass. This gives the app data in exactly the shape the real
analysis will produce. It is not a model of good technique.

World axes are metres: x to the right, y towards the net, z up, from the near left corner.
"""

import math
from bisect import bisect_right
from dataclasses import dataclass

from app.schemas import CourtMap, Point, ShotType, Track, TrackFrame

Vec = tuple[float, float, float]

FPS = 30
FRAMES_BEFORE, FRAMES_AFTER = 24, 15
ASPECT = 16 / 9
GRAVITY = 9.81

UPPER_ARM, FOREARM, WRIST_TO_BALL = 0.29, 0.26, 0.36
LEG_BONE, ANKLE_HEIGHT = 0.43, 0.08
TORSO, SHOULDER_HALF, HIP_HALF = 0.5, 0.19, 0.13


def add(a: Vec, b: Vec) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def scale(a: Vec, k: float) -> Vec:
    return (a[0] * k, a[1] * k, a[2] * k)


def dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def length(a: Vec) -> float:
    return math.sqrt(dot(a, a))


def unit(a: Vec) -> Vec:
    return scale(a, 1 / length(a))


# --- Camera ---

CAMERA: Vec = (5.0, -6.2, 4.4)
PITCH = math.radians(17)
FOCAL = 0.5 / math.tan(math.radians(76) / 2)


def project(p: Vec) -> Point:
    """Where a point in the world lands in the frame, as fractions from the top left."""
    d = sub(p, CAMERA)
    depth = d[1] * math.cos(PITCH) - d[2] * math.sin(PITCH)
    up = d[1] * math.sin(PITCH) + d[2] * math.cos(PITCH)
    return (round(0.5 + FOCAL * d[0] / depth, 4), round(0.5 - FOCAL * ASPECT * up / depth, 4))


def court_map() -> CourtMap:
    def line(*points: Vec) -> list[Point]:
        return [project(p) for p in points]

    return CourtMap(
        floor=line((0, 0, 0), (10, 0, 0), (10, 20, 0), (0, 20, 0)),
        lines=[
            line((0, 0, 0), (10, 0, 0), (10, 20, 0), (0, 20, 0), (0, 0, 0)),
            line((0, 3.05, 0), (10, 3.05, 0)),
            line((0, 16.95, 0), (10, 16.95, 0)),
            line((5, 3.05, 0), (5, 16.95, 0)),
        ],
        net=line((0, 10, 0), (10, 10, 0), (10, 10, 0.92), (0, 10, 0.92)),
    )


# --- Poses ---


@dataclass(frozen=True)
class Arm:
    """Direction from shoulder to wrist, and the elbow angle, which sets the reach."""

    x: float
    y: float
    z: float
    elbow: float

    def wrist(self) -> Vec:
        cos = math.cos(math.radians(self.elbow))
        reach = math.sqrt(UPPER_ARM**2 + FOREARM**2 - 2 * UPPER_ARM * FOREARM * cos)
        return scale(unit((self.x, self.y, self.z)), reach)


@dataclass(frozen=True)
class Key:
    t: float
    shoulder_turn: float  # degrees, positive takes the right shoulder back
    hit: Arm
    free: Arm
    hip_turn: float
    hip_height: float = 0.86
    lean: tuple[float, float] = (0.0, 0.08)

    def numbers(self) -> list[float]:
        return [
            self.shoulder_turn,
            self.hip_turn,
            self.hip_height,
            *self.lean,
            *self.hit.wrist(),
            *self.free.wrist(),
        ]


READY_HIT, READY_FREE = Arm(-0.05, 0.75, -0.2, 95), Arm(0.15, 0.75, -0.2, 95)


@dataclass(frozen=True)
class Motion:
    keys: list[Key]
    ball_in: Vec  # velocity just before contact
    ball_speed: float
    ball_lift: float  # upward velocity after contact
    feet: tuple[tuple[float, float], tuple[float, float]]  # right and left, once set
    overhead: bool = False


GROUND_BALL, VOLLEY_BALL, HIGH_BALL = (0.8, -9.0, -1.5), (0.5, -12.0, -1.0), (0.3, -5.0, -6.0)

MOTIONS: dict[ShotType, Motion] = {
    ShotType.FOREHAND: Motion(
        keys=[
            Key(-0.8, 5, READY_HIT, READY_FREE, 0, 0.88),
            Key(-0.42, 68, Arm(0.5, -0.75, -0.2, 128), Arm(0.6, 0.6, -0.2, 140), 45, 0.82),
            Key(-0.14, 52, Arm(0.5, -0.7, -0.6, 145), Arm(0.4, 0.7, -0.2, 130), 32, 0.8),
            Key(0.0, 14, Arm(0.75, 0.5, -0.4, 146), Arm(-0.3, 0.5, -0.1, 95), 6, 0.81),
            Key(0.18, -32, Arm(-0.3, 0.8, 0.25, 125), Arm(-0.5, 0.2, 0.0, 85), -18, 0.84),
            Key(0.5, -48, Arm(-0.75, 0.4, 0.35, 88), Arm(-0.4, 0.4, -0.3, 90), -25, 0.87),
        ],
        ball_in=GROUND_BALL,
        ball_speed=15,
        ball_lift=3.6,
        feet=((0.3, -0.16), (-0.14, 0.26)),
    ),
    ShotType.BACKHAND: Motion(
        keys=[
            Key(-0.8, -5, READY_HIT, READY_FREE, 0, 0.88),
            Key(-0.42, -76, Arm(-0.75, -0.3, -0.1, 108), Arm(-0.3, -0.8, -0.1, 100), -50, 0.82),
            Key(-0.14, -64, Arm(-0.75, 0.05, -0.5, 130), Arm(-0.4, -0.6, -0.3, 110), -40, 0.8),
            Key(0.0, -40, Arm(-0.8, 0.5, -0.4, 156), Arm(-0.5, -0.6, -0.4, 135), -25, 0.81),
            Key(0.2, -8, Arm(0.2, 0.85, 0.3, 162), Arm(-0.6, -0.6, -0.1, 150), -10, 0.84),
            Key(0.5, 6, Arm(0.75, 0.45, 0.3, 150), Arm(-0.6, -0.3, -0.3, 130), 0, 0.87),
        ],
        ball_in=GROUND_BALL,
        ball_speed=14,
        ball_lift=3.8,
        feet=((0.14, 0.26), (-0.3, -0.16)),
    ),
    ShotType.FOREHAND_VOLLEY: Motion(
        keys=[
            Key(-0.8, 0, READY_HIT, READY_FREE, 0, 0.84),
            Key(-0.28, 34, Arm(0.65, 0.2, 0.05, 104), Arm(0.2, 0.8, -0.05, 112), 18, 0.82),
            Key(0.0, 10, Arm(0.6, 0.65, 0.0, 138), Arm(-0.3, 0.6, -0.1, 95), 5, 0.81),
            Key(0.2, -8, Arm(0.3, 0.85, -0.12, 148), Arm(-0.3, 0.6, -0.2, 90), 0, 0.82),
            Key(0.5, 0, READY_HIT, READY_FREE, 0, 0.85),
        ],
        ball_in=VOLLEY_BALL,
        ball_speed=13,
        ball_lift=1.2,
        feet=((0.24, -0.08), (-0.16, 0.24)),
    ),
    ShotType.BACKHAND_VOLLEY: Motion(
        keys=[
            Key(-0.8, 0, READY_HIT, READY_FREE, 0, 0.84),
            Key(-0.28, -46, Arm(-0.65, 0.35, 0.1, 96), Arm(0.0, 0.6, 0.05, 90), -26, 0.82),
            Key(0.0, -30, Arm(-0.55, 0.7, 0.0, 146), Arm(-0.5, -0.3, -0.2, 110), -18, 0.81),
            Key(0.2, -16, Arm(-0.2, 0.9, -0.1, 152), Arm(-0.6, -0.4, -0.2, 125), -10, 0.82),
            Key(0.5, 0, READY_HIT, READY_FREE, 0, 0.85),
        ],
        ball_in=VOLLEY_BALL,
        ball_speed=12,
        ball_lift=1.4,
        feet=((0.16, 0.24), (-0.24, -0.08)),
    ),
    ShotType.BANDEJA: Motion(
        keys=[
            Key(-0.8, 45, READY_HIT, READY_FREE, 30, 0.88),
            Key(-0.45, 82, Arm(0.45, -0.45, 0.35, 74), Arm(0.1, 0.55, 0.8, 165), 60, 0.86),
            Key(-0.15, 66, Arm(0.6, -0.35, 0.6, 108), Arm(-0.1, 0.6, 0.5, 150), 48, 0.86),
            Key(0.0, 26, Arm(0.62, 0.36, 0.48, 156), Arm(-0.2, 0.35, -0.5, 95), 18, 0.87),
            Key(0.2, -24, Arm(-0.3, 0.8, 0.05, 142), Arm(-0.3, 0.3, -0.4, 85), -8, 0.86),
            Key(0.5, -38, Arm(-0.7, 0.45, -0.3, 112), READY_FREE, -15, 0.86),
        ],
        ball_in=HIGH_BALL,
        ball_speed=13,
        ball_lift=0.8,
        feet=((0.2, -0.28), (-0.08, 0.22)),
        overhead=True,
    ),
    ShotType.SMASH: Motion(
        keys=[
            Key(-0.8, 45, READY_HIT, READY_FREE, 30, 0.88),
            Key(-0.45, 80, Arm(0.4, -0.5, 0.4, 72), Arm(0.05, 0.5, 0.9, 168), 60, 0.84),
            Key(-0.15, 58, Arm(0.4, -0.4, 0.75, 100), Arm(-0.1, 0.6, 0.5, 140), 40, 0.88),
            Key(0.0, 12, Arm(0.2, 0.32, 0.92, 168), Arm(-0.1, 0.35, -0.4, 80), 6, 0.92),
            Key(0.2, -34, Arm(-0.35, 0.85, -0.1, 150), Arm(-0.2, 0.3, -0.4, 80), -15, 0.87),
            Key(0.5, -48, Arm(-0.65, 0.35, -0.6, 130), READY_FREE, -22, 0.85),
        ],
        ball_in=HIGH_BALL,
        ball_speed=22,
        ball_lift=-4.0,
        feet=((0.18, -0.26), (-0.1, 0.22)),
        overhead=True,
    ),
}


@dataclass(frozen=True)
class Faults:
    """How far one shot strays from the motion above."""

    bent_arm: float = 0  # degrees less extension at contact
    low_contact: float = 0  # share of the height above the shoulder that is lost
    straight_legs: float = 0  # metres the hips stay too high
    less_turn: float = 0  # share of the shoulder turn that is missing
    late: float = 0  # seconds the feet settle too late
    behind: float = 0  # how much less the arm reaches forward at contact


@dataclass(frozen=True)
class BuiltShot:
    track: Track
    values: dict[str, float]


def smooth(times: list[float], rows: list[list[float]], t: float) -> list[float]:
    """Cubic interpolation that passes through every key pose."""
    t = min(max(t, times[0]), times[-1])
    i = min(bisect_right(times, t), len(times) - 1) - 1
    h = times[i + 1] - times[i]
    s = (t - times[i]) / h

    def slope(k: int, c: int) -> float:
        a, b = max(k - 1, 0), min(k + 1, len(times) - 1)
        return (rows[b][c] - rows[a][c]) / (times[b] - times[a])

    return [
        (2 * s**3 - 3 * s**2 + 1) * rows[i][c]
        + (s**3 - 2 * s**2 + s) * h * slope(i, c)
        + (3 * s**2 - 2 * s**3) * rows[i + 1][c]
        + (s**3 - s**2) * h * slope(i + 1, c)
        for c in range(len(rows[0]))
    ]


def bend(start: Vec, end: Vec, first: float, second: float, towards: Vec) -> tuple[Vec, Vec]:
    """Place the joint between two bones. Returns the joint and the end, pulled in if too far."""
    line = sub(end, start)
    reach = min(length(line), (first + second) * 0.998)
    along = unit(line)
    end = add(start, scale(along, reach))
    x = (first**2 - second**2 + reach**2) / (2 * reach)
    side = sub(towards, scale(along, dot(towards, along)))
    joint = add(add(start, scale(along, x)), scale(unit(side), math.sqrt(first**2 - x**2)))
    return joint, end


def angle(a: Vec, joint: Vec, b: Vec) -> float:
    cos = dot(unit(sub(a, joint)), unit(sub(b, joint)))
    return math.degrees(math.acos(min(max(cos, -1), 1)))


def with_faults(motion: Motion, faults: Faults) -> list[Key]:
    keys = []
    for key in motion.keys:
        hit = key.hit
        if key.t == 0:
            z = hit.z * (1 - faults.low_contact) if motion.overhead else hit.z
            hit = Arm(hit.x, hit.y - faults.behind, z, hit.elbow - faults.bent_arm)
        keys.append(
            Key(
                key.t,
                key.shoulder_turn * (1 - faults.less_turn),
                hit,
                key.free,
                key.hip_turn,
                min(key.hip_height + faults.straight_legs, 0.93),
                key.lean,
            )
        )
    return keys


def build_shot(
    type_: ShotType, court: tuple[float, float], direction: float, faults: Faults
) -> BuiltShot:
    """One shot at a place on the court (metres), hit `direction` degrees right of straight."""
    motion = MOTIONS[type_]
    keys = with_faults(motion, faults)
    times, rows = [key.t for key in keys], [key.numbers() for key in keys]
    set_time = -0.46 + faults.late
    side = 1 if court[0] < 7.5 else -1

    def foot(home: tuple[float, float], t: float, step_from: float, step_to: float) -> Vec:
        """The foot slides in from the run-up, lifting on the way, then stays put."""
        s = min(max((t - step_from) / (step_to - step_from), 0), 1)
        s = s * s * (3 - 2 * s)
        x, y = court[0] + home[0] - side * 0.55 * (1 - s), court[1] + home[1] + 0.3 * (1 - s)
        return (x, y, ANKLE_HEIGHT + 0.14 * math.sin(math.pi * s))

    def body(t: float) -> dict[str, Vec]:
        turn, hips_turn, hip_z, lean_x, lean_y, *arms = smooth(times, rows, t)
        right_foot = foot(motion.feet[0], t, -0.8, set_time - 0.1)
        left_foot = foot(motion.feet[1], t, -0.7, set_time)
        middle = scale(add(right_foot, left_foot), 0.5)
        hips: Vec = (middle[0], middle[1], hip_z)
        chest = add(hips, (lean_x, lean_y, TORSO))

        def across(degrees: float, half: float) -> Vec:
            a = math.radians(degrees)
            return (half * math.cos(a), -half * math.sin(a), 0)

        shoulders, hip_line = across(turn, SHOULDER_HALF), across(hips_turn, HIP_HALF)
        r_shoulder, l_shoulder = add(chest, shoulders), sub(chest, shoulders)
        r_hip, l_hip = add(hips, hip_line), sub(hips, hip_line)
        hit_elbow_side: Vec = (0.6, -0.6, -0.4) if motion.overhead else (0.1, -0.4, -1)
        r_elbow, r_wrist = bend(
            r_shoulder, add(r_shoulder, tuple(arms[:3])), UPPER_ARM, FOREARM, hit_elbow_side
        )
        l_elbow, l_wrist = bend(
            l_shoulder, add(l_shoulder, tuple(arms[3:])), UPPER_ARM, FOREARM, (-0.3, -0.2, -1)
        )
        r_knee, r_ankle = bend(r_hip, right_foot, LEG_BONE, LEG_BONE, (0.35, 1, 0))
        l_knee, l_ankle = bend(l_hip, left_foot, LEG_BONE, LEG_BONE, (-0.35, 1, 0))
        look = across(turn * 0.35, 1)
        ahead: Vec = (-look[1], look[0], 0)
        head = add(chest, (0, 0.04, 0.28))
        return {
            "nose": add(head, scale(ahead, 0.1)),
            "l_eye": add(add(head, scale(ahead, 0.08)), add(scale(look, -0.033), (0, 0, 0.035))),
            "r_eye": add(add(head, scale(ahead, 0.08)), add(scale(look, 0.033), (0, 0, 0.035))),
            "l_ear": add(head, scale(look, -0.075)),
            "r_ear": add(head, scale(look, 0.075)),
            "l_shoulder": l_shoulder,
            "r_shoulder": r_shoulder,
            "l_elbow": l_elbow,
            "r_elbow": r_elbow,
            "l_wrist": l_wrist,
            "r_wrist": r_wrist,
            "l_hip": l_hip,
            "r_hip": r_hip,
            "l_knee": l_knee,
            "r_knee": r_knee,
            "l_ankle": l_ankle,
            "r_ankle": r_ankle,
        }

    now = body(0)
    contact = add(now["r_wrist"], scale(unit(sub(now["r_wrist"], now["r_elbow"])), WRIST_TO_BALL))
    a = math.radians(direction)
    ball_out: Vec = (
        motion.ball_speed * math.sin(a),
        motion.ball_speed * math.cos(a),
        motion.ball_lift,
    )

    def ball(t: float) -> Vec:
        velocity = motion.ball_in if t < 0 else ball_out
        x, y, z = add(contact, scale(velocity, t))
        return (x, y, abs(z - GRAVITY / 2 * t * t))

    frames = []
    for i in range(-FRAMES_BEFORE, FRAMES_AFTER + 1):
        t = i / FPS
        pose = [(*project(joint), 0.9) for joint in body(t).values()]
        bx, by = project(ball(t))
        in_frame = 0 <= bx <= 1 and 0 <= by <= 1
        frames.append(TrackFrame(pose=pose, ball=(bx, by) if in_frame else None))

    hips = scale(add(now["r_hip"], now["l_hip"]), 0.5)
    chest = scale(add(now["r_shoulder"], now["l_shoulder"]), 0.5)
    turns = [abs(smooth(times, rows, i / FPS)[0]) for i in range(-FRAMES_BEFORE, 1)]
    return BuiltShot(
        track=Track(fps=FPS, contact_frame=FRAMES_BEFORE, frames=frames),
        values={
            "contact_height": round((contact[2] - now["r_shoulder"][2]) * 100),
            "elbow_angle": round(angle(now["r_shoulder"], now["r_elbow"], now["r_wrist"])),
            "knee_angle": round(
                min(
                    angle(now["r_hip"], now["r_knee"], now["r_ankle"]),
                    angle(now["l_hip"], now["l_knee"], now["l_ankle"]),
                )
            ),
            "shoulder_turn": round(max(turns)),
            "contact_in_front": round((contact[1] - chest[1]) * 100),
            "set_before_contact": round(-set_time, 2),
            "ball_height": round(contact[2], 2),
            "ball_distance": round(math.hypot(contact[0] - hips[0], contact[1] - hips[1]), 2),
            "ball_direction": round(direction),
        },
    )
