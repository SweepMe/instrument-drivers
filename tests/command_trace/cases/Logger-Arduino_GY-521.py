"""Command trace of Logger-Arduino_GY-521: one reading of acceleration, temperature and rotation."""

from case import Case

CASE = Case(
    port="COM3",
    answers=[(r"Read\?", "-120,340,16200,24.53,-15,8,3")],
    default="Arduino initialized",
)
