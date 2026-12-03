"""Command trace of Switch-Arduino_StepperMotor: homing at the lower switch, two positions, back home at the end.

The fake firmware moves the motor at once: R? answers 0 and P? the last target.
"""

import re

from case import Case

_state = {"target": 0}


def _position(command: str) -> str:
    """Set the target with TP=, P= or RP= and echo it."""
    name, value = re.match(r"(TP|RP|P)=(-?\d+)", command).groups()
    _state["target"] = _state["target"] + int(value) if name == "RP" else int(value)
    return str(_state["target"])


def _home(_command: str) -> str:
    _state["target"] = 0
    return "HOME"


CASE = Case(
    port="COM3",
    parameters={"Motor type": "Full 4 wire", "Speed": 800, "Acceleration": 400},
    values=[10, -5],
    answers=[
        (r"^R\?", "0"),
        (r"^T?P\?", lambda _command: str(_state["target"])),
        (r"^(TP|RP|P)=", _position),
        (r"^[SA]=", lambda command: f"{float(command.split('=')[1]):.2f}"),
        (r"^(MT|SC|HS)=", lambda command: command.split("=")[1].strip()),
        (r"^HOME", _home),
        (r"^STOP", "STOP"),
    ],
    default="Arduino stepper motor initialized",
)
