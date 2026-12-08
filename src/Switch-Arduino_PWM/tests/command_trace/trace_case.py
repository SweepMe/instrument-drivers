"""Command trace of Switch-Arduino_PWM: idle 1 V, two voltages, the second above 5 V and limited."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={"Idle voltage in V": "1.0"},
    values=[2.5, 6.0],
    default="Ready",
)
