"""Command trace of Switch-Arduino_StepMotor: angle mode, 60 rpm, 200 steps per round, two angles."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"SweepMode": "Angle in deg", "Speed in RPMs": "60", "Steps per round": "200"},
    values=[90.0, 180.0],
    default="reached",
)
