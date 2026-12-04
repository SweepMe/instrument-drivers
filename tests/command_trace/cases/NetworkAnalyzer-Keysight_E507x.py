"""Command trace of NetworkAnalyzer-Keysight_E507x: three frequency points, ASCII data transfer."""

from case import Case

CASE = Case(
    port="GPIB0::5::INSTR",
    parameters={"FrequencyStepPointsType": "Linear (points)", "FrequencyStepPoints": 3},
    answers=[
        (r"FREQ\w*:DATA\?", "1E6,2E6,3E6"),
        (r"DATA:SDAT\w*\?", "0.1,0.2,0.3,0.4,0.5,0.6"),
    ],
)
