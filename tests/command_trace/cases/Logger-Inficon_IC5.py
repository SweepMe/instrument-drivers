"""Command trace of Logger-Inficon_IC5: channel 2 with a thickness reset at the start."""

from case import Case

CASE = Case(
    port="COM1",
    parameters={
        "Reset thickness": True,
        "Channel": "2",
    },
    answers=[
        (r"^H$", "IC/5"),
        (r"^SL 3 \d$", "0.1234"),
        (r"^SL 1 \d$", "1.5"),
    ],
    default="0",
)
