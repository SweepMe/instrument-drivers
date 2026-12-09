"""Command trace of Logger-Keithley_2000: DC voltage on GPIB with medium NPLC and the display switched off."""

from case import Case

CASE = Case(
    port="GPIB0::16::INSTR",
    parameters={"Mode": "Voltage DC", "NPLC": "Medium (1.0)", "Display": "Off"},
    idn="KEITHLEY INSTRUMENTS INC.,MODEL 2000,1234567,A20 /A02",
    answers=[(r"^READ\?$", "+1.23456789E+00")],
)
