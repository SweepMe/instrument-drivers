"""Command trace of Signal-Keysight_N6705: channel 3, trapezoid by frequency, phase and duty cycle, high level swept."""

from case import Case

CASE = Case(
    port="GPIB0::5::INSTR",
    parameters={
        "Channel": "3",
        "SweepMode": "High level in V",
        "Waveform": "Trapezoid",
        "PeriodFrequency": "Frequency in Hz",
        "PeriodFrequencyValue": "10",
        "AmplitudeHiLevel": "High level in V",
        "AmplitudeHiLevelValue": "2",
        "OffsetLoLevel": "Low level in V",
        "OffsetLoLevelValue": "0.5",
        "DelayPhase": "Phase in deg",
        "DelayPhaseValue": "36",
        "DutyCyclePulseWidth": "Duty cycle in %",
        "DutyCyclePulseWidthValue": "20",
        "RiseTime": "0.001",
        "FallTime": "0.002",
    },
    values=[1.5, 3.0],
    answers=[
        (r"^MEAS:VOLT\?", "+1.500000E+00"),
        (r"^MEAS:CURR\?", "+2.000000E-03"),
    ],
    idn="Agilent Technologies,N6705B,MY00000000,D.01.09",
)
