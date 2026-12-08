"""Command trace of Switch-TOFRA_Filterwheel: filters 2 and 5, then the end position 3; the motor reports its steps."""

import re

from case import Case

MOTOR = {"position": 0}


def motor(command: str) -> str:
    """Answer like the motor controller, which reports the last position it was sent to."""
    if command == "/1&" or command.startswith("/1Z"):  # identification at connect, or home
        MOTOR["position"] = 0
    elif match := re.fullmatch(r"/1A(\d+)R", command):
        MOTOR["position"] = int(match.group(1))
    elif command == "/1?0":
        return f"/0`x{MOTOR['position']}y"
    return "/0`"


CASE = Case(
    port="COM4",
    parameters={"SweepMode": "Filter", "Filter position": "1", "End position": "3"},
    values=[2, 5],
    answers=[(r"^/1", motor)],
)
