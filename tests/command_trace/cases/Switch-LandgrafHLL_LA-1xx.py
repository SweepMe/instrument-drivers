"""Command trace of Switch-LandgrafHLL_LA-1xx: withdraw at 12.5 ml/min, microliters, 14.5 mm syringe, address 5.

The pump answers every Basic mode command with an STX/ETX frame of address, status S (stopped) and the answer. The
driver reads the frame with read(1) until ETX; the fake port returns the whole frame at once, which ends that loop.
"""

from case import Case

STX = "\x02"
ETX = "\x03"

ANSWERS = {
    "VER": "NE1000V3.928",
    "*ADR": "ADR:05",
    "PHN": "01",
    "FUN": "RAT",
    "DIA": "14.50",
    "RAT": "12.50MM",
    "VOL": "3.250UL",
    "DIR": "WDR",
    "DIS": "I1.250W0.500UL",
}
"""Answers of the simulated pump by command; any other command is acknowledged with an empty answer."""


def pump(command: str) -> str:
    """Return the Basic mode reply frame of the command, e.g. '05VER' -> STX + '05SNE1000V3.928' + ETX."""
    body = command.strip()
    if body.startswith("*"):
        address = "05"
    else:
        address, body = body[:2], body[2:]
    return f"{STX}{address}S{ANSWERS.get(body, '')}{ETX}"


CASE = Case(
    port="COM3",
    parameters={
        "Address": 5,
        "Diameter in mm": 14.5,
        "Rate unit": "ml / min",
        "Rate": "-12.5",
        "Volume unit": "\u00b5l",
        "Volume": "3.25",
    },
    values=[0.5],
    answers=[(r".", pump)],
)
