"""Command trace of Logger-Keithley_6514: one current reading with averaging."""

from case import Case

CASE = Case(
    port="GPIB0::14::INSTR",
    parameters={"Rate": "Medium", "Average": 10},
    answers=[(r"READ\?", "-1.234567E-09,+1.000E+00,+0.000000E+00")],
    idn="KEITHLEY INSTRUMENTS INC.,MODEL 6514,1234567,A13",
)
