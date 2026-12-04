"""Command trace of Logger-Optris_CT over COM, binary protocol at address 1: setup, two readings, laser off at the end.

Requests start with 0xB1 (0xB0 + address); set commands are answered with an echo of their data bytes.
"""

import re

from case import Case


def echo(command: str) -> bytes:
    """Return the data bytes of a set command: everything between the command byte and the checksum."""
    return command[2:-1].encode("latin-1")


CASE = Case(
    port="COM3",
    parameters={
        "Address": "1",
        "Epsilon": 1.0,
        "Transmission": 1.0,
        "Temperature unit": "°C",
        "Averaging mode": "Smart averaging",
        "Averaging time in s": 0.2,
        "Laser on during run": False,
        "Laser on afterwards": False,
    },
    values=[None, None],
    answers=[
        (re.escape("\xb1\x01") + "$", b"\x04\xd3"),
        (re.escape("\xb1\x02") + "$", b"\x04\xe2"),
        (re.escape("\xb1\x03") + "$", b"\x04\xf6"),
        (re.escape("\xb1\x04") + "$", b"\x03\xe8"),
        (re.escape("\xb1\x05") + "$", b"\x03\xe8"),
        (re.escape("\xb1\x06") + "$", b"\x00\x02"),
        (re.escape("\xb1\x25") + "$", b"\x00"),
        (re.escape("\xb1\x1c") + "$", b"\x01"),
        ("^\xb1[\x9c\xa5\x84\x85\x86]", echo),
    ],
)
