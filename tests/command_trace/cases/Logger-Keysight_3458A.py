"""Command trace of Logger-Keysight_3458A: 4-wire resistance, rear terminals, display off."""

from case import Case

CASE = Case(
    port="GPIB0::22::INSTR",
    parameters={
        "RouteOut": "Rear",
        "Mode": "4W-Resistance",
        "Resolution": "6 Digits",
        "Range": "Auto",
        "NPLC": "Fastest (0.0005)",
        "Auto-Zero": "Off",
        "Display": "Off",
    },
    values=[1, 2],
    default="1.234567E+03",
)
