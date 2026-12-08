"""Command trace of Signal-Agilent_33600A: pulse width sweep on channel 2, 50 Ohm load, high level and offset."""

from case import Case

CASE = Case(
    port="USB0::0x0957::0x5707::MY12345678::INSTR",
    parameters={
        "SweepMode": "Pulse width in s",
        "Channel": "2",
        "Waveform": "Pulse",
        "PeriodFrequency": "Period in s",
        "PeriodFrequencyValue": 1e-3,
        "AmplitudeHiLevel": "HiLevel in V",
        "AmplitudeHiLevelValue": 2.0,
        "OffsetLoLevel": "Offset in V",
        "OffsetLoLevelValue": 0.5,
        "DutyCyclePulseWidth": "Pulse width in s",
        "DutyCyclePulseWidthValue": 1e-5,
        "DelayPhase": "Delay in s",
        "DelayPhaseValue": 1e-4,
        "Impedance": "50 Ohm",
    },
    values=[2e-5, 5e-5],
    answers=[
        (r"APPL\?", '"PULS +1.000000000000000E+03,+3.000000000000000E+00,+5.000000000000000E-01"'),
        (r"OUTP\?", "0"),
    ],
    idn="Agilent Technologies,33622A,MY12345678,A.02.01",
)
