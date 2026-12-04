"""Command trace of Logger-HP_3456A: 4-wire resistance in the 10 MOhm range, display off, internal trigger."""

from case import Case

CASE = Case(
    port="GPIB0::22::INSTR",
    parameters={
        "Mode": "4W-Resistance",
        "Resolution": "5 Digits",
        "Range": "10 MOhm",
        "NPLC": "Very Fast (0.01)",
        "Auto-Zero": "Off",
        "Filter": "Off",
        "Trigger Source": "INT",
        "Display": "Off",
    },
    values=[1, 2],
    default="+1.234560E+06",
)
