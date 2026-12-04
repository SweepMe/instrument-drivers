"""Command trace of Logger-Arduino_PulseCount: count and duration between the last two pulses."""

from case import Case

CASE = Case(
    port="COM3",
    answers=[(r"^R$", "25,100000")],
    default="Arduino initialized",
)
