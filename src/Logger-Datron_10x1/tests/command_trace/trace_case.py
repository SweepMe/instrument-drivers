"""Command trace of Logger-Datron_10x1: AC voltage in the 10 V range with high resolution and filter."""

from case import Case

CASE = Case(
    port="GPIB0::1::INSTR",
    parameters={
        "Mode": "Voltage AC",
        "Range": "10 V/mA/kOhm",
        "High-Resolution": "On",
        "Filter": "On",
    },
    # The trigger J is answered with the reading: mode marker, value and unit character
    answers=[(r"^J$", "~1.000000E+01V")],
)
