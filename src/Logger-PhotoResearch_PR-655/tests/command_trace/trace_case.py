"""Command trace of Logger-PhotoResearch_PR-655: CIE 1931 xy and color temperature.

The driver sends each character of a command as its own write (the meter echoes nothing it does not need), so the
fake port sees only the closing carriage return of each command. The answers therefore follow the fixed order of
the commands: PHOTO, D111, SU1, SE250, SN1, SO2, then per point M0, D1 and D4.
"""

from case import Case

ANSWERS = [
    "0000",  # PHOTO: remote mode
    "0000,PR-655",  # D111: model number
    "0000",  # SU1: units
    "0000",  # SE250: exposure time
    "0000",  # SN1: number of measurements
    "0000",  # SO2: sync mode
    "0000",  # M0: measure
    "0000,0,1.234e+02,0.3127,0.3290",  # D1: luminance, CIE 1931 x and y
    "0000,0,1.234e+02,6504,0.0032",  # D4: luminance, color temperature, color deviation
]
position = [0]


def next_answer(_command: str) -> str:
    """Return the answer to the command that the carriage return just ended."""
    index = position[0]
    position[0] += 1
    return ANSWERS[index] if index < len(ANSWERS) else "0000"


CASE = Case(
    port="COM4",
    parameters={"CIE 1931 xy": True, "Spectrum": False, "Color temperature": True, "Exposure time in ms": "250"},
    answers=[(r"^\r$", next_answer)],
    default="0000",
)
