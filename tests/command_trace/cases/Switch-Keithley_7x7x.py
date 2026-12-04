"""Command trace of Switch-Keithley_7x7x: the run passes the value on and sends nothing to the matrix."""

from case import Case

CASE = Case(
    port="GPIB0::31::INSTR",
    values=["1101"],
)
