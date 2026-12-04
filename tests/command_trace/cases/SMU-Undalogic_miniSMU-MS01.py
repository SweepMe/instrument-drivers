"""Command trace of SMU-Undalogic_miniSMU-MS01: every command is answered, measurements as 'voltage,current'."""

from case import Case

CASE = Case(
    port="COM3",
    values=[1.0, 2.0],
    idn="Undalogic,miniSMU MS01,123456,1.0",
    answers=[(r"MEAS\d:VOLT:CURR\?", "1.0,0.001"), (r"SYST:TEMP\?", "25.0,25.0")],
    default="OK",
)
