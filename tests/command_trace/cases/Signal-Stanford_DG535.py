"""Command trace of Signal-Stanford_DG535: delay sweep of B relative to A, NIM inverted, 2 ms period, High-Z."""

from case import Case

CASE = Case(
    port="GPIB0::15::INSTR",
    parameters={
        "Channel": "B -> A",
        "SweepMode": "Delay in s",
        "Waveform": "NIM inverted",
        "PeriodFrequency": "Period in s:",
        "PeriodFrequencyValue": 0.002,
        "DelayPhaseValue": 1e-6,
        "Impedance": "High-Z",
        "Trigger": "Internal",
    },
    values=[3.5e-6, 7e-6],
    # The DG535 queries are commands without their setting value, e.g. 'DT 3' reads the delay of channel B
    answers=[
        (r"^DT \d+$", "1,2.5E-6"),
        (r"^TZ \d+$", "1"),
        (r"^OM \d+$", "3"),
        (r"^OA \d+$", "1.500"),
        (r"^OO \d+$", "0.200"),
        (r"^OP \d+$", "1"),
        (r"^TR \d+$", "1000.0"),
        (r"^TM$", "2"),
        (r"^TS$", "1"),
    ],
)
