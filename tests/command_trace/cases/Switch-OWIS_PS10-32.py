"""Command trace of Switch-OWIS_PS10-32: reference run and two positions, the axis is moving twice before rest."""

from itertools import cycle

from case import Case

_AXIS_STATES = cycle(["T", "T", "R"])


def _axis_status(_command: str) -> str:
    """Answer 'moving' twice, then 'ready', for every wait."""
    return next(_AXIS_STATES)


CASE = Case(
    port="COM3",
    values=[1000, 2000],
    answers=[
        (r"\?ASTAT1$", _axis_status),
        (r"\?MSG$", "00 NO ERROR"),
        (r"\?CNT1$", "1000"),
        (r"\?SLAVEID$", "01"),
        (r"\?VERSION$", "PS10-32 V1.0"),
    ],
)
