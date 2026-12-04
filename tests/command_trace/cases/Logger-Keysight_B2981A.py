"""Command trace of Logger-Keysight_B2981A: fixed 2 nA range with zero correction."""

from case import Case

CASE = Case(
    port="GPIB0::23::INSTR",
    parameters={
        "NPLC": "Medium (1.0)",
        "Range": "2 nA",
        "Zero Correction": True,
    },
    values=[1, 2],
    answers=[
        (r":READ\?", "+1.234000E-10"),
    ],
)
