import csv
import json
import math
from dataclasses import replace

import numpy as np
import pytest

from app.form.measure import Body, Movie, Reading, find_body, measure_shot
from app.form.ranges import REFERENCE_HEIGHT, RESULT, SHOTS, calculate, good_range
from app.form.report import Hit, build_analysis, find_fixes, judge
from app.form.rules import CHECKED, RULES
from app.sample_motion import FPS, MOTIONS, Faults, SampleShot, camera, film
from app.schemas import (
    Certainty,
    Handedness,
    MeasureKey,
    PlayerPosition,
    Shot,
    ShotType,
    Track,
    TrackFrame,
)

K = MeasureKey
RIGHT, LEFT = Handedness.RIGHT, Handedness.LEFT
FH, BH, BANDEJA = ShotType.FOREHAND, ShotType.BACKHAND, ShotType.BANDEJA
ME = PlayerPosition.NEAR_RIGHT
CONTACT = 3 * FPS
HEIGHT = 1.745  # how tall the sample player is, going by their proportions
BODY = Body(HEIGHT, 0.32)

GOOD, SQUARE = Faults(), Faults(less_turn=0.7)

# Behind the glass at different places, heights and distances, looking at the middle of the court
CAMERAS = [(5, -6.2, 4.4), (4, -2.5, 2.6), (6.5, -4, 3.5)]
PLACES = {FH: (6.5, 2.8), BH: (3.6, 3.2), BANDEJA: (5.8, 5.4)}

# How far a reading that is called clear may be off
ALLOWED = {
    K.SHOULDER_TURN: 3,
    K.HIP_HEIGHT: 10,
    K.SET_BEFORE_CONTACT: 0.08,
    K.BACKSWING_HEIGHT: 12,
    K.ELBOW_HEIGHT: 12,
    K.FREE_HAND_HEIGHT: 16,
    K.MOVE_FORWARD: 0.12,
    K.CONTACT_HEIGHT: 14,
    K.BALL_HEIGHT: 0.15,
    K.BALL_DISTANCE: 0.22,
    K.BALL_DIRECTION: 3,
}


def look_from(place):
    return camera(place, math.atan2(place[2] - 1, 6 - place[1]))


def filmed(type_, faults=GOOD, place=CAMERAS[0], court=None):
    shot = SampleShot(type_, court or PLACES[type_], -10, faults)
    return shot, film([(CONTACT / FPS, shot)], look_from(place))


def measure(tracks, type_, hand=RIGHT, body=BODY, contact=CONTACT, bounce=None):
    return measure_shot(Movie.of(tracks, ME), body, hand, type_, contact, bounce)


def truth(shot):
    """The same measurements, from the player's real position in space."""
    times = np.arange(-96, 91) / FPS
    joints = np.array([list(shot.body(t).values()) for t in times])
    now, up = 96, joints[..., 2]

    def during(start, end):
        return (times > start - 0.001) & (times < end + 0.001)

    side = -1 if shot.type is BH else 1
    across = joints[:, 6] - joints[:, 5]
    turn = np.degrees(np.arctan2(-side * across[:, 1], across[:, 0]))
    return {
        K.SHOULDER_TURN: turn[during(-1, 0)].max(),
        K.HIP_HEIGHT: up[during(-0.4, 0)][:, [11, 12]].mean(axis=1).min() / 0.517 / HEIGHT * 100,
        K.SET_BEFORE_CONTACT: 0.56 - shot.faults.late,
        K.BACKSWING_HEIGHT: (up[:, 10] - up[:, 6])[during(-1, -1 / 6)].max() * 100,
        K.ELBOW_HEIGHT: (up[:, 8] - up[:, 6])[during(-0.8, -1 / 6)].max() * 100,
        K.FREE_HAND_HEIGHT: (up[:, 9] - up[:, 5])[during(-1, -1 / 8)].max() * 100,
        K.MOVE_FORWARD: joints[-1, 15:17, 1].mean() - joints[now, 15:17, 1].mean(),
        K.CONTACT_HEIGHT: (shot.contact[2] - up[now, 6]) * 100,
        K.BALL_HEIGHT: shot.contact[2],
        K.BALL_DISTANCE: side * (shot.contact[0] - joints[now, 11:13, 0].mean()),
        K.BALL_DIRECTION: shot.direction,
    }


@pytest.mark.parametrize("place", CAMERAS)
@pytest.mark.parametrize("type_", PLACES)
@pytest.mark.parametrize(
    "faults",
    [GOOD, Faults(20, 0.3, 0.1, 0.5, 0.3, 0.6, 0.8), Faults(less_turn=0.2, late=0.1)],
)
def test_clear_readings_are_close_to_the_truth(place, type_, faults):
    shot, tracks = filmed(type_, faults, place)
    found = measure(tracks, type_, bounce=CONTACT + round(shot.lands_after * FPS))
    real = truth(shot)
    clear = {key for key, reading in found.items() if reading.clear}
    assert clear >= {K.MOVE_FORWARD, K.BALL_DIRECTION}
    assert not clear & {K.ELBOW_ANGLE, K.SET_BEFORE_CONTACT}
    for key, reading in found.items():
        if key in clear & real.keys():
            assert reading.value == pytest.approx(real[key], abs=ALLOWED[key]), key


@pytest.mark.parametrize("type_", PLACES)
def test_left_and_right_handers_measure_the_same(type_):
    court = PLACES[type_]
    _, tracks = filmed(type_, court=court)
    expected = measure(tracks, type_, RIGHT)
    # A left-hander on the other side of the court is a mirror image
    player = tracks.players[0]
    swapped = [0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15, *range(17, 23)]
    player.keypoints = player.keypoints[:, swapped]
    player.keypoints[..., 0] = 1 - player.keypoints[..., 0]
    tracks.ball[:, 0] = 1 - tracks.ball[:, 0]
    found = measure(tracks, type_, LEFT)
    assert found.keys() == expected.keys()
    for key, reading in found.items():
        assert reading.value == pytest.approx(expected[key].value, abs=1e-6), key
        assert reading.clear == expected[key].clear, key


def test_how_clear_a_turn_is_does_not_depend_on_the_turn():
    """Otherwise the history would count the good ones and skip the bad ones."""
    for x in (2, 5, 8):
        for type_ in (FH, BH):
            good, bad = (
                measure(filmed(type_, faults, CAMERAS[1], (x, 2.5))[1], type_)[K.SHOULDER_TURN]
                for faults in (GOOD, SQUARE)
            )
            assert good.clear == bad.clear
            assert not bad.clear or bad.value < 45 < good.value


def test_uneven_frame_times_do_not_matter():
    """Phones vary their frame rate, so some frames are missing here."""
    _, tracks = filmed(BANDEJA)
    expected = measure(tracks, BANDEJA)
    kept = np.random.default_rng(1).random(len(tracks.times)) > 0.15
    kept[CONTACT] = True
    player = tracks.players[0]
    fewer = replace(
        tracks,
        times=tracks.times[kept],
        players=[
            replace(
                player,
                keypoints=player.keypoints[kept],
                boxes=player.boxes[kept],
                floor=player.floor[kept],
            )
        ],
        ball=tracks.ball[kept],
        ball_filled=tracks.ball_filled[kept],
    )
    found = measure(fewer, BANDEJA, contact=int(kept[:CONTACT].sum()))
    for key in (K.SHOULDER_TURN, K.TURN_MOVING_BACK, K.FREE_HAND_HEIGHT, K.HIP_HEIGHT):
        assert found[key].value == pytest.approx(expected[key].value, abs=2), key
    for key in (K.SET_BEFORE_CONTACT, K.MOVE_FORWARD):
        assert found[key].value == pytest.approx(expected[key].value, abs=0.06), key


def test_slow_video_cannot_settle_the_moment_of_contact():
    _, tracks = filmed(BANDEJA)
    half = replace(
        tracks,
        fps=FPS / 2,
        times=tracks.times[::2],
        players=[
            replace(p, keypoints=p.keypoints[::2], boxes=p.boxes[::2], floor=p.floor[::2])
            for p in tracks.players
        ],
        ball=tracks.ball[::2],
        ball_filled=tracks.ball_filled[::2],
    )
    found = measure(half, BANDEJA, contact=CONTACT // 2)
    assert not found[K.CONTACT_HEIGHT].clear
    assert found[K.SHOULDER_TURN].clear


def test_what_was_not_seen_is_unsure_or_left_out():
    _, tracks = filmed(BANDEJA)
    pose = tracks.players[0].keypoints
    pose[:, 10, 2] = 0.4  # racket wrist, half hidden
    pose[:, 9] = np.nan  # free wrist, never found
    tracks.ball_filled[CONTACT] = True
    found = measure(tracks, BANDEJA)
    assert not found[K.BACKSWING_HEIGHT].clear
    assert K.FREE_HAND_HEIGHT not in found
    assert not found[K.BALL_DISTANCE].clear and not found[K.CONTACT_HEIGHT].clear
    assert found[K.SHOULDER_TURN].clear

    tracks.ball[:] = np.nan
    without_ball = measure(tracks, BANDEJA)
    assert not {K.BALL_DISTANCE, K.BALL_HEIGHT, K.CONTACT_HEIGHT} & without_ball.keys()
    assert K.SHOULDER_TURN in without_ball


BALL_AT_CONTACT = {K.BALL_DISTANCE, K.BALL_HEIGHT, K.CONTACT_HEIGHT}


@pytest.mark.parametrize("place", CAMERAS)
def test_a_ball_hidden_in_a_backhand_is_not_clear(place):
    """The tracker may then mark the head or the belt, and looks just as certain."""
    shot, tracks = filmed(BH, place=place)
    bounce = CONTACT + round(shot.lands_after * FPS)
    pose = tracks.players[0].keypoints[CONTACT]
    for mark in (tracks.ball[CONTACT, :2].copy(), pose[:5, :2].mean(0), pose[11:13, :2].mean(0)):
        tracks.ball[CONTACT, :2] = mark
        found = measure(tracks, BH, bounce=bounce)
        assert not any(found[key].clear for key in BALL_AT_CONTACT & found.keys())
        # Over the whole flight, half a metre at the start hardly matters
        assert found[K.BALL_DIRECTION].clear
        assert found[K.BALL_DIRECTION].value == pytest.approx(shot.direction, abs=4)


def test_a_ball_out_of_reach_is_unsure_or_left_out():
    shot, tracks = filmed(BANDEJA)
    bounce = CONTACT + round(shot.lands_after * FPS)
    ball = tracks.ball[CONTACT].copy()
    assert all(measure(tracks, BANDEJA)[key].clear for key in BALL_AT_CONTACT)
    metre = 1 / 2 * np.ptp(tracks.players[0].keypoints[CONTACT, :17, 1])  # about, in the picture

    tracks.ball[CONTACT, 1] = ball[1] - 0.6 * metre
    doubtful = measure(tracks, BANDEJA, bounce=bounce)
    assert not any(doubtful[key].clear for key in BALL_AT_CONTACT | {K.BALL_DIRECTION})

    tracks.ball[CONTACT, 1] = ball[1] - 2 * metre
    far = measure(tracks, BANDEJA, bounce=bounce)
    assert not (BALL_AT_CONTACT | {K.BALL_DIRECTION}) & far.keys()
    assert K.SHOULDER_TURN in far


def test_a_ball_at_the_free_hand_makes_the_arms_and_the_ball_unsure():
    """Either the tracker mixed up the arms, or the ball has not reached the racket yet."""
    _, tracks = filmed(BANDEJA)
    arms = {K.ELBOW_HEIGHT, K.BACKSWING_HEIGHT, K.FREE_HAND_HEIGHT}
    before = measure(tracks, BANDEJA)
    assert all(before[key].clear for key in arms)

    pose = tracks.players[0].keypoints
    moment = slice(CONTACT - 3, CONTACT + 4)
    pose[moment, 7:11] = pose[moment][:, [8, 7, 10, 9]]
    found = measure(tracks, BANDEJA)
    assert not any(found[key].clear for key in arms | BALL_AT_CONTACT)
    for key in BALL_AT_CONTACT:
        assert found[key].value == before[key].value, key
    for key in before.keys() - arms - BALL_AT_CONTACT - {K.ELBOW_ANGLE}:
        assert found[key] == before[key], key


def test_a_shot_at_the_start_of_the_video_is_not_clear():
    _, tracks = filmed(BANDEJA)
    tracks.players[0].keypoints[: CONTACT - FPS // 3] = np.nan
    assert not measure(tracks, BANDEJA)[K.SHOULDER_TURN].clear


def test_a_ball_on_the_wrong_side_is_not_called_too_close():
    _, tracks = filmed(FH)
    assert measure(tracks, FH)[K.BALL_DISTANCE].value > 0.5
    assert K.BALL_DISTANCE not in measure(tracks, BH)


def test_far_players_get_no_form_measurements():
    _, tracks = filmed(BANDEJA, court=(5, 14))
    assert measure(tracks, BANDEJA) == {}
    (shot,) = build_analysis(tracks, [Hit(CONTACT, BANDEJA)], ME, RIGHT).shots
    assert shot.measurements == [] and shot.court_y > 13


def test_the_players_size_is_learned_from_the_video():
    shots = [
        (3 + 4 * i, SampleShot(type_, (5, 3), 0, GOOD)) for i, type_ in enumerate([*MOTIONS] * 2)
    ]
    movie = Movie.of(film(shots, look_from(CAMERAS[0])), ME)
    seen = find_body(movie, None)
    assert seen.height == pytest.approx(HEIGHT, abs=0.03) and seen.scale == 1
    assert seen.shoulder_width == pytest.approx(0.32, abs=0.02)
    assert find_body(movie, 1.8).scale == pytest.approx(1.8 / seen.height)
    # Someone 1.80 m tall who looks 1.40 m means the court was found wrong
    assert not find_body(movie, 1.8 * 1.25).fits


# --- Ranges and fixes ---


def test_ranges_are_up_to_date():
    """Fails when the shots or the rules changed without running `python -m app.form.ranges`."""
    with SHOTS.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    stored = json.loads(RESULT.read_text(encoding="utf-8"))["shots"]
    assert json.loads(json.dumps(calculate(rows))) == stored


def test_good_ranges_leave_out_volleys_and_unclear_shots():
    with SHOTS.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    kept = [row for row in rows if row["shot"] == BANDEJA or row["arrival"] not in ("", "volley")]
    assert len(kept) < len(rows)
    assert calculate(kept) == calculate(rows)


def test_shots_off_the_back_glass_have_their_own_turn():
    def turn(type_):
        return good_range(type_, K.SHOULDER_TURN, HEIGHT).low

    for direct, lob, off_glass in (
        (FH, ShotType.FOREHAND_LOB, ShotType.FOREHAND_OFF_GLASS),
        (BH, ShotType.BACKHAND_LOB, ShotType.BACKHAND_OFF_GLASS),
    ):
        assert turn(lob) == turn(direct) < 90 < turn(off_glass)
        # Side-on is plenty for a direct shot, and still short of the range after the glass
        readings = {K.SHOULDER_TURN: Reading(85, True)}
        assert [m.value >= m.low for m in judge(direct, readings, HEIGHT)] == [True]
        assert [m.value >= m.low for m in judge(off_glass, readings, HEIGHT)] == [False]


def test_limits_rarely_flag_professionals():
    with SHOTS.open(newline="", encoding="utf-8") as file:
        shots = calculate(list(csv.DictReader(file)))
    for type_, measures in shots.items():
        for key, found in measures.items():
            assert found["share_flagged"] <= 0.15, (type_, key)


def test_ranges_grow_with_the_player():
    small, tall = (
        good_range(BANDEJA, K.CONTACT_HEIGHT, 1.6),
        good_range(BANDEJA, K.CONTACT_HEIGHT, 2.0),
    )
    assert tall.low / small.low == pytest.approx(2.0 / 1.6)
    assert good_range(BANDEJA, K.SHOULDER_TURN, 1.6) == good_range(BANDEJA, K.SHOULDER_TURN, 2.0)


def analyse(faults, types, **options):
    shots = [
        (3 + 4 * i, SampleShot(type_, PLACES[type_], -10, fault))
        for i, (type_, fault) in enumerate(zip(types, faults, strict=True))
    ]
    hits = [Hit(round(time * FPS), shot.type) for time, shot in shots]
    tracks = film(shots, look_from(CAMERAS[0]))
    return build_analysis(tracks, options.pop("hits", hits), ME, RIGHT, **options)


def test_good_shots_need_no_fix():
    types = [FH, BH, BANDEJA] * 2
    assert analyse([GOOD] * 6, types).fixes == []


def test_a_fault_must_repeat():
    def turns(bad, good):
        fixes = analyse([SQUARE] * bad + [GOOD] * good, [FH] * (bad + good)).fixes
        return [fix.shot_numbers for fix in fixes if fix.measure is K.SHOULDER_TURN]

    assert turns(1, 3) == []
    assert turns(2, 3) == [[1, 2]]
    assert turns(2, 5) == []  # as often as in a professional's shots
    assert turns(1, 0) == [[1]]  # the only shot of its type


def test_fixes_are_unsure_until_their_limit_was_checked():
    (fix,) = analyse([SQUARE] * 3, [FH] * 3).fixes
    assert fix.certainty is Certainty.SURE
    (fix,) = analyse([SQUARE] * 3, [FH] * 3, checked=()).fixes
    assert fix.certainty is Certainty.NOT_SURE
    unsure = [Hit(round((3 + 4 * i) * FPS), FH, Certainty.NOT_SURE) for i in range(3)]
    (fix,) = analyse([SQUARE] * 3, [FH] * 3, hits=unsure).fixes
    assert fix.certainty is Certainty.NOT_SURE


@pytest.mark.parametrize("type_", RULES)
def test_a_sure_fix_is_rarely_wrong(type_):
    for rule in RULES[type_]:
        if rule.measure not in CHECKED:
            continue
        good, error = good_range(type_, rule.measure, REFERENCE_HEIGHT), CHECKED[rule.measure]
        assert rule.too_low is None or good.low - rule.too_low.beyond >= error, rule.measure
        assert rule.too_high is None or rule.too_high.beyond - good.high >= error, rule.measure
        # The chance that a professional gets it, from two misses or more in five shots
        miss = json.loads(RESULT.read_text())["shots"][type_][rule.measure]["share_flagged"]
        assert 1 - (1 - miss) ** 5 - 5 * miss * (1 - miss) ** 4 < 0.05, rule.measure


def test_a_doubtful_wrist_is_not_clear():
    _, tracks = filmed(FH)
    assert measure(tracks, FH)[K.BACKSWING_HEIGHT].clear
    tracks.players[0].keypoints[:, 5:11, 2] = 0.8
    found = measure(tracks, FH)
    assert not found[K.BACKSWING_HEIGHT].clear
    assert found[K.ELBOW_HEIGHT].clear and found[K.SHOULDER_TURN].clear


def test_fixes_run_from_most_to_least_important():
    both = Faults(less_turn=0.7, high_backswing=1.2)
    fixes = analyse([both] * 3, [FH] * 3).fixes
    assert [fix.measure for fix in fixes] == [K.SHOULDER_TURN, K.BACKSWING_HEIGHT]
    # Less important, but it happens far more often
    late = Faults(high_backswing=1.2)
    fixes = analyse([both] * 2 + [late] * 4, [FH] * 6).fixes
    assert [fix.measure for fix in fixes] == [K.BACKSWING_HEIGHT, K.SHOULDER_TURN]


@pytest.mark.parametrize("type_", RULES)
def test_advice_names_the_players_own_range(type_):
    """Reads every tip, by missing every limit."""
    track = Track(fps=60, contact_frame=0, frames=[TrackFrame(pose=None, ball=None)])
    expected = sum(bool(rule.too_low) + bool(rule.too_high) for rule in RULES[type_])
    fixes = []
    for sign in (-1, 1):
        readings = {rule.measure: Reading(sign * 1000, True) for rule in RULES[type_]}
        shots = [
            Shot(
                number=n,
                type=type_,
                contact_time_s=n,
                court_x=5,
                court_y=3,
                measurements=judge(type_, readings, 1.62),
                track=track,
            )
            for n in (1, 2)
        ]
        fixes += find_fixes(shots, 1.62)
    assert len(fixes) == expected
    for fix in fixes:
        assert not set("{}") & set(fix.why) and "  " not in fix.why
    if type_ is BANDEJA:
        assert any("32 to 68 cm" in fix.why for fix in fixes)


def test_no_report_without_a_court_or_the_player():
    _, tracks = filmed(FH)
    with pytest.raises(ValueError, match="not found"):
        build_analysis(replace(tracks, camera=None), [], ME, RIGHT)
    with pytest.raises(ValueError, match="not found"):
        build_analysis(tracks, [], PlayerPosition.FAR_LEFT, RIGHT)


def test_shots_without_rules_are_only_measured():
    shot = SampleShot(ShotType.FOREHAND_VOLLEY, (6, 7), 0, GOOD)
    tracks = film([(3, shot)], look_from(CAMERAS[0]))
    analysis = build_analysis(tracks, [Hit(CONTACT, shot.type)], ME, RIGHT, height_m=1.7)
    (found,) = analysis.shots
    assert found.measurements and all(m.low is None and m.high is None for m in found.measurements)
    assert analysis.fixes == []
