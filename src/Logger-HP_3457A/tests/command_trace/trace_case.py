"""Command trace of Logger-HP_3457A: DC voltage with the 7th digit at 10 NPLC, rear terminals, display off."""

from case import Case

CASE = Case(
    port="GPIB0::21::INSTR",
    parameters={
        "RouteOut": "Rear",
        "Mode": "Voltage DC",
        "Resolution": "7 Digits (if NPLC set to 10 or 100)",
        "Range": "Auto",
        "NPLC": "Slow (10)",
        "Auto-Zero": "On",
        "Display": "Off",
    },
    values=[1, 2],
    answers=[
        (r"^ID\?", "HP3457A"),
        (r"RMATH HIRES", "+1.0E-07"),
        (r"^\?$", "+1.234567E+00"),
    ],
)
