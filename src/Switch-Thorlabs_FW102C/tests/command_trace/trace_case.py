"""Command trace of Switch-Thorlabs_FW102C: position sweep over two filters with a home position at the end."""

from case import Case

CASE = Case(
    port="COM1",
    parameters={
        "SweepMode": "Position",
        "Filter position": "1",
        "Home position": "1",
    },
    values=[2, 5],
    answers=[
        (r"^pcount\?", "pcount?\r6\r>"),
        (r"^pos\?", "pos?\r3\r>"),
    ],
    default=">",
)
