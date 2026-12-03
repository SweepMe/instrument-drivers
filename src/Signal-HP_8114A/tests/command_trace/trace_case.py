"""Command trace of Signal-HP_8114A: frequency sweep of negative pulses with delay and pulse width, high-Z load."""

from case import Case

CASE = Case(
    port="GPIB0::14::INSTR",
    parameters={
        "SweepMode": "Frequency [Hz]",
        "Waveform": "Pulse negative",
        "PeriodFrequency": "Frequency [Hz]",
        "PeriodFrequencyValue": "1000",
        "AmplitudeHiLevel": "HiLevel [V]",
        "AmplitudeHiLevelValue": "2.5",
        "OffsetLoLevel": "LoLevel [V]",
        "OffsetLoLevelValue": "0.5",
        "DelayPhase": "Delay [s]",
        "DelayPhaseValue": "1e-6",
        "DutyCyclePulseWidth": "PulseWidth [s]",
        "DutyCyclePulseWidthValue": "1e-7",
        "Impedance": "High-Z",
    },
    values=[1000.0, 2000.0],
    answers=[
        (r"FREQ\?", "+1.000000E+03"),
    ],
)
