"""Command trace of Logger-Arduino_DHTxx: one reading; the Arduino echoes the request, then sends the values."""

from case import Case

CASE = Case(
    port="COM3",
    answers=[(r"Read\?", "Read?")],
    default="45.20,23.10",
)
