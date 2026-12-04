"""Command trace of Logger-Keithley_199: current DC in the 3 A range, 4.5 digits, internal filter."""

from case import Case

CASE = Case(
    port="GPIB0::26::INSTR",
    parameters={
        "Mode": "Current DC",
        "Range": "3 V|3 A|3 kOhm",
        "Resolution": "4.5 digits",
        "Filter": "Internal Filter",
    },
    answers=[(r"^X$", "+1.23456E-03")],
)
