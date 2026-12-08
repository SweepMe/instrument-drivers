"""Command trace of Logger-Keithley_6487: one reading with the voltage source at 1 V."""

from case import Case

CASE = Case(
    port="GPIB0::22::INSTR",
    parameters={"Source voltage in V": "1.0", "Average": 10},
    answers=[(r"READ\?", "+1.234567E-09A,+1.0E+00,+0.0E+00")],
    idn="KEITHLEY INSTRUMENTS INC.,MODEL 6487,1,A",
)
