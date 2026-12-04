"""Command trace of Signal-Siglent_SDGseries: square wave on CH2 with period, high level and delay; duty sweep."""

from case import Case

CASE = Case(
    port="USB0::0xF4EC::0x1102::SDG2XCA1234567::INSTR",
    parameters={
        "Channel": "CH2",
        "SweepMode": "Duty cycle in %",
        "Waveform": "Square",
        "PeriodFrequency": "Period in s",
        "PeriodFrequencyValue": "0.001",
        "AmplitudeHiLevel": "High level in V",
        "AmplitudeHiLevelValue": "2",
        "OffsetLoLevel": "Offset in V",
        "OffsetLoLevelValue": "0.5",
        "DelayPhase": "Delay in s",
        "DelayPhaseValue": "0.0001",
        "DutyCyclePulseWidthValue": "30",
        "Impedance": "50 Ohm",
    },
    values=[20.0, 40.0],
    idn="Siglent Technologies,SDG2042X,SDG2XCA1234567,2.01.01.35R3",
)
