"""Command trace of Logger-Leybold_CombivacCM31 over COM: PM1 reads a pressure, TM1 has no sensor, TM2 is off.

The controller acknowledges each request with ACK, and a second read returns '<gauge>:<state>:<pressure>'.
"""

from case import Case

ACK = chr(6)

LINES = {"PM1": "PM1:0:1.23E-03", "TM1": "TM1:0:NO_SEN", "TM2": "TM2:0:OFF"}
LAST_GAUGE = ["PM1"]


def acknowledge(command: str) -> str:
    """Remember the gauge of the request and acknowledge it."""
    LAST_GAUGE[0] = command.rsplit(maxsplit=1)[-1]
    return ACK


def gauge_line(_command: str) -> str:
    """Return the answer line of the gauge requested last."""
    return LINES[LAST_GAUGE[0]]


CASE = Case(
    port="COM3",
    values=[None, None],
    answers=[
        (r"^MES R (PM1|TM1|TM2)$", acknowledge),
        (r"^$", gauge_line),
    ],
)
