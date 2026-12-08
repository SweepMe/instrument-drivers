"""Command trace of Signal-Rohde&Schwarz_RTx: square wave, high impedance, given as period, float values.

The old driver fails on text values, so the values are floats; the lifecycle sends no queries.
"""

from case import Case

CASE = Case(
    port="TCPIP0::rta4004::inst0::INSTR",
    parameters={
        "Waveform": "Square",
        "Impedance": "High-Z",
        "PeriodFrequency": "Period in s",
        "PeriodFrequencyValue": 0.002,
        "AmplitudeHiLevelValue": 1.5,
        "OffsetLoLevelValue": -0.25,
        "DutyCyclePulseWidthValue": 30.0,
    },
    values=[None],
)
