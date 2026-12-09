"""Command trace of Signal-AimTTi_TGP3122: channel 2, square wave, delay as sweep value over COM, two sweep points.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument that
answers with the patterns below, and compares what the driver sends with trace_baseline.trace in this folder.
"""

from case import Case

CASE = Case(
    port="COM99",
    parameters={
        "SweepMode": "Delay in s",
        "Channel": "2",
        "Waveform": "Square",
        "PeriodFrequency": "Frequency in Hz",
        "PeriodFrequencyValue": 1000,
        "AmplitudeHiLevel": "HiLevel in V",
        "AmplitudeHiLevelValue": 2.5,
        "OffsetLoLevel": "LoLevel in V",
        "OffsetLoLevelValue": -0.5,
        "DelayPhase": "Delay in s",
        "DelayPhaseValue": 0.0001,
    },
    values=[0.00025, 0.0005],
    idn="THURLBY THANDAR, TGP3122, 123456, 1.01-1.00",
)
