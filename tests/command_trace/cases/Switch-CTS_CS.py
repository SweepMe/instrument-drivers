"""Command trace of Switch-CTS_CS over its own TCP socket: temperature, humidity, compressed air, hold time."""

import sys
from pathlib import Path

from case import Case

ANALOG = {"A0": 25.0, "A1": 59.0, "A2": 28.0, "A3": 26.0, "A4": 24.0, "A5": 61.0, "A6": 58.0, "A7": 12.0, "A8": 10.5}


def _fix_clock(_driver_folder: Path) -> None:
    """Pin the real part of the fake clock, so that the remaining hold time does not depend on how fast the run is."""
    # the tracer runs as a script, so its clock lives in __main__
    sys.modules["__main__"]._real["time"] = lambda: 1_700_000_000.0


CASE = Case(
    port="cts.example",
    parameters={
        "Temperature in °C": "25.5",
        "Humidity in %rF": "60",
        "Compressed air": "On",
        "Reference temperature": "Pt100 movable",
        "Hold time in min": "10",
    },
    values=[1, 2, 3],
    prepare=_fix_clock,
    store=False,
    default="?",
    answers=[
        (r"^T$", "T260412103000"),
        (r"^C$", "CSPS 1.23;ITC 4.56;789"),
        (r"^P$", "P000"),
        (r"^p\d{3}$", "p"),
        (r"^A[0-8]$", lambda command: f"{command} {ANALOG[command]:06.1f}"),
        (r"^Aa$", "a " + " ".join(f"{value:06.1f}" for value in ANALOG.values())),
        (r"^E0$", "E0 025.5 1"),
        (r"^E1$", "E1 060.0 1"),
        (r"^a[01] \S+$", "a"),
        (r"^[ud][01] \S+$", lambda command: command[0]),
        (r"^R[01]$", lambda command: f"{command} 1 1 001.0 001.0 025.0"),
        (r"^U[01]$", lambda command: f"{command} 001.0 001.0"),
        (r"^S$", "S100111100"),
        (r"^O$", "O000000010"),
        (r"^s\d \d$", "s"),
    ],
)
