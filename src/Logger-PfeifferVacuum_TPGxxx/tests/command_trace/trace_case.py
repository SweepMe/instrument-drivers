"""Command trace of Logger-PfeifferVacuum_TPGxxx: channels 1 and 3."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"Use Channel 1": True, "Use Channel 3": True, "Channel 3": "Load lock"},
    answers=[
        (r"^PR\d", "\x06"),
        (r"^\x05$", "0,1.2340E-06"),
    ],
)
