"""Command trace of SMU-Undalogic_uSMU: CH1:MEA:VOL sets the voltage and answers 'voltage,current'."""

from case import Case

CASE = Case(
    port="COM3",
    values=[1.0, 2.0],
    idn="uSMU v1.0",
    answers=[(r"CH1:MEA:VOL", "1.0,0.001")],
    default="OK",
)
