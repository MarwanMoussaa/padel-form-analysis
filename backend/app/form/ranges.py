"""Good ranges, calculated from measured professional shots.

Usage: python -m app.form.ranges [path/to/shots.csv]

Reads `reference/pro_shots.csv` unless told otherwise, and rewrites `ranges.json`. To learn from
more shots, add rows measured by `measure_shot`, with lengths scaled to a player 1.80 m tall.
"""

import csv
import json
import sys
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np

from app.form.rules import LENGTHS, RULES, Percentile, Rule
from app.schemas import MeasureKey, ShotType

SHOTS = Path(__file__).parents[2] / "reference" / "pro_shots.csv"
RESULT = Path(__file__).with_name("ranges.json")
REFERENCE_HEIGHT = 1.8

DIRECT = ("direct", "side_glass")
LEARN_FROM: dict[ShotType, dict[str, tuple[str, ...]]] = {
    ShotType.FOREHAND: {"shot": ("forehand",), "arrival": DIRECT},
    ShotType.FOREHAND_LOB: {"shot": ("forehand",), "arrival": DIRECT},
    ShotType.FOREHAND_OFF_GLASS: {"shot": ("forehand",), "arrival": ("back_glass",)},
    ShotType.BACKHAND: {"shot": ("backhand",), "arrival": DIRECT},
    ShotType.BACKHAND_LOB: {"shot": ("backhand",), "arrival": DIRECT},
    ShotType.BACKHAND_OFF_GLASS: {"shot": ("backhand",), "arrival": ("back_glass",)},
    ShotType.BANDEJA: {"shot": ("bandeja",)},
}
"""The professional shots behind each good range: the rows of the file with these values. After the
side glass players turn as for a direct shot, and after the back glass much further. A lob looks
like a drive until the hit, so the two share their shots."""

EXCEPTIONS: dict[tuple[ShotType, MeasureKey], dict[str, tuple[str, ...]]] = {
    # The one difference: professionals keep the ball further away in a backhand lob
    (ShotType.BACKHAND_LOB, MeasureKey.BALL_DISTANCE): {"shot": ("backhand",), "flight": ("lob",)},
}


@dataclass(frozen=True)
class Range:
    low: float | None
    high: float | None


def good_range(type_: ShotType, measure: MeasureKey, height: float) -> Range:
    """The good range for a player this many metres tall."""
    found = _stored()[type_][measure]
    size = growth(measure, height)
    low, high = (None if end is None else end * size for end in (found["low"], found["high"]))
    return Range(low, high)


def growth(measure: MeasureKey, height: float) -> float:
    """How much larger a limit is for this player than for one 1.80 m tall."""
    return height / REFERENCE_HEIGHT if measure in LENGTHS else 1


@cache
def _stored() -> dict[str, dict[str, dict[str, float | None]]]:
    return json.loads(RESULT.read_text(encoding="utf-8"))["shots"]


def calculate(rows: list[dict[str, str]]) -> dict[str, dict[str, dict[str, object]]]:
    def learn(type_: ShotType, rule: Rule) -> dict[str, object]:
        wanted = EXCEPTIONS.get((type_, rule.measure), LEARN_FROM[type_])
        mine = [row for row in rows if all(row[key] in wanted[key] for key in wanted)]
        return _summary(rule, mine)

    return {
        type_.value: {rule.measure.value: learn(type_, rule) for rule in rules}
        for type_, rules in RULES.items()
    }


def _summary(rule: Rule, rows: list[dict[str, str]]) -> dict[str, object]:
    values = np.array([float(row[rule.measure]) for row in rows if row[rule.measure]])
    low = _end(rule.low, values)
    high = _end(rule.high, values)
    flagged = np.zeros(len(values), bool)
    if rule.too_low:
        if not rule.too_low.beyond <= low:
            raise ValueError(f"the {rule.measure} limit is inside the good range")
        flagged |= values < rule.too_low.beyond
    if rule.too_high:
        if not rule.too_high.beyond >= high:
            raise ValueError(f"the {rule.measure} limit is inside the good range")
        flagged |= values > rule.too_high.beyond
    inside = (low is None or values >= low) & (high is None or values <= high)
    return {
        "low": low,
        "high": high,
        "professional_shots": len(values),
        "share_in_range": round(float(inside.mean()), 2),
        "share_flagged": round(float(flagged.mean()), 2),
    }


def _end(end: Percentile | float | None, values: np.ndarray) -> float | None:
    if not isinstance(end, Percentile):
        return end
    exact = float(np.percentile(values, end.percent)) + end.correct
    return round(round(exact / end.step) * end.step, 2)


def main(source: Path) -> None:
    with source.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    result = {
        "about": "Calculated by app/form/ranges.py. Do not edit by hand. "
        "Lengths are for a player 1.80 m tall.",
        "source": "PadelTracker100, https://doi.org/10.5281/zenodo.14653706, CC BY 4.0. "
        "Measured from its body and ball labels.",
        "shots": calculate(rows),
    }
    RESULT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else SHOTS)
