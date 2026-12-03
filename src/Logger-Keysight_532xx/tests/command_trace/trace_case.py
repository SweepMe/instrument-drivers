"""Command trace of Logger-Keysight_532xx: timed totalize on channel 2."""

from case import Case

CASE = Case(
    port="GPIB0::3::INSTR",
    parameters={
        "Channel": "2",
        "Integration time in s": "0.1",
        "Voltage threshhold in V": "1.5",
    },
    values=[1, 2],
    answers=[
        (r"TOT", "+1.20000000000000E+002"),
    ],
)
