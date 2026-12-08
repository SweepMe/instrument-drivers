"""Command trace of Signal-Agilent_33220A: frequency sweep of a square wave between a high and a low level."""

from case import Case

CASE = Case(
    port="GPIB0::10::INSTR",
    parameters={
        "SweepMode": "Frequency [Hz]",
        "Waveform": "Square",
        "PeriodFrequency": "Frequency [Hz]",
        "PeriodFrequencyValue": 5000.0,
        "AmplitudeHiLevel": "HiLevel [V]",
        "AmplitudeHiLevelValue": 2.0,
        "OffsetLoLevel": "LoLevel [V]",
        "OffsetLoLevelValue": -1.0,
    },
    values=[1000.0, 2000.0],
    answers=[(r"FREQ\?", "+1.000000000000000E+03")],
    idn="Agilent Technologies,33220A,MY12345678,2.02-2.02-22-2",
)
