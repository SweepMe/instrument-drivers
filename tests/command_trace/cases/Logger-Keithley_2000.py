"""Command trace of Logger-Keithley_2000: temperature in K, 1 PLC, display off."""

from case import Case

CASE = Case(
    port="GPIB0::16::INSTR",
    parameters={
        "Mode": "Temperature",
        "NPLC": "Medium (1.0)",
        "Display": "Off",
        "Temperature unit": "K",
    },
    answers=[(r"^READ\?", "+2.95150E+02")],
)
