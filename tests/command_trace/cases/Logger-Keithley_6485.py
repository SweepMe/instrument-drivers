"""Command trace of Logger-Keithley_6485: 20 uA range, medium rate, averaging 10, zero check and correction."""

from case import Case

CASE = Case(
    port="GPIB0::14::INSTR",
    parameters={
        "Rate": "Medium",
        "Range": "20 µA",
        "Average": "10",
        "Autozero": False,
        "Perform zero check": True,
        "Use zero correction": True,
    },
    default="+1.234567E-06A,+1.000000E+00,+0.000000E+00",
)
