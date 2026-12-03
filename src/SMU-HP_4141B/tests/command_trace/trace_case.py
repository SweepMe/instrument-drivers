"""Command trace of SMU-HP_4141B: CH3 sourcing current in a limited auto range, slow, two points."""

from case import Case

CASE = Case(
    port="GPIB0::17::INSTR",
    parameters={
        "Channel": "CH3",
        "SweepMode": "Current in A",
        "Range": "10 μA limited auto",
        "Speed": "Slow",
        "Compliance": "2",
        "Average": "1",
    },
    values=[1e-6, 2e-6],
    answers=[
        (r"^ID$", "HP4141B"),
        (r"^TI ?\d", "NCI+1.0000E-06"),
        (r"^TV ?\d", "NCV+1.0000E+00"),
    ],
)
