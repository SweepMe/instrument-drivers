"""Command trace of Logger-Advantest_R6552: 4-wire resistance on GPIB with slow rate and auto zero."""

from case import Case

CASE = Case(
    port="GPIB0::7::INSTR",
    parameters={
        "Mode": "4-wire resistance",
        "Sampling": "Hold",
        "Rate": "Slow",
        "Auto zero": "On",
        "Input terminal": "Rear",
    },
    default="NR4+1.2345E+03",
)
